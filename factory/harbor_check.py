"""Run the official Harbor validation matrix on every generated task.

For each task: `harbor run -a nop` must give reward 0.0 and `harbor run -a oracle`
must give 1.0. Results go to validation/harbor_results.json; logs stay in validation/harbor/.

    python factory/harbor_check.py tasks
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

EXPECTED = {"nop": 0.0, "oracle": 1.0}


def reward(out_dir):
    files = sorted(out_dir.rglob("reward.txt"))
    return float(files[-1].read_text().strip()) if files else None  # None = no reward: environment crash


def main():
    tasks_root = Path(sys.argv[1] if len(sys.argv) > 1 else "tasks")
    harbor = shutil.which("harbor") or str(Path(sys.executable).parent / "harbor")
    logs = Path("validation/harbor")
    results = {}
    for task in sorted(p for p in tasks_root.iterdir() if (p / "task.toml").exists()):
        results[task.name] = {}
        for agent, want in EXPECTED.items():
            out = logs / task.name / agent
            shutil.rmtree(out, ignore_errors=True)
            out.mkdir(parents=True)
            cmd = [harbor, "run", "-p", str(task), "-a", agent, "-k", "1", "-o", str(out), "--no-delete", "-y"]
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            (out / "harbor.log").write_text(r.stdout + r.stderr, encoding="utf-8")
            got = reward(out)
            results[task.name][agent] = {"reward": got, "expected": want, "ok": got == want, "exit_code": r.returncode}
            print(f"{task.name:60} {agent:6} reward={got} expected={want} {'OK' if got == want else 'FAIL'}", flush=True)
    Path("validation").mkdir(exist_ok=True)
    Path("validation/harbor_results.json").write_text(json.dumps(results, indent=2))
    ok = all(v["ok"] for t in results.values() for v in t.values())
    print("ALL OK" if ok and results else "SOME CHECKS FAILED")
    return 0 if ok and results else 1


if __name__ == "__main__":
    sys.exit(main())
