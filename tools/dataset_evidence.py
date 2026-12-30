# SPDX-License-Identifier: Apache-2.0
"""Build the evidence page folder of a dataset manifest. Local files only.

    python tools/dataset_evidence.py --manifest manifest.json --out build/dataset-evidence \
        --observed-at 2026-12-29T12:00:00Z --profile profile.json --assessment hold.json

Writes graph.json next to a copy of the page. It uploads and publishes nothing.
Only public revisions reach the graph; private ones are counted, never named.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from weaver import dataset_evidence_graph as graph  # noqa: E402
from weaver import dataset_manifest as dm  # noqa: E402
from weaver import dataset_profile as dp  # noqa: E402

PAGE_DIR = ROOT / "hf" / "README-space" / "dataset-evidence"
PAGE = ("app.mjs", "evidence-graph.mjs", "index.html", "style.css")


def _load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def build(manifest, out, *, observed_at, profiles=(), assessments=(), bindings=()):
    """Write the folder. Each profile is matched to the revision that records its digest."""
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit("output folder is not empty")
    by_digest = {dp.profile_sha256(report): report for report in profiles}
    matched = {}
    for row in dm.validate(manifest)["datasets"]:
        report = by_digest.get(row["measured"]["profile_sha256"])
        if report is not None:
            matched[dm.revision_id(row)] = report
    if len({id(report) for report in matched.values()}) != len(by_digest):
        raise SystemExit("a profile matches no revision in the manifest")
    built = graph.build(manifest, observed_at=observed_at, profiles=matched,
                        assessments=assessments, bindings=bindings)
    out.mkdir(parents=True, exist_ok=True)
    for name in PAGE:
        shutil.copyfile(PAGE_DIR / name, out / name)
    (out / "graph.json").write_bytes(graph.canonical_bytes(built))
    return built


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the evidence page folder of a dataset manifest.")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--observed-at", required=True, help="UTC, YYYY-MM-DDTHH:MM:SSZ")
    for name in ("profile", "assessment", "binding"):
        parser.add_argument("--" + name, action="append", default=[], help="JSON file, repeatable")
    args = parser.parse_args(argv)
    built = build(_load(args.manifest), args.out, observed_at=args.observed_at,
                  profiles=[_load(p) for p in args.profile],
                  assessments=[_load(p) for p in args.assessment],
                  bindings=[_load(p) for p in args.binding])
    print("wrote %d nodes and %d links to %s" % (len(built["nodes"]), len(built["edges"]), args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
