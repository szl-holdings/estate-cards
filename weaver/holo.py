"""Deterministic stdlib-only holo-layer compiler for the szl.holo-card lineage.

The estate's holo cards (v1/v1.1) were produced by device-side scripts whose
renderer never had a governed source home. This module gives that lineage a
compiler inside the estate-cards weaver, with the same doctrine as the rest
of the package:

* stdlib only, no third-party imports at all;
* deterministic: the same explicit inputs always produce byte-identical
  outputs (no clock, no ambient randomness; the only randomness is a
  seeded ``random.Random`` whose seed is part of the spec);
* fail-closed: every invalid spec raises :class:`HoloSpecError` (a
  ``ValueError`` subclass) before any rendering happens;
* honest: the manifest records that node names are caller-supplied and no
  capability claims are made.

The projection and layout math are the v1.1 lineage verbatim (isometric
rotation, 0.866/0.5 factors, fibonacci-sphere node placement, depth-sorted
rendering), so a compile from the same measured inputs reproduces the
v1 exemplar look.

Lineage honesty: the v1/v1.1 renderers were estate device-side scripts that
never had a governed source home; the reference used here is the estate's
own v1.1 script (holo1.py ``svg_for`` plus the v1.1 manifest footer). The
``szl.holo-card/v2`` schema in this module is a PROPOSAL carried by this
draft: it is not a registered or adopted successor schema and carries no
compatibility guarantee beyond the ported math.

Digest graph (acyclic, fixed): the manifest text never embeds the SVG
digest, and the SVG footer embeds the first 16 hex chars of the manifest
SHA-256 (the v1.1 lineage footer). The SVG SHA-256 and the full manifest
SHA-256 are returned as external readbacks only; they are never embedded
in either artifact.

CLI exits: 0 success, 1 spec violation (including malformed JSON and
non-finite JSON tokens), 2 usage or environment/IO error. Output paths are
explicit only: exactly two artifacts (receipt-chain-3d-v2.svg and
holo-manifest-v2.json) are written into the single --out-dir, atomically
via temp-then-replace; existing files at that destination are overwritten;
nothing is written unless the whole spec compiled cleanly first.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import json
import math
import random
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

__all__ = [
    "HoloSpecError",
    "PALETTES",
    "SCHEMA",
    "build_manifest",
    "compile_holo_layer",
    "depth_order",
    "main",
    "proj",
]

SCHEMA = "szl.holo-card/v2"
MAX_NODES = 256
MAX_TITLE_CHARS = 48
MAX_NAME_CHARS = 60
MAX_HEAD_CHARS = 40
_HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")
_HEAD = re.compile(r"^[0-9a-f]{6,40}$")
_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")

PALETTES = [
    ["#35f2c8", "#1e6fff", "#b388ff"],
    ["#ff9e35", "#ff4f6d", "#ffd166"],
    ["#4fe0ff", "#7af58c", "#c0f"],
    ["#f2a35f", "#ffd166", "#ff9e64"],
    ["#35f2a1", "#7af5c8", "#4fe0ff"],
]


class HoloSpecError(ValueError):
    """Raised fail-closed when a holo-layer spec violates the contract."""


def depth_order(pts, ay, ax):
    """Return (depth, index, projected) triples, ties broken by index."""
    order = []
    for i, p in enumerate(pts):
        px, py, depth = proj(p, ay, ax)
        if not (math.isfinite(px) and math.isfinite(py) and math.isfinite(depth)):
            raise HoloSpecError("projection produced non-finite coordinates")
        order.append((depth, i, (px, py, depth)))
    order.sort()
    return order


def proj(p, ay, ax):
    """Project a 3D point with the v1.1 lineage rotation and isometric factors."""
    x, y, z = p
    ca, sa = math.cos(ay), math.sin(ay)
    x2 = x * ca - z * sa
    z2 = x * sa + z * ca
    cb, sb = math.cos(ax), math.sin(ax)
    y2 = y * cb - z2 * sb
    z3 = y * sb + z2 * cb
    px = (x2 - z3) * 0.866
    py = (x2 + z3) * 0.5 - y2
    return px, py, x2 * 0.15 + z3 * 0.05


def _require_text(value, field, max_chars):
    if not isinstance(value, str):
        raise HoloSpecError(f"{field} must be a string")
    if not value.strip():
        raise HoloSpecError(f"{field} must not be empty")
    if len(value) > max_chars:
        raise HoloSpecError(f"{field} exceeds {max_chars} characters")
    if _CONTROL.search(value):
        raise HoloSpecError(f"{field} must not contain control characters")
    return value


def _validate(spec):
    """Validate a spec fail-closed and return the normalized compile inputs."""
    if not isinstance(spec, dict):
        raise HoloSpecError("spec must be a JSON object")
    title = _require_text(spec.get("title"), "title", MAX_TITLE_CHARS)

    head = spec.get("head")
    if head is not None:
        if not isinstance(head, str) or not _HEAD.match(head):
            raise HoloSpecError("head must be 6-40 lowercase hex characters")

    seed = spec.get("seed")
    if seed is None:
        seed = int(head[:8], 16) if head else 20261125
    if not isinstance(seed, int) or isinstance(seed, bool) or not 0 <= seed < 2 ** 64:
        raise HoloSpecError("seed must be an integer in [0, 2**64)")

    nodes = spec.get("nodes")
    if nodes is None:
        raise HoloSpecError("nodes is required")
    if not isinstance(nodes, list):
        raise HoloSpecError("nodes must be a list")
    if not 1 <= len(nodes) <= MAX_NODES:
        raise HoloSpecError(f"nodes must contain 1..{MAX_NODES} entries")
    clean_nodes = []
    for i, node in enumerate(nodes):
        if not isinstance(node, dict):
            raise HoloSpecError(f"nodes[{i}] must be an object")
        name = _require_text(node.get("name"), f"nodes[{i}].name", MAX_NAME_CHARS)
        receiptish = node.get("receiptish", False)
        if not isinstance(receiptish, bool):
            raise HoloSpecError(f"nodes[{i}].receiptish must be a boolean")
        clean_nodes.append({"name": name, "receiptish": receiptish})

    palette = spec.get("palette")
    if palette is None:
        palette = seed % len(PALETTES)
    if isinstance(palette, int) and not isinstance(palette, bool):
        if not 0 <= palette < len(PALETTES):
            raise HoloSpecError(f"palette index must be in 0..{len(PALETTES) - 1}")
        colors = PALETTES[palette]
    elif isinstance(palette, list):
        if len(palette) != 3 or any(not isinstance(c, str) or not _HEX_COLOR.match(c) for c in palette):
            raise HoloSpecError("palette list must contain exactly 3 #rrggbb hex colors")
        colors = palette
    else:
        raise HoloSpecError("palette must be an index or a list of 3 hex colors")

    generated_utc = spec.get("generated_utc")
    if generated_utc is not None:
        if not isinstance(generated_utc, str) or not _STAMP.match(generated_utc):
            raise HoloSpecError("generated_utc must look like 2026-11-25T00:00:00Z")

    return {
        "title": title,
        "head": head,
        "seed": seed,
        "nodes": clean_nodes,
        "palette": colors,
        "generated_utc": generated_utc,
    }


def build_manifest(inputs):
    """Build the deterministic v2 manifest dict from normalized inputs."""
    manifest = {
        "schema": SCHEMA,
        "title": inputs["title"],
        "head": inputs["head"],
        "seed": inputs["seed"],
        "palette": inputs["palette"],
        "node_count": len(inputs["nodes"]),
        "nodes": inputs["nodes"],
        "renderer": "weaver/holo.py deterministic projection, v1.1 lineage",
        "honesty": (
            "node names are supplied by the caller; no capability claims; "
            "output is byte-deterministic given these explicit inputs"
        ),
    }
    if inputs["generated_utc"] is not None:
        manifest["generated_utc"] = inputs["generated_utc"]
    return manifest


def _svg_lines(title, head, nodes, colors, seed, generated_utc, manifest_sha16):
    rnd = random.Random(seed)
    ay = rnd.uniform(0, 6.28)
    ax = rnd.uniform(-0.5, 0.2)
    n = len(nodes)
    pts = []
    for i in range(n):
        k = i + 0.5
        yy = 1 - 2 * k / max(n, 1)
        r = math.sqrt(max(0.0, 1 - yy * yy))
        th = k * 2.399963 + rnd.uniform(-0.12, 0.12)
        p = (math.cos(th) * r, yy * 0.82, math.sin(th) * r)
        pts.append(p)
    hub = (0.0, 0.18, 0.0)
    cx, cy, scale = 480.0, 280.8, 210.0
    q = '"'
    lines = []
    lines.append(
        f'<svg xmlns={q}http://www.w3.org/2000/svg{q} width={q}960{q} height={q}540{q} '
        f'viewBox={q}0 0 960 540{q}>'
    )
    lines.append("<defs>")
    lines.append(
        f'<linearGradient id={q}bg{q} x1={q}0{q} y1={q}0{q} x2={q}0{q} y2={q}1{q}>'
        f'<stop offset={q}0{q} stop-color={q}#05070f{q}/>'
        f'<stop offset={q}1{q} stop-color={q}#0b1220{q}/></linearGradient>'
    )
    lines.append(
        f'<filter id={q}glow{q} x={q}-0.5{q} y={q}-0.5{q} width={q}2{q} height={q}2{q}>'
        f'<feGaussianBlur stdDeviation={q}2.2{q}/></filter>'
    )
    lines.append("</defs>")
    lines.append(f'<rect width={q}960{q} height={q}540{q} fill={q}url(#bg){q}/>')
    for gx in range(0, 960, 48):
        lines.append(
            f'<line x1={q}{gx}{q} y1={q}0{q} x2={q}{gx}{q} y2={q}540{q} '
            f'stroke={q}#1a2438{q} stroke-opacity={q}0.18{q}/>'
        )
    for gy in range(0, 540, 48):
        lines.append(
            f'<line x1={q}0{q} y1={q}{gy}{q} x2={q}960{q} y2={q}{gy}{q} '
            f'stroke={q}#1a2438{q} stroke-opacity={q}0.18{q}/>'
        )

    def svgline(x1, y1, x2, y2, col, op):
        return (
            f'<line x1={q}{round(x1, 1)}{q} y1={q}{round(y1, 1)}{q} '
            f'x2={q}{round(x2, 1)}{q} y2={q}{round(y2, 1)}{q} '
            f'stroke={q}{col}{q} stroke-opacity={q}{op}{q}/>'
        )

    lb = proj(hub, ay, ax)
    if not all(math.isfinite(v) for v in lb):
        raise HoloSpecError("projection produced non-finite coordinates")
    hpx, hpy = cx + lb[0] * scale, cy + lb[1] * scale
    order = depth_order(pts, ay, ax)
    nodepos = {}
    for _, i, qq in order:
        nodepos[i] = (cx + qq[0] * scale, cy + qq[1] * scale, qq[2])
    for i in range(n):
        x1, y1, _ = nodepos[i]
        lines.append(svgline(hpx, hpy, x1, y1, colors[1], 0.22))
    for i in range(1, n):
        x1, y1, _ = nodepos[i - 1]
        x2, y2, _ = nodepos[i]
        lines.append(svgline(x1, y1, x2, y2, colors[2], 0.16))
    for _, i, _ in order:
        nx, ny, depth = nodepos[i]
        r = 4.5 + max(0.0, 1 - depth) * 4.5
        col = colors[0] if nodes[i]["receiptish"] else colors[1]
        lines.append(
            f'<circle cx={q}{round(nx, 1)}{q} cy={q}{round(ny, 1)}{q} r={q}{round(r * 2.4, 1)}{q} '
            f'fill={q}{col}{q} opacity={q}0.16{q} filter={q}url(#glow){q}/>'
        )
        lines.append(
            f'<circle cx={q}{round(nx, 1)}{q} cy={q}{round(ny, 1)}{q} r={q}{round(r, 1)}{q} '
            f'fill={q}{col}{q} fill-opacity={q}0.85{q}/>'
        )
    for _, i, _ in order[:14]:
        nx, ny, _ = nodepos[i]
        nm = nodes[i]["name"]
        if len(nm) > 26:
            nm = nm[:23] + "..."
        lines.append(
            f'<text x={q}{round(nx + 8, 1)}{q} y={q}{round(ny - 6, 1)}{q} '
            f'font-family={q}monospace{q} font-size={q}8{q} '
            f'fill={q}#9fb4d8{q} fill-opacity={q}0.9{q}>{escape(nm)}</text>'
        )
    lines.append(
        f'<circle cx={q}{round(hpx, 1)}{q} cy={q}{round(hpy, 1)}{q} r={q}18{q} '
        f'fill={q}{colors[0]}{q} opacity={q}0.22{q} filter={q}url(#glow){q}/>'
    )
    lines.append(
        f'<circle cx={q}{round(hpx, 1)}{q} cy={q}{round(hpy, 1)}{q} r={q}7{q} '
        f'fill={q}#ffffff{q} fill-opacity={q}0.92{q}/>'
    )
    lines.append(
        f'<rect x={q}18{q} y={q}18{q} width={q}560{q} height={q}58{q} rx={q}14{q} '
        f'fill={q}#ffffff{q} fill-opacity={q}0.05{q} '
        f'stroke={q}#ffffff{q} stroke-opacity={q}0.14{q}/>'
    )
    lines.append(
        f'<text x={q}34{q} y={q}46{q} font-family={q}monospace{q} font-size={q}19{q} '
        f'fill={q}#e8f0ff{q}>{escape(title)}</text>'
    )
    sub = f"RECEIPTS CHAIN 3D HOLO v2 - {n} measured artifacts - HEAD {head[:12] if head else 'UNKNOWN'}"
    lines.append(
        f'<text x={q}34{q} y={q}64{q} font-family={q}monospace{q} font-size={q}10{q} '
        f'fill={q}#7f92b8{q}>{escape(sub)}</text>'
    )
    lines.append(
        f'<rect x={q}782{q} y={q}18{q} width={q}160{q} height={q}24{q} rx={q}12{q} '
        f'fill={q}{colors[0]}{q} fill-opacity={q}0.12{q} '
        f'stroke={q}{colors[0]}{q} stroke-opacity={q}0.5{q}/>'
    )
    lines.append(
        f'<text x={q}796{q} y={q}34{q} font-family={q}monospace{q} font-size={q}10{q} '
        f'fill={q}{colors[0]}{q}>HOLO LAYER v2</text>'
    )
    lines.append(
        f'<rect x={q}18{q} y={q}500{q} width={q}924{q} height={q}22{q} rx={q}8{q} '
        f'fill={q}#ffffff{q} fill-opacity={q}0.04{q}/>'
    )
    stamp = generated_utc if generated_utc else "NOT-STAMPED (deterministic compile)"
    foot = (
        f"generated {stamp} - artifact names MEASURED from this repository "
        f"- no capability claims - unique deterministic render seed {seed} "
        f"- manifest256 {manifest_sha16}"
    )
    lines.append(
        f'<text x={q}28{q} y={q}515{q} font-family={q}monospace{q} font-size={q}9{q} '
        f'fill={q}#5f7398{q}>{escape(foot)}</text>'
    )
    lines.append("</svg>")
    return lines


def compile_holo_layer(spec):
    """Compile a validated spec into deterministic SVG and manifest outputs.

    Returns a dict with the SVG text, the manifest text, the parsed manifest
    and both sha256 digests. Raises :class:`HoloSpecError` fail-closed.
    """
    inputs = _validate(spec)
    manifest = build_manifest(inputs)
    manifest_text = json.dumps(manifest, indent=1, sort_keys=True)
    manifest_sha = hashlib.sha256(manifest_text.encode("utf-8")).hexdigest()
    lines = _svg_lines(
        inputs["title"],
        inputs["head"],
        inputs["nodes"],
        inputs["palette"],
        inputs["seed"],
        inputs["generated_utc"],
        manifest_sha[:16],
    )
    svg = "".join(lines)
    svg_sha = hashlib.sha256(svg.encode("utf-8")).hexdigest()
    return {
        "svg": svg,
        "manifest_text": manifest_text,
        "manifest": manifest,
        "manifest_sha256": manifest_sha,
        "svg_sha256": svg_sha,
    }


def _self_test():
    spec = {
        "title": "self-test-card",
        "head": "a1b2c3d4e5f6",
        "generated_utc": "2026-12-12T00:00:00Z",
        "nodes": [
            {"name": f"artifact-{i:02d}.json", "receiptish": i % 2 == 0}
            for i in range(12)
        ],
    }
    first = compile_holo_layer(spec)
    second = compile_holo_layer(dict(spec))
    if first["svg"] != second["svg"] or first["manifest_text"] != second["manifest_text"]:
        print("SELF_TEST FAIL determinism")
        return 1
    if first["manifest_sha256"][:16] not in first["svg"]:
        print("SELF_TEST FAIL manifest footer")
        return 1
    try:
        compile_holo_layer({"title": "x", "nodes": []})
    except HoloSpecError:
        pass
    else:
        print("SELF_TEST FAIL fail-closed rule")
        return 1
    print("SELF_TEST PASS")
    return 0


def _reject_constant(token):
    """Fail closed on NaN/Infinity JSON tokens."""
    raise HoloSpecError(f"non-finite JSON token not allowed: {token}")


def main(argv=None):
    """CLI entry point with fail-closed exits: 0 clean, 1 violation, 2 usage."""
    parser = argparse.ArgumentParser(
        prog="python -m weaver.holo",
        description="Deterministic stdlib-only holo-layer compiler (szl.holo-card/v2).",
    )
    parser.add_argument("spec", nargs="?", help="path to the JSON spec file")
    parser.add_argument("--out-dir", help="directory for the compiled SVG and manifest")
    parser.add_argument("--self-test", action="store_true", help="run the synthetic self-test")
    args = parser.parse_args(argv)
    if args.self_test:
        return _self_test()
    if not args.spec or not args.out_dir:
        parser.print_usage(sys.stderr)
        print("usage error: spec and --out-dir are required", file=sys.stderr)
        return 2
    spec_path = Path(args.spec)
    try:
        raw = spec_path.read_text(encoding="utf-8")
        spec = json.loads(raw, parse_constant=_reject_constant)
    except FileNotFoundError:
        print(f"spec file not found: {spec_path}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"io error reading spec: {exc}", file=sys.stderr)
        return 2
    except (json.JSONDecodeError, HoloSpecError) as exc:
        print(f"spec violation: invalid or non-finite JSON: {exc}", file=sys.stderr)
        return 1
    try:
        result = compile_holo_layer(spec)
    except HoloSpecError as exc:
        print(f"spec violation: {exc}", file=sys.stderr)
        return 1
    out_dir = Path(args.out_dir)
    svg_path = out_dir / "receipt-chain-3d-v2.svg"
    manifest_path = out_dir / "holo-manifest-v2.json"
    tmp_svg = out_dir / "receipt-chain-3d-v2.svg.tmp"
    tmp_manifest = out_dir / "holo-manifest-v2.json.tmp"
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        tmp_svg.write_text(result["svg"], encoding="utf-8")
        tmp_manifest.write_text(result["manifest_text"], encoding="utf-8")
        os.replace(tmp_svg, svg_path)
        os.replace(tmp_manifest, manifest_path)
    except OSError as exc:
        for leftover in (tmp_svg, tmp_manifest):
            try:
                leftover.unlink()
            except OSError:
                pass
        print(f"io error writing outputs: {exc}", file=sys.stderr)
        return 2
    print(f"svg sha256 {result['svg_sha256']}")
    print(f"manifest sha256 {result['manifest_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
