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

evo2_cpu_list_count() {
    local expanded
    expanded=$(evo2_expand_cpu_list "${1:-}") || return 1
    local -a cpus=()
    mapfile -t cpus <<< "$expanded"
    printf '%d\n' "${#cpus[@]}"
}

evo2_cpu_lists_equal() {
    local a b
    a=$(evo2_expand_cpu_list "${1:-}") || return 1
    b=$(evo2_expand_cpu_list "${2:-}") || return 1
    [[ "$a" == "$b" ]]
}

evo2_cpu_lists_disjoint() {
    local a b c
    a=$(evo2_expand_cpu_list "${1:-}") || return 1
    b=$(evo2_expand_cpu_list "${2:-}") || return 1
    local -A seen=()
    while IFS= read -r c; do
        seen["$c"]=1
    done <<< "$a"
    while IFS= read -r c; do
        if [[ -n "${seen[$c]:-}" ]]; then
            return 1
        fi
    done <<< "$b"
    return 0
}

evo2_cpu_list_subset() {
    local sub sup c
    sub=$(evo2_expand_cpu_list "${1:-}") || return 1
    sup=$(evo2_expand_cpu_list "${2:-}") || return 1
    local -A allowed=()
    while IFS= read -r c; do
        allowed["$c"]=1
    done <<< "$sup"
    while IFS= read -r c; do
        if [[ -z "${allowed[$c]:-}" ]]; then
            return 1
        fi
    done <<< "$sub"
    return 0
}

evo2_read_proc_cpus_allowed() {
    local pid=${1:?pid required}
    local root=${2:-/}
    root=${root%/}
    local status_file="$root/proc/$pid/status"
    [[ -r "$status_file" ]] || evo2_die "cannot read $status_file"
    local line val=""
    while IFS= read -r line; do
        if [[ "$line" == Cpus_allowed_list:* ]]; then
            val=$(evo2_trim "${line#Cpus_allowed_list:}")
            break
        fi
    done < "$status_file"
    [[ -n "$val" ]] || evo2_die "missing Cpus_allowed_list in $status_file"
    evo2_expand_cpu_list "$val" >/dev/null || evo2_die "invalid Cpus_allowed_list '$val' in $status_file"
    printf '%s\n' "$val"
}

evo2_verify_effective_affinity() {
    local pid=${1:?pid required}
    local expected=${2:?expected cpu list required}
    local root=${3:-/}
    local label=${4:-process}
    local actual
    actual=$(evo2_read_proc_cpus_allowed "$pid" "$root")
    if ! evo2_cpu_lists_equal "$actual" "$expected"; then
        evo2_die "effective affinity mismatch for $label (pid=$pid): got '$actual', expected exact '$expected'"
    fi
    printf '%s\n' "$actual"
}

evo2_check_idle_guard_prereqs() {
    local root=${1:-/}
    local pinned_sh=${2:?pinned.sh path required}
    root=${root%/}
    [[ "$(uname -s)" == "Linux" ]] || evo2_die "idle guard requires Linux"
    [[ -r "$root/proc/stat" ]] || evo2_die "idle guard requires readable $root/proc/stat"
    command -v taskset >/dev/null 2>&1 || evo2_die "idle guard requires taskset in PATH"
    command -v python3 >/dev/null 2>&1 || evo2_die "idle guard requires python3 in PATH"
    [[ -r "$pinned_sh" ]] || evo2_die "missing readable pinned.sh at $pinned_sh"
    local idle_py
    idle_py="$(dirname "$pinned_sh")/idle_cpus.py"
    [[ -r "$idle_py" ]] || evo2_die "missing readable idle_cpus.py at $idle_py"
    grep -q '^# boundary-protocol: b1$' "$pinned_sh" \
        || evo2_die "pinned.sh at $pinned_sh does not declare '# boundary-protocol: b1'"
}

evo2_check_guard_log() {
    local guard_log=${1:?guard_log required}
    local measured_cpus=${2:?measured_cpus required}
    local idle_seconds=${3:?idle_seconds required}
    local max_busy=${4:?max_busy required}
    local retries=${5:?retries required}
    [[ -r "$guard_log" ]] || evo2_die "missing readable guard log $guard_log"
    if grep -Fq "running unpinned" "$guard_log" || grep -Fq "CPU pinning unavailable" "$guard_log"; then
        evo2_die "guard log $guard_log indicates unpinned fallback"
    fi
    local policy_line="pinned.sh: cpus=${measured_cpus} idle_window=${idle_seconds}s max_busy=${max_busy} retries=${retries}"
    grep -Fq "$policy_line" "$guard_log" \
        || evo2_die "guard log $guard_log missing expected policy line: $policy_line"
    local accept_prefix="pinned.sh: cpus ${measured_cpus} idle before and after (attempt "
    grep -Fq "$accept_prefix" "$guard_log" \
        || evo2_die "guard log $guard_log missing idle-before-and-after acceptance line"
    grep -Fq "# affinity: verified expected=${measured_cpus} " "$guard_log" \
        || evo2_die "guard log $guard_log missing harness effective affinity verification line for cpus=${measured_cpus}"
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
