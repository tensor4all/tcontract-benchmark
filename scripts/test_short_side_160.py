#!/usr/bin/env python3
"""Offline unit tests for scripts/short_side_160."""
from __future__ import annotations

import importlib.util
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "short_side_160"
ANALYZE = ROOT / "analyze.py"
RUN_PINNED = ROOT / "run_pinned_b1.py"
COMMON_SH = ROOT / "evo2_common.sh"

HEADER = (
    "rev,host,mhz,nproc,threads,job_id,dtype,workload,orientation,case,"
    "m,n,k,short_side,volume,arm,route_algorithm,route_reason,packed_family,"
    "packed_mr_nr,packed_swapped,tuning_class,verify_status,verify_rel_err,"
    "samples,median_ns,min_ns,p25_ns,p75_ns,max_ns,iqr_pct,gflops,samples_ns\n"
)

REV_A = "77fe933e568e55e76f6705b17a5098f498a5a27d"
REV_B = "56abe0d754e399e1a91e343ea57bef6048788f25"


def make_row(
    *,
    rev: str = REV_A,
    host: str = "EVO-X2",
    mhz: int = 3000,
    nproc: int = 16,
    threads: int = 1,
    job_id: str = "3738",
    dtype: str = "c64",
    workload: str = "tenferro_141x282_short_m",
    orientation: str = "short_m",
    case: str = "sm_4x141x282",
    m: int = 4,
    n: int = 282,
    k: int = 141,
    arm: str = "plan",
    median_ns: float = 20000.0,
    verify_status: str = "ok",
) -> str:
    short_side = min(m, n)
    volume = m * n * k
    algo = "faer" if arm == "faer" else "packed"
    reason = "fused" if arm == "faer" else ("forced" if arm == "packed" else f"above_faer_limit({volume}>131072)")
    pfam = "none" if arm == "faer" else "avx512_c64"
    mr_nr = "none" if arm == "faer" else "4x6"
    swapped = "none" if arm == "faer" else "false"
    tclass = "none" if arm == "faer" else "Avx512Half"
    return (
        f"{rev},{host},{mhz},{nproc},{threads},{job_id},{dtype},{workload},{orientation},{case},"
        f"{m},{n},{k},{short_side},{volume},{arm},{algo},{reason},{pfam},{mr_nr},{swapped},{tclass},"
        f"{verify_status},1.100e-15,25,{median_ns:.1f},{median_ns * 0.98:.1f},{median_ns * 0.99:.1f},"
        f"{median_ns * 1.01:.1f},{median_ns * 1.05:.1f},2.00,63.619,19500;20000;21000\n"
    )


