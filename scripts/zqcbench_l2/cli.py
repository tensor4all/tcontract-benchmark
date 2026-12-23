"""Command-line interface for the standalone ZQCBench L2 diagnostic runner.

Subcommands:
  plan      Validate a `zqcbench-l2-plan/v1` YAML and print dry-run commands.
  precheck  Execute `zqcbench verify` for every point (requires `--execute`).
  timing    Execute `zqcbench run` across `passes` repeats (requires `--execute`).
  report    Generate offline Markdown/JSON/CSV summaries from L2 run directories.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Sequence

from .plan import PlanValidationError, build_plan_commands, load_plan
from .report import ReportError, build_report, render_markdown, write_report_outputs
from .runner import ExecutionSafetyError, RunConfig, execute_session


def _parse_cpu_sets(items: Sequence[str] | None) -> dict[int, str]:
    out: dict[int, str] = {}
    for item in items or ():
        if "=" not in item:
            raise ValueError(f"--cpu-set must be 'THREADS=CPUSET' (e.g. '4=0-3'), got {item!r}")
        k, v = item.split("=", 1)
        out[int(k.strip())] = v.strip()
    return out


def _cmd_plan(args: argparse.Namespace) -> int:
    plan = load_plan(args.plan, seed_manifest=args.seed_manifest)
    cpu_sets = _parse_cpu_sets(args.cpu_set)
    commands = build_plan_commands(
        plan,
        binary=args.binary,
        out_dir=args.out,
        phase=args.phase,
        wrapper=args.wrapper,
        cpu_sets=cpu_sets,
        point_ids=args.point or None,
    )
    if args.format == "json":
        payload = {
            "schema": plan.schema,
            "plan_name": plan.name,
            "dry_run": True,
            "phase": args.phase,
            "command_count": len(commands),
            "commands": [c.to_dict() for c in commands],
        }
        sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    else:
        sys.stdout.write(
            f"# Dry-run plan: {plan.name} ({plan.schema})\n"
            f"# Phase: {args.phase} | Commands: {len(commands)} | No processes executed\n\n"
        )
        for idx, cmd in enumerate(commands, start=1):
            d = cmd.to_dict()
            sys.stdout.write(
                f"[{idx}] {cmd.phase} point={cmd.point_id} knob={cmd.knob} "
                f"t={cmd.threads} pass={cmd.pass_index}\n"
                f"    {d['shell_preview']}\n"
            )
    return 0


def _cmd_execute(args: argparse.Namespace, phase: str) -> int:
    plan = load_plan(args.plan, seed_manifest=args.seed_manifest)
    cpu_sets = _parse_cpu_sets(args.cpu_set)
    cfg = RunConfig(
        plan=plan,
        binary=pathlib.Path(args.binary),
        out_dir=pathlib.Path(args.out),
        phase=phase,
        execute=bool(args.execute),
        mode=args.mode,
        profile=args.profile,
        wrapper=args.wrapper,
        cpu_sets=cpu_sets,
        harness_dir=pathlib.Path(args.harness_dir) if args.harness_dir else None,
        harness_commit_override=args.harness_commit,
        tblis_root=pathlib.Path(args.tblis_root) if args.tblis_root else None,
        tblis_providers_json=pathlib.Path(args.tblis_providers_json)
        if args.tblis_providers_json
        else None,
        cwd=pathlib.Path(args.cwd) if args.cwd else None,
        timeout_s=args.timeout_s,
        point_ids=args.point or None,
    )
    manifest = execute_session(cfg)
    summ = manifest["summary"]
    sys.stdout.write(
        f"wrote {pathlib.Path(args.out) / 'manifest.json'} "
        f"(mode={manifest['mode']}, phase={phase}, "
        f"invocations={summ['total_invocations']}, "
        f"statuses={json.dumps(summ['status_counts'], sort_keys=True)})\n"
    )
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    report = build_report(
        args.run_dir,
        external_l1_baselines=args.external_l1_baseline or (),
        allow_cross_revision_override=bool(args.allow_cross_revision_override),
        override_reason=args.override_reason,
    )
    if args.out_dir:
        written = write_report_outputs(report, args.out_dir)
        sys.stdout.write(
            "wrote " + ", ".join(str(p) for p in written.values()) + "\n"
        )
    else:
        sys.stdout.write(render_markdown(report))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zqcbench_l2",
        description="Standalone ZQCBench L2 diagnostic runner and offline report tool.",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    # plan (dry-run)
    p_plan = sub.add_parser("plan", help="Validate plan YAML and print dry-run commands.")
    p_plan.add_argument("--plan", required=True, help="Path to zqcbench-l2-plan/v1 YAML.")
    p_plan.add_argument(
        "--seed-manifest",
        default=None,
        help="Optional zqcbench_seed_manifest.json to auto-fill and cross-check point equations.",
    )
    p_plan.add_argument("--binary", default="zqcbench", help="Path to zqcbench binary.")
    p_plan.add_argument("--out", default="l2-run", help="Target output directory for planned paths.")
    p_plan.add_argument(
        "--phase",
        choices=("precheck", "timing", "both"),
        default="both",
        help="Which command phase(s) to expand.",
    )
    p_plan.add_argument("--wrapper", default=None, help="Optional external wrapper template.")
    p_plan.add_argument(
        "--cpu-set",
        action="append",
        default=[],
        help="Optional THREADS=CPUSET mapping for {cpu_set} wrapper placeholder.",
    )
    p_plan.add_argument("--point", action="append", default=[], help="Filter to specific point id(s).")
    p_plan.add_argument("--format", choices=("text", "json"), default="text")

    # Shared executor options for precheck / timing
    for name, help_text in (
        ("precheck", "Run `zqcbench verify` for every point (requires --execute)."),
        ("timing", "Run `zqcbench run` across passes for every point (requires --execute)."),
    ):
        p_exec = sub.add_parser(name, help=help_text)
        p_exec.add_argument("--plan", required=True, help="Path to zqcbench-l2-plan/v1 YAML.")
        p_exec.add_argument(
            "--seed-manifest",
            default=None,
            help="Optional zqcbench_seed_manifest.json to auto-fill and cross-check point equations.",
        )
        p_exec.add_argument("--binary", required=True, help="Path to zqcbench binary.")
        p_exec.add_argument("--out", required=True, help="Output directory (outside data/v2-results).")
        p_exec.add_argument(
            "--execute",
            action="store_true",
            default=False,
            help="Explicit safety flag required to spawn subprocesses.",
        )
        p_exec.add_argument(
            "--mode",
            choices=("real", "mock"),
            default="real",
            help="Execution provenance mode (`real` requires --profile and, for timing, --wrapper).",
        )
        p_exec.add_argument("--profile", default=None, help="Host/profile identifier.")
        p_exec.add_argument(
            "--wrapper",
            default=None,
            help="External wrapper template (e.g. pinned.sh / taskset / srun prefix).",
        )
        p_exec.add_argument("--cpu-set", action="append", default=[])
        p_exec.add_argument("--harness-dir", default=None, help="Harness git checkout path.")
        p_exec.add_argument("--harness-commit", default=None, help="Explicit harness commit fallback.")
        p_exec.add_argument("--tblis-root", default=None, help="Optional TBLIS_ROOT prefix.")
        p_exec.add_argument(
            "--tblis-providers-json",
            default=None,
            help="Optional TBLIS providers JSON to archive into the run directory.",
        )
        p_exec.add_argument("--cwd", default=None, help="Working directory for invocations.")
        p_exec.add_argument("--timeout-s", type=float, default=None, help="Per-invocation timeout (s).")
        p_exec.add_argument("--point", action="append", default=[], help="Filter to specific point id(s).")

    # report (offline)
    p_rep = sub.add_parser("report", help="Generate offline Markdown/JSON/CSV diagnostic report.")
    p_rep.add_argument(
        "--run-dir",
        action="append",
        required=True,
        help="L2 run directory containing manifest.json (repeatable).",
    )
    p_rep.add_argument(
        "--external-l1-baseline",
        action="append",
        default=[],
        help="Optional L1 run.yaml path to check revision/binary compatibility against.",
    )
    p_rep.add_argument("--out-dir", default=None, help="Write report.md, summary.json, summary.csv, pairs.csv here.")
    p_rep.add_argument(
        "--allow-cross-revision-override",
        action="store_true",
        default=False,
        help="Explicitly allow comparing runs with different harness commits or binary SHA-256.",
    )
    p_rep.add_argument(
        "--override-reason",
        default=None,
        help="Required explanation when --allow-cross-revision-override is set.",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.subcommand == "plan":
            return _cmd_plan(args)
        if args.subcommand in ("precheck", "timing"):
            return _cmd_execute(args, args.subcommand)
        if args.subcommand == "report":
            return _cmd_report(args)
        parser.error(f"unknown subcommand: {args.subcommand}")
    except (PlanValidationError, ExecutionSafetyError, ReportError, ValueError) as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 2
    return 0
