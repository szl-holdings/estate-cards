# SPDX-License-Identifier: Apache-2.0
"""Offline review of an exact tag-only prepend to a dataset README.

Run python -m weaver.dataset_repair REPO BEFORE TAGGED CURRENT > candidate.md
using immutable downloads. The digest report goes to stderr. Never publishes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

MAX_BYTES = 1_000_000
PREFIX = re.compile(
    rb"---\ntags:\n  - (szl-kind:(?:evidence|corpus|training-runs))\n---\n\n"
)
KEY = re.compile(rb"([a-zA-Z_][a-zA-Z0-9_-]*):(?:[ \t].*)?\Z")


def _header(source):
    eol = b"\r\n" if source.startswith(b"---\r\n") else b"\n"
    if not source.startswith(b"---" + eol):
        raise ValueError("original header missing")
    raw, sep, body = source[3 + len(eol):].partition(eol + b"---" + eol)
    header = raw.replace(eol, b"\n")
    if (not sep or body.lstrip().startswith((b"---\n", b"---\r\n"))
            or len(header) > 65536 or b"\r" in header or b"\t" in header
            or header.replace(b"\n", eol) != raw):
        raise ValueError("ambiguous header boundary")
    return header, body, eol


def _scan(header):
    """Restrict edits to plain top-level fields. Never reserialize the YAML."""
    keys = {}
    lines = header.split(b"\n")
    for index, line in enumerate(lines):
        if not line or line.startswith((b" ", b"#", b"- ")):
            continue
        match = KEY.fullmatch(line)
        if not match or match[1] in keys:
            raise ValueError("ambiguous or duplicate field")
        keys[match[1]] = index
    if b"license" not in keys or not re.fullmatch(
        rb"license: +[a-z0-9][a-z0-9.+-]* *", lines[keys[b"license"]]
    ):
        raise ValueError("original license requires review")
    return lines, keys.get(b"tags")


def _insert(header, tag):
    lines, index = _scan(header)
    if b"szl-kind:" in header:
        raise ValueError("classification already present")
    if index is None:
        return b"tags:\n- " + tag + b"\n" + header
    line = lines[index]
    if line == b"tags:" and index + 1 < len(lines):
        match = re.fullmatch(rb"( *)- +\S.*", lines[index + 1])
        if match:
            lines.insert(index + 1, match[1] + b"- " + tag)
            return b"\n".join(lines)
    if re.fullmatch(rb"tags: \[[a-zA-Z0-9_:.+/-]+(?:, *[a-zA-Z0-9_:.+/-]+)*\]", line):
        lines[index] = b"tags: [" + tag + b", " + line[7:]
        return b"\n".join(lines)
    raise ValueError("unsupported tag layout")


def candidate(repo: str, before: bytes, tagged: bytes, current: bytes):
    """Return review bytes and input identities. Require exact evidence at each step."""
    if not re.fullmatch(r"SZLHOLDINGS/[A-Za-z0-9][A-Za-z0-9_.-]*", repo):
        raise ValueError("expected a dataset in the organization")
    for raw in (before, tagged, current):
        if not raw or len(raw) > MAX_BYTES or b"\0" in raw:
            raise ValueError("invalid or oversized source")
        raw.decode("utf-8")
    prefix = PREFIX.match(tagged)
    if not prefix or tagged[prefix.end():] != before:
        raise ValueError("historical change was not an exact prepend")
    if not current.startswith(prefix[0]):
        raise ValueError("classification changed")
    old, _, old_eol = _header(before)
    header, body, eol = _header(current[prefix.end():])
    if (old, old_eol) != (header, eol):
        raise ValueError("authored metadata changed")
    merged = _insert(header, prefix[1]).replace(b"\n", eol)
    result = b"---" + eol + merged + eol + b"---" + eol + body
    report = {"repo": repo, "kind": "dataset", "status": "REVIEW_ONLY",
              "publication_authorized": False, "sha256": {}}
    for key, data in (("before", before), ("tagged", tagged), ("current", current),
                      ("candidate", result), ("body", body)):
        report["sha256"][key] = hashlib.sha256(data).hexdigest()
    return result, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    for name in ("before", "tagged", "current"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    sources = []
    for path in (args.before, args.tagged, args.current):
        with path.open("rb") as stream:
            sources.append(stream.read(MAX_BYTES + 1))
    result, report = candidate(args.repo, *sources)
    print(json.dumps(report, sort_keys=True), file=sys.stderr)
    sys.stdout.buffer.write(result)


if __name__ == "__main__":
    main()
