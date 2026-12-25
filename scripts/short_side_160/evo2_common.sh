#!/usr/bin/env bash
# Fail-closed evo2 Slurm + power + CPU verification helpers for p264.1 (tcontract-rs#160).

EVO2_PERF_MAX_WALLTIME_SEC=1800
EVO2_EXPECTED_CPU_REGEX='^model name[[:space:]]*:.*Ryzen AI MAX\+ 395'
EVO2_EXPECTED_MAX_FREQ="3000000"
EVO2_EXPECTED_GOVERNOR="performance"

evo2_die() {
    echo "ERROR: $*" >&2
    exit 2
}

evo2_trim() {
    local s=$1
    s=${s#"${s%%[![:space:]]*}"}
    s=${s%"${s##*[![:space:]]}"}
    printf '%s' "$s"
}

evo2_expand_cpu_list() {
    local spec part lo hi i
    local -a parts=()
    local -a nums=()
    spec=$(evo2_trim "${1:-}")
    [[ -n "$spec" ]] || return 1
    IFS=',' read -r -a parts <<< "$spec"
    for part in "${parts[@]}"; do
        part=$(evo2_trim "$part")
        if [[ "$part" =~ ^([0-9]+)-([0-9]+)$ ]]; then
            lo=$(( 10#${BASH_REMATCH[1]} ))
            hi=$(( 10#${BASH_REMATCH[2]} ))
            (( lo <= hi )) || return 1
            for (( i = lo; i <= hi; i++ )); do
                nums+=("$i")
            done
        elif [[ "$part" =~ ^([0-9]+)$ ]]; then
            nums+=("$(( 10#${BASH_REMATCH[1]} ))")
        else
            return 1
        fi
    done
    [[ ${#nums[@]} -gt 0 ]] || return 1
    printf '%d\n' "${nums[@]}" | sort -n -u
}

evo2_parse_slurm_time_sec() {
    local raw upper d h m s total
    raw=$(evo2_trim "${1:-}")
    [[ -n "$raw" ]] || return 1
    upper=$(printf '%s' "$raw" | LC_ALL=C tr 'a-z' 'A-Z')
    case "$upper" in
        UNLIMITED|INFINITE|NOT_SET|PARTITION_LIMIT) return 1 ;;
    esac
    if [[ "$raw" =~ ^([0-9]+)$ ]]; then
        total=$(( 10#${BASH_REMATCH[1]} * 60 ))
    elif [[ "$raw" =~ ^([0-9]+):([0-9]{1,2})$ ]]; then
        m=${BASH_REMATCH[1]}; s=${BASH_REMATCH[2]}
        (( 10#$s < 60 )) || return 1
        total=$(( 10#$m * 60 + 10#$s ))
    elif [[ "$raw" =~ ^([0-9]+):([0-9]{1,2}):([0-9]{1,2})$ ]]; then
        h=${BASH_REMATCH[1]}; m=${BASH_REMATCH[2]}; s=${BASH_REMATCH[3]}
        (( 10#$m < 60 && 10#$s < 60 )) || return 1
        total=$(( 10#$h * 3600 + 10#$m * 60 + 10#$s ))
    elif [[ "$raw" =~ ^([0-9]+)-([0-9]{1,2}):([0-9]{1,2}):([0-9]{1,2})$ ]]; then
        d=${BASH_REMATCH[1]}; h=${BASH_REMATCH[2]}; m=${BASH_REMATCH[3]}; s=${BASH_REMATCH[4]}
        (( 10#$h < 24 && 10#$m < 60 && 10#$s < 60 )) || return 1
        total=$(( 10#$d * 86400 + 10#$h * 3600 + 10#$m * 60 + 10#$s ))
    else
        return 1
    fi
    (( total > 0 )) || return 1
    printf '%s\n' "$total"
}

evo2_check_slurm_perf() {
    [[ -n "${SLURM_JOB_ID:-}" ]] || evo2_die "SLURM_JOB_ID is unset: must run inside Slurm"
    [[ "${SLURM_JOB_PARTITION:-}" == "perf" ]] || evo2_die "expected partition perf, got '${SLURM_JOB_PARTITION:-}'"
    if [[ -n "${BENCHMARK_ALLOW_BUSY_HOST:-}" && "${BENCHMARK_ALLOW_BUSY_HOST}" != "0" ]]; then
        evo2_die "BENCHMARK_ALLOW_BUSY_HOST is forbidden on evo2"
    fi
    local limit="${SLURM_TIMELIMIT:-}"
    if [[ -z "$limit" ]] && command -v scontrol >/dev/null 2>&1; then
        limit=$(scontrol show job -o "$SLURM_JOB_ID" 2>/dev/null | tr ' ' '\n' | sed -n 's/^TimeLimit=//p' | head -n 1 || true)
        limit=$(evo2_trim "$limit")
    fi
    local sec
    sec=$(evo2_parse_slurm_time_sec "$limit") || evo2_die "cannot parse perf walltime limit '$limit'"
    (( sec <= EVO2_PERF_MAX_WALLTIME_SEC )) || evo2_die "perf walltime $limit (${sec}s) exceeds 30m ceiling"
}

evo2_check_host_cpu() {
    local root=${1:-/}
    root=${root%/}
    local cpuinfo="$root/proc/cpuinfo"
    [[ -r "$cpuinfo" ]] || evo2_die "cannot read $cpuinfo"
    if ! grep -Eiq "$EVO2_EXPECTED_CPU_REGEX" "$cpuinfo"; then
        evo2_die "host is not evo2 (expected Ryzen AI MAX+ 395 in $cpuinfo)"
    fi
}

evo2_check_power_state() {
    local root=${1:-/}
    local phase=${2:-check}
    root=${root%/}
    local cpu_dir="$root/sys/devices/system/cpu"
    local online_raw expanded c p val
    [[ -r "$cpu_dir/online" ]] || evo2_die "power check ($phase): cannot read $cpu_dir/online"
    online_raw=$(evo2_trim "$(cat "$cpu_dir/online")")
    expanded=$(evo2_expand_cpu_list "$online_raw") || evo2_die "power check ($phase): invalid online list '$online_raw'"
    local -a online_cpus=()
    mapfile -t online_cpus <<< "$expanded"
    [[ ${#online_cpus[@]} -gt 0 ]] || evo2_die "power check ($phase): empty online CPU list"

    local per_cpu_present=0
    local -a per_cpu_bad=()
    for c in "${online_cpus[@]}"; do
        p="$cpu_dir/cpu${c}/cpufreq/boost"
        if [[ -r "$p" ]]; then
            per_cpu_present=$(( per_cpu_present + 1 ))
            val=$(evo2_trim "$(cat "$p")")
            [[ "$val" == "0" ]] || per_cpu_bad+=("cpu${c}=${val}")
        fi
    done
    if [[ $per_cpu_present -eq ${#online_cpus[@]} ]]; then
        [[ ${#per_cpu_bad[@]} -eq 0 ]] || evo2_die "power check ($phase): non-zero per-CPU boost (${per_cpu_bad[*]})"
    else
        local wb="$cpu_dir/cpufreq/boost"
        [[ -r "$wb" ]] || evo2_die "power check ($phase): cannot read boost state"
        val=$(evo2_trim "$(cat "$wb")")
        [[ "$val" == "0" ]] || evo2_die "power check ($phase): whole-host boost=$val (expected 0)"
    fi

    for c in "${online_cpus[@]}"; do
        p="$cpu_dir/cpu${c}/cpufreq/scaling_max_freq"
        [[ -r "$p" ]] || evo2_die "power check ($phase): missing $p"
        val=$(evo2_trim "$(cat "$p")")
        [[ "$val" == "$EVO2_EXPECTED_MAX_FREQ" ]] || evo2_die "power check ($phase): cpu${c} scaling_max_freq=$val (expected $EVO2_EXPECTED_MAX_FREQ)"

        p="$cpu_dir/cpu${c}/cpufreq/scaling_governor"
        [[ -r "$p" ]] || evo2_die "power check ($phase): missing $p"
        val=$(evo2_trim "$(cat "$p")")
        [[ "$val" == "$EVO2_EXPECTED_GOVERNOR" ]] || evo2_die "power check ($phase): cpu${c} scaling_governor=$val (expected $EVO2_EXPECTED_GOVERNOR)"
    done
    echo "power check ($phase): OK (cpus=$online_raw boost=0 max_freq=$EVO2_EXPECTED_MAX_FREQ gov=$EVO2_EXPECTED_GOVERNOR)"
}
