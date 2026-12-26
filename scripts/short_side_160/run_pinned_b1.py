#!/usr/bin/env python3
"""Fail-closed boundary-protocol b1 launcher for tcontract-rs pinned.sh.

Sets PINNED_BOUNDARY_FD on a UNIX socketpair so pinned.sh runs in strict b1
mode (no unpinned fallback allowed) and verifies that a complete
start -> stop -> accept cycle occurred before exiting 0.
"""
from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path


def run_pinned_b1(
    pinned_sh: Path,
    cpus: str,
    stdout_path: Path,
    stderr_path: Path,
    cmd: list[str],
    *,
    proc_stat: Path = Path("/proc/stat"),
) -> int:
    if not sys.platform.startswith("linux"):
        print("ERROR: run_pinned_b1 requires Linux", file=sys.stderr)
        return 74
    if not proc_stat.is_file() or not os.access(proc_stat, os.R_OK):
        print(f"ERROR: run_pinned_b1 requires readable {proc_stat}", file=sys.stderr)
        return 74
    if shutil.which("taskset") is None:
        print("ERROR: run_pinned_b1 requires taskset in PATH", file=sys.stderr)
        return 74
    if not pinned_sh.is_file() or not os.access(pinned_sh, os.R_OK):
        print(f"ERROR: missing readable pinned.sh at {pinned_sh}", file=sys.stderr)
        return 74
    idle_py = pinned_sh.parent / "idle_cpus.py"
    if not idle_py.is_file() or not os.access(idle_py, os.R_OK):
        print(f"ERROR: missing readable idle_cpus.py at {idle_py}", file=sys.stderr)
        return 74
    pinned_text = pinned_sh.read_text(encoding="utf-8", errors="replace")
    if "# boundary-protocol: b1" not in pinned_text.splitlines():
        print(
            f"ERROR: {pinned_sh} does not declare '# boundary-protocol: b1'",
            file=sys.stderr,
        )
        return 74
    if not cmd:
        print("ERROR: measured command is empty", file=sys.stderr)
        return 2

    parent_sock, child_sock = socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM)
    child_fd = child_sock.fileno()
    os.set_inheritable(child_fd, True)

    env = os.environ.copy()
    env["PINNED_BOUNDARY_FD"] = str(child_fd)

    events: list[str] = []
    state = "idle"
    accepted = 0
    protocol_err: str | None = None

    with stdout_path.open("wb") as out_f, stderr_path.open("wb") as err_f:
        proc = subprocess.Popen(
            ["bash", str(pinned_sh), cpus, "--", *cmd],
            stdout=out_f,
            stderr=err_f,
            env=env,
            pass_fds=(child_fd,),
        )
        child_sock.close()

        try:
            with parent_sock.makefile("r", encoding="utf-8", newline="\n") as reader:
                for raw in reader:
                    marker = raw.strip()
                    if not marker:
                        continue
                    events.append(marker)
                    valid = (
                        (marker == "start" and state == "idle")
                        or (marker == "stop" and state == "running")
                        or (marker in ("accept", "discard") and state == "stopped")
                    )
                    if not valid:
                        protocol_err = (
                            f"invalid b1 transition: marker={marker!r} in state={state!r} "
                            f"(events={events})"
                        )
                        break
                    if marker == "start":
                        state = "running"
                    elif marker == "stop":
                        state = "stopped"
                    elif marker == "accept":
                        state = "idle"
                        accepted += 1
                    elif marker == "discard":
                        state = "idle"
                    parent_sock.sendall(b"ok\n")
        except OSError as exc:
            protocol_err = f"b1 socket I/O error: {exc}"
        finally:
            parent_sock.close()

        rc = proc.wait()

    if protocol_err is not None:
        print(f"ERROR: {protocol_err}", file=sys.stderr)
        return 74
    if rc != 0:
        return rc
    if state != "idle" or accepted != 1 or events[-3:] != ["start", "stop", "accept"]:
        print(
            f"ERROR: pinned.sh exited 0 without completing b1 start->stop->accept "
            f"(state={state}, accepted={accepted}, events={events})",
            file=sys.stderr,
        )
        return 74
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pinned-sh", type=Path, required=True)
    ap.add_argument("--cpus", required=True)
    ap.add_argument("--stdout", type=Path, required=True)
    ap.add_argument("--stderr", type=Path, required=True)
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    args = ap.parse_args(argv)
    cmd = list(args.cmd)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    return run_pinned_b1(args.pinned_sh, args.cpus, args.stdout, args.stderr, cmd)


if __name__ == "__main__":
    raise SystemExit(main())
