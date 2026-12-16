#!/usr/bin/env python3
"""DRAFT. GitHub -> Hugging Face sync for estate-cards (not run, not installed).

Dry run by default: prints what would change and exits. --apply writes, and only to the
targets in TARGETS. Every commit uses parent_commit from hf/PARENTS.json, so it fails if
someone changed the HF repo since the last sync instead of overwriting their work.
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {  # local dir -> (repo_id, repo_type)
    "hf/README-space": ("SZLHOLDINGS/README", "space"),
    "hf/datasets/szl-second-brain-holo-card": ("SZLHOLDINGS/szl-second-brain-holo-card", "dataset"),
    "hf/datasets/szl-frontier-receipts-holo": ("SZLHOLDINGS/szl-frontier-receipts-holo", "dataset"),
}

def main():
    apply = "--apply" in sys.argv
    data_only = sys.argv[sys.argv.index("--data-only") + 1] if "--data-only" in sys.argv else None
    from huggingface_hub import HfApi, CommitOperationAdd
    api = HfApi()
    parents = json.loads((ROOT / "hf" / "PARENTS.json").read_text())
    jobs = {"hf/README-space": None} if data_only else TARGETS
    for d in jobs:
        repo_id, rtype = TARGETS[d]
        head = api.repo_info(repo_id, repo_type=rtype).sha
        if not data_only and head != parents[repo_id]:
            sys.exit(f"{repo_id}: HF head {head} != recorded parent {parents[repo_id]}; reconcile first")
        if data_only:
            ops = [CommitOperationAdd("holo/data.json", data_only)]
        else:
            base = ROOT / d
            ops = [CommitOperationAdd(str(p.relative_to(base)), str(p)) for p in sorted(base.rglob("*")) if p.is_file()]
        print(f"{repo_id}: {len(ops)} file(s), parent {head}")
        if apply:
            c = api.create_commit(repo_id, repo_type=rtype, operations=ops, parent_commit=head,
                                  commit_message="Sync from szl-holdings/estate-cards" + (" (Holo-Live data refresh)" if data_only else ""))
            print("  committed", c.oid)
            if not data_only:
                parents[repo_id] = c.oid
    if apply and not data_only:
        print("update hf/PARENTS.json in the next GitHub commit:", json.dumps(parents))

if __name__ == "__main__":
    main()
