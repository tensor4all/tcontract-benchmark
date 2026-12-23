"""Standalone ZQCBench L2 diagnostic runner and offline report toolkit.

This package serves ZQCBench L2 diagnostic-only execution and plan 3.2 control
mechanism verification. It is intentionally decoupled from the timing-v2
publication pipeline (`scripts/v2/record_run.py`, `publish_report.py`,
`gen_index.py`, `data/v2-results/`, `result-v2/`, `pins/`, and
`benchmarks/suites-v2/zqcbench.yaml`).
"""
from __future__ import annotations

PLAN_SCHEMA = "zqcbench-l2-plan/v1"
RUN_SCHEMA = "zqcbench-l2-run/v1"
REPORT_SCHEMA = "zqcbench-l2-report/v1"
CAP_BASIS = "operand_footprint_ABC"

__all__ = [
    "CAP_BASIS",
    "PLAN_SCHEMA",
    "REPORT_SCHEMA",
    "RUN_SCHEMA",
]
