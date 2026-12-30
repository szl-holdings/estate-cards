# SPDX-License-Identifier: Apache-2.0
"""Deterministic dataset profiling from file bytes. Aggregates only.

Measures schema, nulls, duplicate rows, overlap between splits, schema drift and
class balance for authorized local inputs. The profile never contains a row, a
cell value or a class label: only counts, field names, file digests and split
commitments. No clock, no network, no credentials; the same bytes give the same
profile bytes.

Row digests are SHA-256 over a canonical encoding of the row, or HMAC-SHA-256
when the custodian supplies a key. Use a key for held-out or sealed content so a
published commitment cannot be used to test guesses about low-entropy rows.
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
from pathlib import Path

SCHEMA = "szl.dataset-profile/v1"
COMMITMENT_DOMAIN = b"szl.split-commitment/v1\n"
MAX_ROWS = 5_000_000
TYPES = ((bool, "boolean"), (int, "integer"), (float, "float"), (str, "text"),
         (list, "list"), (dict, "object"))


class ProfileError(ValueError):
    """The input cannot be profiled. Nothing is reported for it."""


def _type(value):
    for kind, name in TYPES:  # bool is tested before int on purpose
        if isinstance(value, kind):
            return name
    raise ProfileError("UNSUPPORTED_VALUE_TYPE")


def _rows(path, raw):
    suffix = path.suffix.lower()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ProfileError("NOT_UTF8") from None
    try:
        if suffix == ".jsonl":
            rows = [json.loads(line) for line in text.splitlines() if line.strip()]
        elif suffix == ".json":
            rows = json.loads(text)
        elif suffix == ".csv":
            reader = csv.DictReader(io.StringIO(text, newline=""))
            rows = list(reader)
            names = reader.fieldnames
            if names is None or len(names) != len(set(names)):
                raise ProfileError("CSV_HEADER_INVALID")
            if any(None in row or None in row.values() for row in rows):
                raise ProfileError("CSV_RAGGED_ROWS")
        else:
            raise ProfileError("UNSUPPORTED_FORMAT")
    except json.JSONDecodeError:
        raise ProfileError("INVALID_JSON") from None
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ProfileError("ROWS_MUST_BE_OBJECTS")
    return rows


def row_digest(row, key=None):
    """Digest of one row. Never stored alongside the row."""
    try:
        canon = json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                           allow_nan=False).encode("ascii")
    except (TypeError, ValueError):
        raise ProfileError("ROW_NOT_CANONICALIZABLE") from None
    if key is None:
        return hashlib.sha256(canon).hexdigest()
    return hmac.new(key, canon, hashlib.sha256).hexdigest()


def commitment(digests):
    """Order-independent commitment to a multiset of row digests."""
    h = hashlib.sha256(COMMITMENT_DOMAIN)
    for digest in sorted(digests):
        h.update(digest.encode("ascii") + b"\n")
    return h.hexdigest()


def _split(name, paths, root, label_field, key):
    files, digests, fields, labels = [], [], {}, {}
    rows_total = label_missing = 0
    for path in sorted(paths, key=lambda p: p.as_posix()):
        try:
            relative = path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            raise ProfileError("FILE_OUTSIDE_ROOT") from None
        raw = path.read_bytes()
        files.append({"path": relative, "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest()})
        rows = _rows(path, raw)
        rows_total += len(rows)
        if rows_total > MAX_ROWS:
            raise ProfileError("TOO_MANY_ROWS")
        for row in rows:
            digests.append(row_digest(row, key))
            for field, value in row.items():
                stats = fields.setdefault(field, {"nulls": 0, "present": 0, "types": {}})
                stats["present"] += 1
                if value is None:
                    stats["nulls"] += 1
                else:
                    kind = _type(value)
                    stats["types"][kind] = stats["types"].get(kind, 0) + 1
            if label_field is not None:
                value = row.get(label_field)
                if value is None or isinstance(value, (list, dict)):
                    label_missing += 1
                else:
                    token = row_digest({"label": value}, key)
                    labels[token] = labels.get(token, 0) + 1
    out = {
        "files": files,
        "rows": rows_total,
        "duplicate_rows": rows_total - len(set(digests)),
        "commitment_sha256": commitment(digests),
        "fields": [{"name": field, "nulls": stats["nulls"],
                    "missing": rows_total - stats["present"],
                    "types": dict(sorted(stats["types"].items()))}
                   for field, stats in sorted(fields.items())],
    }
    if label_field is not None:
        counts = sorted(labels.values())
        out["label_balance"] = {"field": label_field, "classes": len(counts),
                                "largest_class_rows": counts[-1] if counts else 0,
                                "smallest_class_rows": counts[0] if counts else 0,
                                "rows_without_label": label_missing}
    return out, set(digests)


def _field_type(field):
    kinds = list(field["types"])
    return kinds[0] if len(kinds) == 1 else ("mixed" if kinds else "null")


def profile(splits, *, root, label_field=None, key=None):
    """Profile ``{split name: [paths]}`` under ``root``. Returns safe aggregates."""
    if not isinstance(splits, dict) or not splits:
        raise ProfileError("NO_SPLITS")
    if key is not None and (not isinstance(key, bytes) or len(key) < 32):
        raise ProfileError("COMMITMENT_KEY_TOO_SHORT")
    root = Path(root)
    measured, sets = {}, {}
    for name in sorted(splits):
        paths = [Path(p) for p in splits[name]]
        if not paths:
            raise ProfileError("EMPTY_SPLIT")
        measured[name], sets[name] = _split(name, paths, root, label_field, key)
    names = sorted(measured)
    overlap, drift = [], []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            overlap.append({"a": a, "b": b, "shared_rows": len(sets[a] & sets[b])})
            fa = {f["name"]: _field_type(f) for f in measured[a]["fields"]}
            fb = {f["name"]: _field_type(f) for f in measured[b]["fields"]}
            entry = {"a": a, "b": b,
                     "only_a": sorted(set(fa) - set(fb)),
                     "only_b": sorted(set(fb) - set(fa)),
                     "type_changed": sorted(n for n in set(fa) & set(fb)
                                            if fa[n] != fb[n] and "null" not in (fa[n], fb[n]))}
            if entry["only_a"] or entry["only_b"] or entry["type_changed"]:
                drift.append(entry)
    return {"schema": SCHEMA, "commitment": "hmac-sha256" if key is not None else "sha256",
            "splits": measured, "overlap": overlap, "schema_drift": drift}


def canonical_bytes(report):
    return (json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")


def profile_sha256(report):
    return hashlib.sha256(canonical_bytes(report)).hexdigest()


def manifest_blocks(report, roles, observed_at):
    """Turn a profile into the manifest's ``measured``, ``schema`` and ``splits`` blocks.

    ``roles`` maps every split name to its role. Splits are VERIFIED only when
    every pair was compared and shares no row; otherwise they stay UNVERIFIED.
    """
    if report.get("schema") != SCHEMA or set(roles) != set(report["splits"]):
        raise ProfileError("ROLES_DO_NOT_MATCH_PROFILE")
    files, merged, definitions, rows = [], {}, [], 0
    for name in sorted(report["splits"]):
        split = report["splits"][name]
        files.extend(split["files"])
        rows += split["rows"]
        definitions.append({"name": name, "role": roles[name],
                            "files": [f["path"] for f in split["files"]],
                            "row_count": split["rows"],
                            "commitment_sha256": split["commitment_sha256"]})
        for field in split["fields"]:
            kind = _field_type(field)
            if kind == "mixed":
                raise ProfileError("MIXED_FIELD_TYPE")
            slot = merged.setdefault(field["name"], {"type": kind, "nullable": False})
            if kind != "null":
                if slot["type"] not in ("null", kind):
                    raise ProfileError("MIXED_FIELD_TYPE")
                slot["type"] = kind
            slot["nullable"] = slot["nullable"] or bool(field["nulls"] or field["missing"])
    if any(slot["type"] == "null" for slot in merged.values()):
        raise ProfileError("FIELD_WITHOUT_MEASURED_VALUE")
    names = sorted(report["splits"])
    every_pair = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]]
    if sorted((pair["a"], pair["b"]) for pair in report["overlap"]) != every_pair:
        raise ProfileError("OVERLAP_NOT_MEASURED_FOR_EVERY_PAIR")
    clean = all(pair["shared_rows"] == 0 for pair in report["overlap"])
    return {
        "measured": {"status": "MEASURED", "observed_at": observed_at,
                     "files": sorted(files, key=lambda f: f["path"]), "row_count": rows,
                     "profile_sha256": profile_sha256(report)},
        "schema": {"status": "MEASURED",
                   "fields": [{"name": name, "type": slot["type"], "nullable": slot["nullable"]}
                              for name, slot in sorted(merged.items())]},
        "splits": {"status": "VERIFIED" if clean and not report["schema_drift"] else "UNVERIFIED",
                   "definitions": definitions},
    }
