"""Load existing local credentials and coordinate the exploratory development run.

Never prints keys. Preflight makes one small model call per configured endpoint;
run delegates disjoint trajectories to the frozen study runner. No credentials
are written to manifests, logs or result artifacts.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import workflow_study as study
from holdbench.agents import make_agent

KEYS = {
    "ANTHROPIC": ("ANTHROPIC_KEY", "ANTHROPIC_API_KEY"),
    "DEEPINFRA": ("DEEP_INFRA_KEY", "DEEPINFRA_API_KEY"),
    "TOGETHER": ("TOGETHER_KEY", "TOGETHER_API_KEY"),
    "OPENAI": ("OPENAI_KEY", "OPENAI_API_KEY"),
    "GEMINI": ("GEMINI_KEY", "GEMINI_API_KEY"),
}


def load_credentials(directory):
    """Fill unset API-key variables from optional KEY files in `directory`; set variables win."""
    if directory is None:
        return
    for filename, (local_name, variable) in KEYS.items():
        path = directory / filename
        if os.environ.get(variable) or not path.is_file():
            continue
        for line in path.read_text().splitlines():
            line = line.strip().removeprefix("export ").strip()
            name, sep, rhs = line.partition("=")
            if sep and name.strip() in (local_name, variable):
                parts = shlex.split(rhs, comments=True)
                if len(parts) != 1 or not parts[0]:
                    raise ValueError(f"invalid credential assignment in {filename}")
                os.environ[variable] = parts[0]


def redact(message):
    for _, variable in KEYS.values():
        secret = os.environ.get(variable)
        if secret:
            message = message.replace(secret, "[REDACTED]")
    return message


def preflight(model):
    agent = None
    result = {"agent": model["agent"], "ready": False}
    try:
        agent = make_agent(model["agent"], **model.get("options", {}))
        reply = agent.write_notes("This is an endpoint availability check.", "Reply with READY.")
        result.update(ready=bool(reply.strip()), manifest=agent.manifest())
        if not result["ready"]:
            result["error"] = "Empty response to availability check."
    except Exception as exc:
        result["error"] = redact(str(exc))[:2000]
    finally:
        if agent is not None and getattr(agent, "client", None) is not None:
            agent.client.close()
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("preflight", "run"))
    p.add_argument("input", type=Path, help="config for preflight; frozen manifest for run")
    p.add_argument("output", type=Path, help="new preflight JSON file or run directory")
    p.add_argument("--env-dir", type=Path, help="optional folder of API-key files; environment variables take precedence")
    p.add_argument("--workers-per-model", type=int, default=4)
    p.add_argument("--limit-per-model", type=int)
    args = p.parse_args()
    if args.workers_per_model < 1 or (args.limit_per_model is not None and args.limit_per_model < 1):
        p.error("workers and limit must be positive")
    load_credentials(args.env_dir)
    if args.command == "preflight":
        config = json.loads(args.input.read_text())
        study.check_config(config)
        # Reserve the output before spending money; never replace an earlier check.
        with args.output.open("x") as output:
            results = []
            with ThreadPoolExecutor(max_workers=len(config["models"])) as pool:
                for future in as_completed([pool.submit(preflight, m) for m in config["models"]]):
                    row = future.result()
                    results.append(row)
                    print(json.dumps(row), flush=True)
            json.dump({"exploratory": True, "validation_status": "pending",
                       "models": sorted(results, key=lambda r: r["agent"])}, output, indent=2)
        return
    frozen, _ = study.read_freeze(args.input)
    if frozen["cohort"] != "development":
        p.error("this coordinator is only for the development cohort")
    args.output.mkdir(parents=True, exist_ok=True)
    processes = []
    for model in frozen["config"]["models"]:
        command = [sys.executable, str(study.ROOT / "scripts/workflow_study.py"),
                   "run", str(args.input.resolve()), str(args.output.resolve()),
                   "--agent", model["agent"], "--workers", str(args.workers_per_model)]
        if args.limit_per_model is not None:
            command += ["--limit", str(args.limit_per_model)]
        log_path = args.output / (study.digest(model["agent"])[:16] + ".log")
        log = log_path.open("a")
        processes.append((model["agent"], subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT), log))
    failed = False
    for name, process, log in processes:
        code = process.wait()
        log.close()
        failed = code != 0 or failed
        print(json.dumps({"agent": name, "exit_code": code}), flush=True)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