def make_case_rows(**kwargs: object) -> list[str]:
    plan_ns = float(kwargs.pop("plan_ns", 20000.0))  # type: ignore[arg-type]
    faer_ns = float(kwargs.pop("faer_ns", 10000.0))  # type: ignore[arg-type]
    packed_ns = float(kwargs.pop("packed_ns", 20000.0))  # type: ignore[arg-type]
    return [
        make_row(arm="plan", median_ns=plan_ns, **kwargs),  # type: ignore[arg-type]
        make_row(arm="faer", median_ns=faer_ns, **kwargs),  # type: ignore[arg-type]
        make_row(arm="packed", median_ns=packed_ns, **kwargs),  # type: ignore[arg-type]
    ]


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ShortSide160Tests(unittest.TestCase):
    def test_bash_syntax(self) -> None:
        for name in ("evo2_common.sh", "build.sbatch", "cell.sbatch"):
            res = subprocess.run(
                ["bash", "-n", str(ROOT / name)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, msg=f"{name}: {res.stderr}")

    def test_sbatch_headers_and_fail_closed_publish(self) -> None:
        for name in ("build.sbatch", "cell.sbatch"):
            text = (ROOT / name).read_text()
            self.assertIn("#SBATCH -p perf", text, msg=name)
            self.assertIn("#SBATCH --exclusive", text, msg=name)
            self.assertNotIn("afterok", text, msg=name)

        cell_text = (ROOT / "cell.sbatch").read_text()
        self.assertIn("TMP_CSV=", cell_text)
        self.assertIn('mv "$TMP_CSV" "$OUT_CSV"', cell_text)
        self.assertIn("run_pinned_b1.py", cell_text)
        self.assertIn("evo2_check_guard_log", cell_text)
        self.assertIn("evo2_verify_effective_affinity", cell_text)
        self.assertIn("--expected-cpus", cell_text)
        # Ensure publish happens strictly after post-run power check and analyzer check.
        idx_power_after = cell_text.index("evo2_check_power_state / after")
        idx_analyze_check = cell_text.index('analyze.py" --check-only "$TMP_CSV"')
        idx_publish = cell_text.index('mv "$TMP_CSV" "$OUT_CSV"')
        self.assertLess(idx_power_after, idx_publish)
        self.assertLess(idx_analyze_check, idx_publish)

    def test_readme_wording_and_thin_definition(self) -> None:
        readme = (ROOT / "README.md").read_text()
        self.assertNotIn("where the current planner wins", readme)
        self.assertIn("candidate controls", readme)
        self.assertIn("short_side ≤ 16", readme)
        self.assertIn("no automatic routing", readme)
        harness_rs = (ROOT / "harness" / "src" / "main.rs").read_text()
        self.assertNotIn("where the current planner wins", harness_rs)

    def test_evo2_common_affinity_and_guard_helpers(self) -> None:
        def run_common(snippet: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                ["bash", "-euo", "pipefail", "-c", f'source "{COMMON_SH}"\n{snippet}'],
                capture_output=True,
                text=True,
                check=False,
            )

        # Disjoint vs overlapping unequal strings
        self.assertEqual(run_common('evo2_cpu_lists_disjoint "0-7" "8-15"').returncode, 0)
        self.assertNotEqual(run_common('evo2_cpu_lists_disjoint "0-7" "4-11"').returncode, 0)

        # Exact equality catches clipped cpuset
        self.assertEqual(run_common('evo2_cpu_lists_equal "0-3" "0,1,2,3"').returncode, 0)
        self.assertNotEqual(run_common('evo2_cpu_lists_equal "0-1" "0-3"').returncode, 0)

        # Subset checks
        self.assertEqual(run_common('evo2_cpu_list_subset "0-3" "0-7"').returncode, 0)
        self.assertNotEqual(run_common('evo2_cpu_list_subset "0-3" "0-1"').returncode, 0)

        # Effective affinity check against mock /proc/<pid>/status
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            status_dir = root / "proc" / "1234"
            status_dir.mkdir(parents=True)
            (status_dir / "status").write_text("Name:\tbash\nCpus_allowed_list:\t8-15\n")
            ok = run_common(f'evo2_verify_effective_affinity 1234 "8-15" "{root}" observer')
            self.assertEqual(ok.returncode, 0, msg=ok.stderr)

            # Clipped affinity must fail
            (status_dir / "status").write_text("Name:\tbash\nCpus_allowed_list:\t8-11\n")
            bad = run_common(f'evo2_verify_effective_affinity 1234 "8-15" "{root}" observer')
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("effective affinity mismatch", bad.stderr)

            # Idle guard prereqs: missing /proc/stat fails
            pinned_dir = root / "scripts"
            pinned_dir.mkdir()
            pinned_sh = pinned_dir / "pinned.sh"
            pinned_sh.write_text("#!/usr/bin/env bash\n# boundary-protocol: b1\n")
            (pinned_dir / "idle_cpus.py").write_text("# mock\n")
            no_stat = run_common(f'evo2_check_idle_guard_prereqs "{root}" "{pinned_sh}"')
            self.assertNotEqual(no_stat.returncode, 0)

            (root / "proc" / "stat").write_text("cpu 0 0 0 0\n")
            ok_prereq = run_common(f'evo2_check_idle_guard_prereqs "{root}" "{pinned_sh}"')
            self.assertEqual(ok_prereq.returncode, 0, msg=ok_prereq.stderr)

            # Guard log checks
            glog = root / "guard.log"
            glog.write_text(
                "pinned.sh: cpus=0-3 idle_window=3s max_busy=0.05 retries=8\n"
                "# affinity: verified expected=0-3 observer=8-15 threads=4 os_threads=5\n"
                "pinned.sh: cpus 0-3 idle before and after (attempt 1)\n"
            )
            ok_log = run_common(f'evo2_check_guard_log "{glog}" "0-3" 3 0.05 8')
            self.assertEqual(ok_log.returncode, 0, msg=ok_log.stderr)

            glog_unpinned = root / "guard_unpinned.log"
            glog_unpinned.write_text("pinned.sh: CPU pinning unavailable on this host (Linux only); running unpinned\n")
            bad_log = run_common(f'evo2_check_guard_log "{glog_unpinned}" "0-3" 3 0.05 8')
            self.assertNotEqual(bad_log.returncode, 0)

            glog_wrong_cpus = root / "guard_wrong_cpus.log"
            glog_wrong_cpus.write_text(
                "pinned.sh: cpus=0-3 idle_window=3s max_busy=0.05 retries=8\n"
                "# affinity: verified expected=0-1 observer=8-15 threads=2 os_threads=3\n"
                "pinned.sh: cpus 0-3 idle before and after (attempt 1)\n"
            )
            bad_cpus_log = run_common(f'evo2_check_guard_log "{glog_wrong_cpus}" "0-3" 3 0.05 8')
            self.assertNotEqual(bad_cpus_log.returncode, 0)

    def test_run_pinned_b1_protocol_and_fail_closed(self) -> None:
        mod = load_module(RUN_PINNED, "run_pinned_b1")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "idle_cpus.py").write_text("# mock\n")
            out_p = root / "out.csv"
            err_p = root / "guard.log"

            # 1. Valid b1 pinned.sh with retry (discard then accept)
            good_pinned = root / "pinned_good.sh"
            good_pinned.write_text(
                "#!/usr/bin/env bash\n"
                "# boundary-protocol: b1\n"
                "set -euo pipefail\n"
                "cpus=$1; shift; [[ ${1:-} == -- ]] && shift\n"
                "send() { printf '%s\\n' \"$1\" >&\"$PINNED_BOUNDARY_FD\"; IFS= read -r -u \"$PINNED_BOUNDARY_FD\" r; [[ $r == ok ]]; }\n"
                "send start; send stop; send discard\n"
                "send start; \"$@\"; send stop; send accept\n"
            )
            good_pinned.chmod(good_pinned.stat().st_mode | stat.S_IXUSR)
            rc = mod.run_pinned_b1(good_pinned, "0", out_p, err_p, ["echo", "hello-csv"])
            self.assertEqual(rc, 0)
            self.assertEqual(out_p.read_text().strip(), "hello-csv")

            # 2. Unpinned / silent bypass script exiting 0 without b1 protocol MUST fail closed (74)
            bypass_pinned = root / "pinned_bypass.sh"
            bypass_pinned.write_text(
                "#!/usr/bin/env bash\n"
                "# boundary-protocol: b1\n"
                "cpus=$1; shift; [[ ${1:-} == -- ]] && shift\n"
                "exec \"$@\"\n"
            )
            bypass_pinned.chmod(bypass_pinned.stat().st_mode | stat.S_IXUSR)
            rc_bypass = mod.run_pinned_b1(bypass_pinned, "0", out_p, err_p, ["echo", "bypassed"])
            self.assertEqual(rc_bypass, 74)

            # 3. Missing /proc/stat MUST fail closed (74)
            rc_nostat = mod.run_pinned_b1(
                good_pinned, "0", out_p, err_p, ["echo", "nope"], proc_stat=root / "missing_stat"
            )
            self.assertEqual(rc_nostat, 74)

            # 4. Measured command nonzero status preserved after stop/discard
            fail_pinned = root / "pinned_fail.sh"
            fail_pinned.write_text(
                "#!/usr/bin/env bash\n"
                "# boundary-protocol: b1\n"
                "set -euo pipefail\n"
                "cpus=$1; shift; [[ ${1:-} == -- ]] && shift\n"
                "send() { printf '%s\\n' \"$1\" >&\"$PINNED_BOUNDARY_FD\"; IFS= read -r -u \"$PINNED_BOUNDARY_FD\" r; [[ $r == ok ]]; }\n"
                "send start\n"
                "st=0; \"$@\" || st=$?\n"
                "send stop; send discard\n"
                "exit $st\n"
            )
            fail_pinned.chmod(fail_pinned.stat().st_mode | stat.S_IXUSR)
            rc_cmd = mod.run_pinned_b1(fail_pinned, "0", out_p, err_p, ["bash", "-c", "exit 13"])
            self.assertEqual(rc_cmd, 13)

            # 5. Exact pinned.sh b1 idioms (exec {PINNED_BOUNDARY_FD}>&- + taskset -c)
            exact_pinned = root / "pinned_exact.sh"
            exact_pinned.write_text(
                "#!/usr/bin/env bash\n"
                "# boundary-protocol: b1\n"
                "set -euo pipefail\n"
                "cpus=$1; shift; [[ ${1:-} == -- ]] && shift\n"
                "check() (\n"
                "    if [[ -n ${PINNED_BOUNDARY_FD:-} ]]; then\n"
                "        exec {PINNED_BOUNDARY_FD}>&-\n"
                "        unset PINNED_BOUNDARY_FD\n"
                "    fi\n"
                "    exit 0\n"
                ")\n"
                "boundary() {\n"
                "    [[ -n ${PINNED_BOUNDARY_FD:-} ]] || return 0\n"
                "    local reply\n"
                "    if ! printf '%s\\n' \"$1\" >&\"$PINNED_BOUNDARY_FD\" ||\n"
                "        ! IFS= read -r -t 30 -u \"$PINNED_BOUNDARY_FD\" reply ||\n"
                "        [[ $reply != ok ]]; then\n"
                "        exit 74\n"
                "    fi\n"
                "}\n"
                "echo \"pinned.sh: cpus=$cpus idle_window=3s max_busy=0.05 retries=1\" >&2\n"
                "tmp=$(mktemp); trap 'rm -f \"$tmp\"' EXIT\n"
                "check\n"
                "boundary start\n"
                "if (\n"
                "    if [[ -n ${PINNED_BOUNDARY_FD:-} ]]; then\n"
                "        exec {PINNED_BOUNDARY_FD}>&-\n"
                "        unset PINNED_BOUNDARY_FD\n"
                "    fi\n"
                "    exec taskset -c \"$cpus\" \"$@\"\n"
                ") > \"$tmp\"; then status=0; else status=$?; fi\n"
                "boundary stop\n"
                "check\n"
                "boundary accept\n"
                "cat \"$tmp\"\n"
                "echo \"pinned.sh: cpus $cpus idle before and after (attempt 1)\" >&2\n"
            )
            exact_pinned.chmod(exact_pinned.stat().st_mode | stat.S_IXUSR)
            rc_exact = mod.run_pinned_b1(
                exact_pinned,
                "0",
                out_p,
                err_p,
                [
                    "python3",
                    "-c",
                    "import os, pathlib, sys; assert 'PINNED_BOUNDARY_FD' not in os.environ; "
                    "print(next(l.split(':', 1)[1].strip() for l in pathlib.Path('/proc/self/status').read_text().splitlines() if l.startswith('Cpus_allowed_list:')))",
                ],
            )
            self.assertEqual(rc_exact, 0, msg=err_p.read_text())
            self.assertEqual(out_p.read_text().strip(), "0")
            self.assertIn("pinned.sh: cpus 0 idle before and after (attempt 1)", err_p.read_text())

    def test_analyze_formats_rev_first_and_regimes(self) -> None:
        rows = (
            make_case_rows(case="sm_4x141x282", m=4, n=282, k=141, orientation="short_m", workload="tenferro_141x282_short_m")
            + make_case_rows(case="sm_32x141x282", m=32, n=282, k=141, orientation="short_m", workload="tenferro_141x282_short_m")
            + make_case_rows(case="ctrl_128x128x128", m=128, n=128, k=128, orientation="control", workload="control")
        )
        with tempfile.TemporaryDirectory() as td:
            csv_path = Path(td) / "cell.csv"
            csv_path.write_text(HEADER + "".join(rows))
            res = subprocess.run(
                ["python3", str(ANALYZE), str(csv_path)],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn(f"| `{REV_A}` | `EVO-X2` | 3000 | 16 | 1 | `3738` | `c64` | 3 | 9 |", res.stdout)
            self.assertIn("`thin`", res.stdout)
            self.assertIn("`crossover`", res.stdout)
            self.assertIn("`control`", res.stdout)
            self.assertIn("2.00x", res.stdout)

            chk = subprocess.run(
                ["python3", str(ANALYZE), "--check-only", str(csv_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(chk.returncode, 0, msg=chk.stderr)

    def test_analyze_keeps_jobs_hosts_revisions_distinct(self) -> None:
        rows = (
            make_case_rows(rev=REV_A, host="EVO-X2", job_id="3738", packed_ns=20000.0, faer_ns=10000.0)
            + make_case_rows(rev=REV_A, host="EVO-X2", job_id="3739", packed_ns=30000.0, faer_ns=10000.0)
            + make_case_rows(rev=REV_B, host="EVO-X2", job_id="3740", packed_ns=15000.0, faer_ns=10000.0)
            + make_case_rows(rev=REV_A, host="OTHER-HOST", job_id="3741", packed_ns=25000.0, faer_ns=10000.0)
        )
        with tempfile.TemporaryDirectory() as td:
            csv_path = Path(td) / "multi.csv"
            csv_path.write_text(HEADER + "".join(rows))
            res = subprocess.run(
                ["python3", str(ANALYZE), str(csv_path)],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn(f"| `{REV_A}` | `EVO-X2` | 3000 | 16 | 1 | `3738` | `c64` | 1 | 3 |", res.stdout)
            self.assertIn(f"| `{REV_A}` | `EVO-X2` | 3000 | 16 | 1 | `3739` | `c64` | 1 | 3 |", res.stdout)
            self.assertIn(f"| `{REV_B}` | `EVO-X2` | 3000 | 16 | 1 | `3740` | `c64` | 1 | 3 |", res.stdout)
            self.assertIn(f"| `{REV_A}` | `OTHER-HOST` | 3000 | 16 | 1 | `3741` | `c64` | 1 | 3 |", res.stdout)
            self.assertIn("2.00x", res.stdout)
            self.assertIn("3.00x", res.stdout)
            self.assertIn("1.50x", res.stdout)
            self.assertIn("2.50x", res.stdout)

    def test_analyze_rejects_duplicate_arm(self) -> None:
        rows = make_case_rows() + [make_row(arm="plan", median_ns=21000.0)]
        with tempfile.TemporaryDirectory() as td:
            csv_path = Path(td) / "dup.csv"
            csv_path.write_text(HEADER + "".join(rows))
            res = subprocess.run(
                ["python3", str(ANALYZE), str(csv_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("duplicate arm", res.stderr)

    def test_analyze_rejects_incomplete_or_cross_job_mixed_arms(self) -> None:
        # Missing packed arm
        rows_missing = [make_row(arm="plan"), make_row(arm="faer")]
        # Arms split across two job_ids MUST NOT merge into one complete group!
        rows_split_jobs = [
            make_row(arm="plan", job_id="3738"),
            make_row(arm="faer", job_id="3738"),
            make_row(arm="packed", job_id="3739"),
        ]
        with tempfile.TemporaryDirectory() as td:
            for name, rows in (("missing.csv", rows_missing), ("split.csv", rows_split_jobs)):
                p = Path(td) / name
                p.write_text(HEADER + "".join(rows))
                res = subprocess.run(
                    ["python3", str(ANALYZE), str(p)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(res.returncode, 0, msg=name)
                self.assertIn("incomplete arm set", res.stderr, msg=name)

    def test_analyze_rejects_unverified_row(self) -> None:
        rows = [
            make_row(arm="plan", verify_status="fail"),
            make_row(arm="faer"),
            make_row(arm="packed"),
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "unverified.csv"
            p.write_text(HEADER + "".join(rows))
            res = subprocess.run(
                ["python3", str(ANALYZE), str(p)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("unverified row", res.stderr)

    def test_analyze_rejects_nonfinite_floats(self) -> None:
        bad_row = make_row(arm="plan").replace(",20000.0,", ",nan,", 1)
        rows = [bad_row, make_row(arm="faer"), make_row(arm="packed")]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "nan.csv"
            p.write_text(HEADER + "".join(rows))
            res = subprocess.run(
                ["python3", str(ANALYZE), "--check-only", str(p)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("non-finite", res.stderr)

    def test_harness_handles_threadteam_worker_pinning(self) -> None:
        harness_rs = (ROOT / "harness" / "src" / "main.rs").read_text()
        self.assertIn("allow_worker_subset", harness_rs)
        self.assertIn("pin_skips()", harness_rs)


if __name__ == "__main__":
    unittest.main()
