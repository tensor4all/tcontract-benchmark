#!/usr/bin/env python3
"""Offline unit tests for scripts/short_side_160."""
from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "short_side_160"
ANALYZE = ROOT / "analyze.py"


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

    def test_sbatch_headers_and_exclusive_perf(self) -> None:
        for name in ("build.sbatch", "cell.sbatch"):
            text = (ROOT / name).read_text()
            self.assertIn("#SBATCH -p perf", text, msg=name)
            self.assertIn("#SBATCH --exclusive", text, msg=name)
            self.assertNotIn("afterok", text, msg=name)

    def test_analyze_formats_rev_first(self) -> None:
        rev = "77fe933e568e55e76f6705b17a5098f498a5a27d"
        header = (
            "rev,host,mhz,nproc,threads,job_id,dtype,workload,orientation,case,"
            "m,n,k,short_side,volume,arm,route_algorithm,route_reason,packed_family,"
            "packed_mr_nr,packed_swapped,tuning_class,verify_status,verify_rel_err,"
            "samples,median_ns,min_ns,p25_ns,p75_ns,max_ns,iqr_pct,gflops,samples_ns\n"
        )
        rows = [
            f"{rev},EVO-X2,3000,16,1,3738,c64,tenferro_141x282_short_m,short_m,sm_4x141x282,4,282,141,4,159048,plan,packed,above_faer_limit(159048>131072),avx512_c64,4x6,false,Avx512Half,ok,1.100e-15,25,20000.0,19500.0,19800.0,20200.0,21000.0,2.00,63.619,19500;20000;21000\n",
            f"{rev},EVO-X2,3000,16,1,3738,c64,tenferro_141x282_short_m,short_m,sm_4x141x282,4,282,141,4,159048,faer,faer,fused,none,none,none,none,ok,1.200e-15,25,10000.0,9800.0,9900.0,10100.0,10500.0,2.00,127.238,9800;10000;10500\n",
            f"{rev},EVO-X2,3000,16,1,3738,c64,tenferro_141x282_short_m,short_m,sm_4x141x282,4,282,141,4,159048,packed,packed,forced,avx512_c64,4x6,false,Avx512Half,ok,1.100e-15,25,20000.0,19500.0,19800.0,20200.0,21000.0,2.00,63.619,19500;20000;21000\n",
        ]
        with tempfile.TemporaryDirectory() as td:
            csv_path = Path(td) / "cell.csv"
            csv_path.write_text(header + "".join(rows))
            res = subprocess.run(
                ["python3", str(ANALYZE), str(csv_path)],
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn(f"| `{rev}` | `EVO-X2` | 3000 | 16 | 1 | `3738` |", res.stdout)
            self.assertIn("2.00x", res.stdout)


if __name__ == "__main__":
    unittest.main()
