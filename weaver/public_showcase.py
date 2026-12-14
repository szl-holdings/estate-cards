"""Public-only, deterministic showcase compiler.

No publication authority. The offline renderer never reads owner inventories,
credentials, or provider APIs. A visibility change requires a new capture.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "szl.public_showcase/v1"
KINDS = ("models", "datasets", "spaces")
LABELS = ("GitHub repos", "HF models", "HF datasets", "HF Spaces")
SLUG = re.compile(r"[A-Za-z0-9_.-]{1,100}\Z")
LANG = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .+#-]{0,55}\Z")
STAMP = re.compile(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ\Z")
GH_KEYS = {"name", "private", "language", "stars", "forks", "archived", "pushed_at", "license"}
HF_KEYS = {"id", "private", "downloads", "likes", "sdk", "last_modified"}
KERNEL = {"status": "UNKNOWN", "reason": "No supported complete kernel listing verified; model-tag counts are not kernel repository counts."}
ROOT = Path(__file__).resolve().parents[1]


def _slug(value):
    if not isinstance(value, str) or not SLUG.fullmatch(value) or value in {".", ".."}:
        raise ValueError("invalid repository slug")
    return value


def _stamp(value):
    if not isinstance(value, str) or not STAMP.fullmatch(value):
        raise ValueError("invalid observation time")
    datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    return value


def _metric(value):
    if value is not None and (type(value) is not int or not 0 <= value <= 10**15):
        raise ValueError("invalid public metric")
    return value


def _optional_text(value):
    if value is not None and (not isinstance(value, str) or len(value) > 100
                              or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError("invalid metadata")


def _rows(rows, keys, identity, hub=False):
    if not isinstance(rows, list) or len(rows) > 100_000:
        raise ValueError("invalid inventory")
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != keys or row["private"] is not False:
            raise ValueError("non-public or malformed inventory row")
        value = row[identity]
        if hub:
            if not isinstance(value, str) or not value.startswith("SZLHOLDINGS/"):
                raise ValueError("wrong Hub organization")
            name = _slug(value.split("/", 1)[1])
            for key in ("downloads", "likes"):
                _metric(row[key])
            for key in ("sdk", "last_modified"):
                _optional_text(row[key])
        else:
            name = _slug(value)
            if type(row["archived"]) is not bool:
                raise ValueError("invalid archive flag")
            for key in ("stars", "forks"):
                _metric(row[key])
            for key in ("language", "license", "pushed_at"):
                _optional_text(row[key])
        if name.casefold() in seen:
            raise ValueError("duplicate repository")
        seen.add(name.casefold())
    return sorted(rows, key=lambda r: r[identity].casefold())


def validate(snapshot):
    if not isinstance(snapshot, dict) or set(snapshot) != {"schema", "scope", "observed_at", "github", "hf", "kernels"}:
        raise ValueError("invalid snapshot schema")
    if snapshot["schema"] != SCHEMA or snapshot["scope"] != "public-only":
        raise ValueError("public-only capture required")
    stamp = _stamp(snapshot["observed_at"])
    if not isinstance(snapshot["hf"], dict) or set(snapshot["hf"]) != set(KINDS):
        raise ValueError("missing Hub listing")
    if snapshot["kernels"] != KERNEL:
        raise ValueError("unverified kernel listing")
    return {
        "schema": SCHEMA, "scope": "public-only", "observed_at": stamp,
        "github": _rows(snapshot["github"], GH_KEYS, "name"),
        "hf": {kind: _rows(snapshot["hf"][kind], HF_KEYS, "id", hub=True) for kind in KINDS},
        "kernels": KERNEL.copy(),
    }


def canonical_bytes(snapshot):
    return (json.dumps(validate(snapshot), ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")


def counts(snapshot):
    return (len(snapshot["github"]), *(len(snapshot["hf"][k]) for k in KINDS))


def _safe(value):
    # Display only compact, unambiguous metadata tokens in Markdown tables.
    return value if isinstance(value, str) and LANG.fullmatch(value) else "Unknown"


def _show(value):
    return "Unknown" if value is None else str(value)


def render_svg(snapshot):
    snapshot = validate(snapshot)
    values = counts(snapshot)
    peak = max(1, *values)
    stamp = snapshot["observed_at"]
    desc = "; ".join(f"{k}: {v}" for k, v in zip(LABELS, values))
    colors = (("#b8cde7", "#607a9b", "#e4ecfa"), ("#df735f", "#9c483e", "#ffb2a1"),
              ("#38bdb0", "#12756e", "#94e7d9"), ("#cda64a", "#8b6727", "#f4d992"))
    esc = html.escape
    rows = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 400" role="img" aria-labelledby="title desc">',
        '<title id="title">SZL public estate, isometric inventory</title>',
        f'<desc id="desc">{esc(desc)}. Kernels unknown. Observed {stamp}. Public repository counts, not quality or training outcomes.</desc>',
        '<rect width="760" height="400" rx="20" fill="#030f29"/>',
        '<g font-family="system-ui, sans-serif">',
        '<text x="32" y="45" font-size="25" font-weight="700" fill="#e8eef9">SZL / Λ / Khipu</text>',
        '<text x="32" y="73" font-size="13" fill="#a8bbd4">PUBLIC ESTATE • DATED OBSERVATION • COMMON LINEAR SCALE</text>',
        '<g fill="none" stroke="#2e4669" stroke-width="1">',
        '<path d="M32 300H728 M32 245H728 M32 190H728 M32 135H728"/>',
        '</g>',
    ]
    for i, (label, value, color) in enumerate(zip(LABELS, values, colors)):
        x = 62 + 178*i
        y = 300
        h = round(value / peak * 172, 2)
        front, side, top = color
        if value:
            rows += [
                f'<path d="M{x} {y-h}h90v{h}h-90Z" fill="{front}"/>',
                f'<path d="M{x+90} {y-h}l18 -12v{h}l-18 12Z" fill="{side}"/>',
                f'<path d="M{x} {y-h}l18 -12h90l-18 12Z" fill="{top}"/>',
            ]
        else:
            rows.append(f'<path d="M{x} {y}h90" stroke="{front}" stroke-width="2"/>')
        rows += [
            f'<text x="{x+45}" y="{y-h-22}" text-anchor="middle" font-size="22" font-weight="700" fill="#f1f5ff">{value}</text>',
            f'<text x="{x+45}" y="324" text-anchor="middle" font-size="13" fill="#d5e0ef">{label}</text>',
        ]
    rows += [
        f'<text x="32" y="361" font-size="12" fill="#a8bbd4">MEASURED {stamp} · public listings only</text>',
        '<text x="32" y="381" font-size="12" fill="#a8bbd4">Kernels: UNKNOWN · zero visible does not mean zero owned</text>',
        '</g></svg>',
    ]
    return "\n".join(rows) + "\n"


def _hub_url(kind, ident):
    prefix = {"models": "", "datasets": "datasets/", "spaces": "spaces/"}[kind]
    return f"https://huggingface.co/{prefix}{ident}"


def render(snapshot):
    snapshot = validate(snapshot)
    digest = hashlib.sha256(canonical_bytes(snapshot)).hexdigest()
    stamp = snapshot["observed_at"]
    gh, models, datasets, spaces = counts(snapshot)
    doc = [
        "# SZL Holdings — public frontier showcase", "",
        "**Control before action. Evidence after.**", "",
        "Λ (Conjecture 1: open) · Khipu (receipt lineage)", "",
        "[Product](https://a-11-oy.com) · [Proof](https://a11oy.net) · "
        "[GitHub](https://github.com/szl-holdings) · [Hugging Face](https://huggingface.co/SZLHOLDINGS)", "",
        "## Estate at a glance", "",
        f"**MEASURED** at {stamp}. Public listings only; not the owner inventory.", "",
        "![Isometric public repository counts; exact values follow](../assets/public-showcase-holo.svg)", "",
        "| Public repository type | Count |", "| --- | ---: |",
        f"| GitHub | {gh} |", f"| Hugging Face models | {models} |",
        f"| Hugging Face datasets | {datasets} |", f"| Hugging Face Spaces | {spaces} |",
        "| Hugging Face kernels | UNKNOWN |", "",
        "A zero count means zero entries returned by the public listing at capture, not absence of privately held assets. "
        "Kernel coverage is unverified. Counts do not establish active runtime, trained weights, accuracy, revenue, rights clearance or production promotion.", "",
        "## Review the technology", "",
        "For investors: inspect the disclosed inventory and dated capture; do not infer commercial traction from repository counts. "
        "For developers: follow source and workflow links, review licenses individually, and reproduce the census. "
        "For researchers: keep conjectures, observations and validated evidence separate.", "",
        "## GitHub public repository directory", "",
        "Includes archived entries. Stars and forks are platform-reported at capture.", "",
        "| Repository | Language | Stars | Forks | State | License |", "| --- | --- | ---: | ---: | --- | --- |",
    ]
    for row in snapshot["github"]:
        name = row["name"]
        doc.append(f"| [{name}](https://github.com/szl-holdings/{name}) | {_safe(row['language'])} | "
                   f"{_show(row['stars'])} | {_show(row['forks'])} | {'Archived' if row['archived'] else 'Not archived'} | {_safe(row['license'])} |")
    for kind in KINDS:
        rows = snapshot["hf"][kind]
        doc += ["", f"## Hugging Face public {kind}", ""]
        if not rows:
            doc += ["No entries returned by the anonymous listing at capture. No download leaderboard is claimed."]
            continue
        doc += ["Downloads and likes are Hub-reported fields, not unique people, lifetime demand, or revenue. "
                "The download time window was not independently established by this capture.", "",
                "| Repository | Downloads field | Likes | SDK |", "| --- | ---: | ---: | --- |"]
        for row in rows:
            doc.append(f"| [{row['id']}]({_hub_url(kind, row['id'])}) | {_show(row['downloads'])} | {_show(row['likes'])} | {_safe(row['sdk'])} |")
    doc += ["", "## Reproduce and verify", "",
            f"Snapshot SHA-256 (canonical UTF-8 JSON): `{digest}`.", "",
            "[Exact captured public inventory](../data/public-showcase.json). No owner-only rows are included.", "",
            "GitHub listing used (all pages; public filter):", "", "```sh",
            "gh api --paginate --slurp 'orgs/szl-holdings/repos?per_page=100&type=public' | jq 'add | length'",
            "```", "", "Hugging Face listing used (SDK pagination; no token):", "", "```python",
            "from huggingface_hub import HfApi",
            "api = HfApi(token=False)",
            "for listing in (api.list_models, api.list_datasets, api.list_spaces):",
            '    print(len(list(listing(author="SZLHOLDINGS", token=False))))',
            "```", "", "Offline deterministic regeneration:", "", "```sh",
            "python -m weaver.public_showcase data/public-showcase.json",
            "```", "",
            "Current API results can differ because visibility and inventory change. "
            "GitHub main/source review and Space deployment are separate admission steps. "
            "This showcase is not a signed execution receipt.", ""]
    profile = [
        "# SZL Holdings • Governed AI Command Fabric", "",
        "**Control before action. Evidence after.**", "",
        "Λ · Khipu — open research, reproducible source, receipt lineage.", "",
        f"Public snapshot observed {stamp}: {gh} GitHub repositories and {spaces} HF Spaces; "
        f"{models} models and {datasets} datasets returned by anonymous Hub listings. "
        "Kernels: UNKNOWN. Public visibility is not production readiness.", "",
        "[Public inventory, source links and reproduction commands](https://github.com/szl-holdings/estate-cards/blob/main/docs/PUBLIC_SHOWCASE.md)", "",
        "[Product](https://a-11-oy.com) · [Proof](https://a11oy.net) · [Source](https://github.com/szl-holdings)", "",
        "Conjecture 1 remains open. No commercial traction, training success or quality claim is inferred from inventory.", ""]
    return {"docs/PUBLIC_SHOWCASE.md": "\n".join(doc),
            "docs/HF_ORG_CARD_CANDIDATE.md": "\n".join(profile),
            "assets/public-showcase-holo.svg": render_svg(snapshot)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    data = validate(json.loads(args.snapshot.read_bytes()))
    outputs = render(data)
    outputs["data/public-showcase.json"] = canonical_bytes(data).decode("utf-8")
    for name, content in outputs.items():
        path = ROOT / name
        expected = content.encode("utf-8")
        if args.check:
            if not path.is_file() or path.read_bytes() != expected:
                raise SystemExit(f"public showcase output differs: {name}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(expected)
    print("PUBLIC_SHOWCASE_CHECKED" if args.check else "PUBLIC_SHOWCASE_STAGED")


if __name__ == "__main__":
    main()
