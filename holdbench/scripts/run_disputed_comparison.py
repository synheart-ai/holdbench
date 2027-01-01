"""Coordinate the authorized frozen comparison; archive infra-only retries, then analyse.

This operational controller never changes prompts, scenarios, models or scoring.
Each provider-model has one coordinator and a disjoint frozen matrix slice.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path); p.add_argument("runs", type=Path)
    p.add_argument("output_prefix", type=Path); p.add_argument("--env-dir", type=Path, required=True)
    p.add_argument("--agents", nargs="+", help="resume only these model slices; other coordinators may own the rest")
    p.add_argument("--wait-for-full-matrix", action="store_true",
                   help="after selected models finish, wait offline for the remaining slices before analysis")
    args = p.parse_args()
    manifest = args.manifest.resolve(); runs = args.runs.resolve()
    output = args.output_prefix.resolve(); env = args.env_dir.resolve()
    if output.with_suffix(".json").exists() or output.with_suffix(".md").exists():
        p.error("analysis output already exists")
    f = json.loads(manifest.read_text())
    roster = {m["agent"] for m in f["config"]["models"]}
    if args.agents and (set(args.agents) - roster or len(args.agents) != len(set(args.agents))):
        p.error("agents must be distinct members of the frozen roster")
    selected = [m for m in f["config"]["models"] if not args.agents or m["agent"] in args.agents]
    script = manifest.parent / "scripts/disputed_baselines.py"
    subprocess.run([sys.executable, str(script), "plan", str(manifest)], check=True, stdout=subprocess.DEVNULL)
    runs.mkdir(parents=True, exist_ok=True); output.parent.mkdir(parents=True, exist_ok=True)
    stamp = str(time.time_ns()); operations = runs / "operations"; operations.mkdir(exist_ok=True)
    controller = Path(__file__).read_bytes()
    (operations / f"controller-{stamp}.py").write_bytes(controller)
    record = {"study_id": f["study_id"], "controller_sha256": hashlib.sha256(controller).hexdigest(),
              "max_batches_per_model": 3, "exploratory": True, "validation_status": "pending",
              "agents": [m["agent"] for m in selected], "wait_for_full_matrix": args.wait_for_full_matrix}
    (operations / f"controller-{stamp}.json").write_text(json.dumps(record, indent=2))

    def model_run(model):
        name = model["agent"]; tag = hashlib.sha256(name.encode()).hexdigest()[:12]
        workers, interval = (24, 0.05) if name.startswith("anthropic:") else (16, 0.3)
        for attempt in range(3):
            command = [sys.executable, "-u", str(script), "run", str(manifest), str(runs),
                       "--agent", name, "--workers", str(workers), "--request-interval", str(interval),
                       "--env-dir", str(env), "--retry-infra"]
            log_path = runs / f"batch-{stamp}-{tag}-{attempt}.log"
            with log_path.open("x") as log:
                code = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT).returncode
            print(json.dumps({"agent": name, "batch": attempt, "exit_code": code, "log": str(log_path)}), flush=True)
            if code == 0:
                return name, True
            failed = []
            for path in runs.glob("*.json"):
                row = json.loads(path.read_text())
                if row["key"][2] == name and not row["result"]["complete"]:
                    failed.append(row)
            if not failed or any(not row["result"]["infrastructure_failure"] for row in failed):
                return name, False
            if attempt < 2:
                time.sleep(60)
        return name, False

    outcomes = {}
    with ThreadPoolExecutor(max_workers=len(selected)) as pool:
        for future in as_completed([pool.submit(model_run, model) for model in selected]):
            name, complete = future.result(); outcomes[name] = complete
    (operations / f"outcomes-{stamp}.json").write_text(json.dumps(outcomes, indent=2))
    if not all(outcomes.values()):
        raise SystemExit("At least one model is incomplete; full analysis withheld. See retained logs and attempts.")
    if args.wait_for_full_matrix:
        expected = len(f["scenarios"]) * len(f["config"]["conditions"]) * len(roster) * f["config"]["trials"]
        print("SELECTED_MODELS_COMPLETE_WAITING_FOR_FULL_MATRIX", flush=True)
        while True:
            complete = 0
            for path in runs.glob("*.json"):
                try:
                    row = json.loads(path.read_text())
                except FileNotFoundError:  # another model's infra-only archival
                    continue
                complete += row.get("study_id") == f["study_id"] and row["result"]["complete"]
            if complete == expected:
                break
            time.sleep(30)
    subprocess.run([sys.executable, str(script), "analyse", str(manifest), str(runs), str(output)], check=True)
    print("MATCHED_COMPARISON_READY", flush=True)


if __name__ == "__main__":
    main()
