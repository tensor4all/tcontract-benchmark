#!/usr/bin/env python3
"""Submit the p460.6 evo2 build + t1/t4 job chain from the work folder."""
import datetime
import pathlib
import subprocess
import sys

W = pathlib.Path.cwd()
if not (W / "build.sbatch").is_file() or not (W / "cell.sbatch").is_file():
    sys.exit("run from the p460.6 work folder")

def sbatch(name: str, script: str, extra: list[str], args: list[str] | None = None) -> str:
    cmd = ["sbatch", "--parsable", "--kill-on-invalid-dep=yes",
           f"--job-name={name}", *extra, script, *(args or [])]
    res = subprocess.run(cmd, cwd=W, text=True, capture_output=True)
    if res.returncode != 0:
        sys.exit(f"sbatch failed: {' '.join(cmd)}\n{res.stdout}\n{res.stderr}")
    jid = (res.stdout or res.stderr).strip().split(";")[0].strip()
    if not jid.isdigit():
        sys.exit(f"no numeric job id: {res.stdout!r} {res.stderr!r}")
    print(f"submitted {name} {jid}", flush=True)
    return jid

build = sbatch("A-p460.6-tc320-build", "build.sbatch", [])
t1 = sbatch("A-p460.6-tc320-t1", "cell.sbatch", [f"--dependency=afterok:{build}"], ["t1"])
t4 = sbatch("A-p460.6-tc320-t4", "cell.sbatch", [f"--dependency=afterany:{t1},afterok:{build}"], ["t4"])

now = datetime.datetime.now().isoformat(timespec="seconds")
rows = [
    ("build", build, "A-p460.6-tc320-build", "-", "00:30:00", "11000"),
    ("t1", t1, "A-p460.6-tc320-t1", f"afterok:{build}", "00:44:00", "11000"),
    ("t4", t4, "A-p460.6-tc320-t4", f"afterany:{t1},afterok:{build}", "00:44:00", "11000"),
]
with (W / "jobs.tsv").open("w") as f:
    f.write("kind\tjob_id\tjob_name\tdependency\ttime_limit\tnice\tsubmitted_at\n")
    for kind, jid, name, dep, tl, nice in rows:
        f.write(f"{kind}\t{jid}\t{name}\t{dep}\t{tl}\t{nice}\t{now}\n")
print("jobs.tsv written", flush=True)
