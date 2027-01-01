"""Archive infrastructure-only failures and resume a development model at a paced rate.

Operational pacing changes request timing only. All frozen model settings, prompts,
scores and successful or behavioural-failure trajectories are retained unchanged.
"""
import argparse
import hashlib
import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import workflow_study as study
from run_workflow_development import load_credentials


def pacer(interval):
    lock = threading.Lock()
    next_start = [0.0]
    def wait():
        with lock:
            target = max(time.monotonic(), next_start[0])
            next_start[0] = target + interval
        time.sleep(max(0, target - time.monotonic()))
    return wait


class ProviderPacer:
    """Share a provider's cooldown across all workers, including queued retries."""
    def __init__(self, interval):
        self.interval = interval
        self.lock = threading.Lock()
        self.next_start = 0.0
        self.blocked_until = 0.0

    def wait(self):
        while True:
            with self.lock:
                now = time.monotonic()
                delay = max(self.next_start, self.blocked_until) - now
                if delay <= 0:
                    self.next_start = now + self.interval
                    return
            # Recheck the shared deadline; a response can extend it while we wait.
            time.sleep(min(delay, 1.0))

    def defer(self, seconds):
        with self.lock:
            self.blocked_until = max(self.blocked_until, time.monotonic() + seconds)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("runs", type=Path)
    p.add_argument("archive", type=Path)
    p.add_argument("--agent", required=True)
    p.add_argument("--workers", type=int, required=True)
    p.add_argument("--limit", type=int, help="attempt at most this many remaining trajectories")
    p.add_argument("--start-interval", type=float, default=0.5)
    p.add_argument("--request-interval", type=float, default=0.0)
    p.add_argument("--env-dir", type=Path, help="optional folder of API-key files; environment variables take precedence")
    args = p.parse_args()
    if args.workers < 1 or min(args.start_interval, args.request_interval) < 0:
        p.error("positive workers and nonnegative intervals required")
    if args.limit is not None and args.limit < 1:
        p.error("limit must be positive")
    load_credentials(args.env_dir)
    frozen, workflows = study.read_freeze(args.manifest)
    if frozen["cohort"] != "development":
        p.error("development cohort required")
    if args.agent not in [m["agent"] for m in frozen["config"]["models"]]:
        p.error("agent is not in frozen roster")
    lock = args.runs / (".worker-" + study.digest(args.agent) + ".lock")
    while lock.exists():
        time.sleep(5)
    study.read_freeze(args.manifest)
    rows = study.read_runs(frozen, args.runs)
    if any(not r["result"]["complete"] and not r["result"]["infrastructure_failure"]
           for r in rows.values() if r["agent"] == args.agent):
        raise ValueError("unexplained incomplete trajectory; not retrying")
    args.archive.mkdir(parents=True, exist_ok=False)
    archived = []
    for path in sorted(args.runs.glob("*.json")):
        row = json.loads(path.read_text())
        if row["agent"] == args.agent and not row["result"]["complete"]:
            archived.append({"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                             "error": row["result"]["infrastructure_failure"]})
            path.rename(args.archive / path.name)
    record = {"study_id": frozen["study_id"], "exploratory": True, "validation_status": "pending",
              "created_utc": datetime.now(timezone.utc).isoformat(), "agent": args.agent,
              "workers": args.workers, "start_interval_seconds": args.start_interval,
              "request_interval_seconds": args.request_interval,
              "trajectory_limit": args.limit,
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "reason": "Infrastructure-only retry; preserve all behavioural outcomes.", "archived": archived}
    with (args.archive / "retry_record.json").open("x") as f:
        json.dump(record, f, indent=2)
    print("ARCHIVED_INFRA_FAILURES", len(archived), flush=True)
    start_wait, request_gate = pacer(args.start_interval), ProviderPacer(args.request_interval)
    original_factory = study.make_agent
    def paced_factory(*a, **kw):
        start_wait()
        agent = original_factory(*a, **kw)
        if args.request_interval:
            original_post = agent.client.post
            def paced_post(*post_args, **post_kwargs):
                request_gate.wait()
                response = original_post(*post_args, **post_kwargs)
                if response.status_code == 429:
                    try:
                        cooldown = max(2.0, float(response.headers.get("retry-after", "2")))
                    except ValueError:
                        cooldown = 2.0
                    request_gate.defer(cooldown)
                    print("PROVIDER_COOLDOWN_SECONDS", cooldown, flush=True)
                return response
            agent.client.post = paced_post
        return agent
    study.make_agent = paced_factory
    study.run(frozen, workflows, args.runs, args.agent, workers=args.workers,
              **({"limit": args.limit} if args.limit is not None else {}))
    print("REQUESTED_BATCH_FINISHED" if args.limit is not None else "MODEL_BATCH_COMPLETE", args.agent, flush=True)


if __name__ == "__main__":
    main()
