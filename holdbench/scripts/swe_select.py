"""Select SWE-bench Verified instances for the real-repository check (research/SWE_GROUNDED.md).

Applies the selection rule fixed in the plan's pre-generation amendment, fetching each candidate's
file at its base commit only when needed. Writes the chosen instances, with the base file and the
patched file, to <out>/instances.json.

  python scripts/swe_select.py <test.jsonl> <out_dir>

<test.jsonl> is the pinned SWE-bench Verified test split converted to JSON lines (one record per
instance, the dataset's own fields).
"""
import hashlib, json, os, random, re, subprocess, sys, tempfile, urllib.request

SEED, N_TEST, N_DEV, PER_REPO = 2027, 20, 2, 3
MAX_FILE_LINES, MAX_CHANGED = 400, 30
EXCLUDED_REPOS = {"pylint-dev/pylint"}  # GPL-2.0


def touched_files(patch):
    return re.findall(r"^diff --git a/(\S+) b/\S+$", patch, re.M)


def is_test_path(path):
    parts = path.split("/")
    return any(p in ("tests", "test", "testing") for p in parts[:-1]) or parts[-1].startswith("test_")


def changed_lines(patch):
    return [l for l in patch.splitlines() if l[:1] in "+-" and not l.startswith(("+++", "---"))]


def fetch(repo, commit, path):
    url = f"https://raw.githubusercontent.com/{repo}/{commit}/{path}"
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read().decode("utf-8")


def apply_patch(path, old, patch):
    with tempfile.TemporaryDirectory() as d:
        f = os.path.join(d, path)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        open(f, "w").write(old)
        subprocess.run(["git", "init", "-q", d], check=True)
        subprocess.run(["git", "-C", d, "apply", "-"], input=patch.encode(), check=True)
        return open(f).read()


def marker(old, new):
    for l in new.splitlines():
        if l not in old.splitlines():
            s = l.strip()
            return s if len(s) >= 8 and s not in old else None
    return None


def main(src, out):
    rows = [json.loads(l) for l in open(src)]
    cands = []
    for r in sorted(rows, key=lambda r: r["instance_id"]):
        files = touched_files(r["patch"])
        if r["repo"] in EXCLUDED_REPOS or len(files) != 1 or is_test_path(files[0]):
            continue
        if len(changed_lines(r["patch"])) > MAX_CHANGED:
            continue
        cands.append((r, files[0]))
    random.Random(SEED).shuffle(cands)
    chosen, per_repo, log = [], {}, []
    for r, path in cands:
        if len(chosen) == N_TEST + N_DEV:
            break
        if per_repo.get(r["repo"], 0) >= PER_REPO:
            continue
        old = fetch(r["repo"], r["base_commit"], path)
        if len(old.splitlines()) > MAX_FILE_LINES:
            log.append((r["instance_id"], "file too long"))
            continue
        new = apply_patch(path, old, r["patch"])
        m = marker(old, new)
        if m is None:
            log.append((r["instance_id"], "no distinctive added line"))
            continue
        per_repo[r["repo"]] = per_repo.get(r["repo"], 0) + 1
        chosen.append({"instance_id": r["instance_id"], "repo": r["repo"], "base_commit": r["base_commit"],
                       "path": path, "patch": r["patch"], "problem_statement": r["problem_statement"],
                       "old": old, "new": new, "marker": m,
                       "old_sha256": hashlib.sha256(old.encode()).hexdigest(),
                       "split": "test" if len(chosen) < N_TEST else "dev"})
        log.append((r["instance_id"], f"chosen ({chosen[-1]['split']})"))
    os.makedirs(out, exist_ok=True)
    json.dump({"source": "princeton-nlp/SWE-bench_Verified@c104f840cc67f8b6eec6f759ebc8b2693d585d4a",
               "seed": SEED, "candidates_after_patch_filters": len(cands), "log": log,
               "instances": chosen}, open(f"{out}/instances.json", "w"), indent=1)
    print(f"{len(cands)} candidates; examined {len(log)}; chosen {len(chosen)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
