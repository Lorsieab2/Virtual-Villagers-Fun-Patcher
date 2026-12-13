"""Run phase 1 of the v1.35.104 release check: only the tests CI skips (release-check/node-ids.txt).

    python release-check/run_phase1.py [workers] [shards] [out dir]

    workers  parallel pytest processes (default 6)
    shards   comma-separated CI shard numbers, 0-5 (default all six)
    out dir  logs, per-file JUnit XML, progress.jsonl and summary.txt (default: <temp>/vvfp-release-104)

The same rules as scripts/run_tests_parallel.py: one pytest process per test file, --release, src/ on PYTHONPATH,
a short --basetemp, largest files first, and each file that fails is run again alone; only files that still fail
alone are reported as failing.  The files are CI's shard split (scripts/ci_test_shard.py, 6 shards), so a result
maps to a CI shard.  The plugin release-check/vvfp_select.py keeps only the listed node ids.
"""
import concurrent.futures as cf
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO / "scripts"))
import ci_test_shard  # noqa: E402

COUNT = re.compile(r"(\d+) (subtests )?(passed|failed|skipped|errors?|xfailed|xpassed|deselected)")
LONG = {"tests/test_event_collection_files.py": 3600}
LOCK = threading.Lock()


def counts(log: Path) -> dict:
    lines = [line for line in log.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]
    for line in reversed(lines[-5:]):
        found = COUNT.findall(line)
        if found:
            out = {}
            for n, sub, kind in found:
                kind = "error" if kind.startswith("error") else kind
                out[("subtests " if sub else "") + kind] = int(n)
            return out
    return {}


def run(rel: str, shard: int, tag: str, out: Path, short: Path) -> dict:
    stem = Path(rel).stem
    log = out / "logs" / f"{tag}_{stem}.log"
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(REPO / "src"), str(HERE)]), VVFP_RELEASE="1",
               VVFP_SELECT_LIST=str(HERE / "node-ids.txt"), VVFP_SELECT_MODE="keep")
    cmd = [sys.executable, "-X", "faulthandler", "-m", "pytest", "-q", "-rfE", "--release", "-p", "no:cacheprovider",
           "-p", "vvfp_select", "-o", f"faulthandler_timeout={LONG.get(rel, 600)}",
           f"--basetemp={short / f'{tag}_{stem}'}", f"--junit-xml={out / 'junit' / f'{tag}_{stem}.xml'}", rel]
    start = time.time()
    with log.open("w", encoding="utf-8", errors="replace") as fh:
        rc = subprocess.call(cmd, cwd=REPO, env=env, stdout=fh, stderr=subprocess.STDOUT)
    rec = {"file": rel, "shard": shard, "tag": tag, "rc": rc, "counts": counts(log),
           "secs": round(time.time() - start, 1), "end": time.strftime("%Y-%m-%d %H:%M:%S")}
    with LOCK, (out / "progress.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    print(f"[{rec['end']}] {tag} shard {shard} rc {rc} {rel} {rec['counts']} {rec['secs']} s", flush=True)
    return rec


def main() -> int:
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    shards = [int(s) for s in sys.argv[2].split(",")] if len(sys.argv) > 2 else list(range(6))
    out = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(tempfile.gettempdir()) / "vvfp-release-104"
    short = Path(tempfile.gettempdir()) / "vvp1"
    for d in (out / "logs", out / "junit", short):
        d.mkdir(parents=True, exist_ok=True)
    listed = {line.strip().split("::")[0] for line in (HERE / "node-ids.txt").read_text(encoding="utf-8").splitlines()
              if line.strip()}
    layout = ci_test_shard.shards(6)
    jobs = [(f, s) for s in shards for f in layout[s] if f in listed]
    jobs.sort(key=lambda j: (REPO / j[0]).stat().st_size, reverse=True)
    print(f"phase 1, shards {shards}: {len(jobs)} files, {workers} workers", flush=True)
    began = time.time()
    with cf.ThreadPoolExecutor(workers) as pool:
        first = list(pool.map(lambda j: run(j[0], j[1], "par", out, short), jobs))
    failed = [r for r in first if r["rc"] not in (0, 5)]
    again = [run(r["file"], r["shard"], "solo", out, short) for r in failed]
    still = [r["file"] for r in again if r["rc"] not in (0, 5)]
    total: dict = {}
    for r in first:
        for k, v in r["counts"].items():
            total[k] = total.get(k, 0) + v
    lines = [f"phase 1, shards {shards}: {len(jobs)} files, {workers} workers, wall {time.time() - began:.0f} s",
             f"parallel totals: {total}",
             f"failed in parallel: {len(failed)}: {', '.join(r['file'] for r in failed) or 'none'}",
             f"STILL FAILING ALONE: {len(still)}: {', '.join(still) or 'none'}"]
    (out / "summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)
    return 1 if still else 0


if __name__ == "__main__":
    raise SystemExit(main())
