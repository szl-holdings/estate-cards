# SPDX-License-Identifier: Apache-2.0
"""Central versioned dataset manifest: strict validation and canonical bytes.

One row per (dataset id, immutable revision); earlier revisions are never
replaced. Three evidence channels stay separate and are never merged:

* ``provider``  what the Hub listing said (REPORTED),
* ``measured``  what was computed from file bytes (MEASURED or UNAVAILABLE),
* ``rights``    what a named human attested, bound to an evidence digest.

A provider licence tag never becomes a rights attestation. This module reads no
credentials, performs no network calls and has no publication authority.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime

from weaver.source_guard import REPO_ID, SHA40

SCHEMA = "szl.dataset-manifest/v1"
SCOPES = ("public-only", "approved-environment")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
STAMP = re.compile(r"20\d\d-\d\d-\d\dT\d\d:\d\d:\d\dZ\Z")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
REL_PATH = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,199}\Z")
TYPED_ID = re.compile(r"(dataset|model|tool):[A-Za-z0-9][A-Za-z0-9._/-]{0,119}@[0-9a-f]{40}\Z")

PERMITTED_USES = ("evaluation", "training", "redistribution", "research", "commercial")
RIGHTS_STATES = ("ATTESTED", "UNVERIFIED", "UNKNOWN", "MISSING")
SPLIT_STATES = ("VERIFIED", "UNVERIFIED", "NONE_DECLARED")
SPLIT_ROLES = ("train", "validation", "test", "heldout", "sealed")
QUALITY_STATES = ("PASS", "FAIL", "ACCEPTED", "NOT_RUN")
FIELD_TYPES = ("boolean", "integer", "float", "text", "list", "object")

ENTRY_KEYS = {"id", "revision", "visibility", "provider", "measured", "rights",
              "schema", "splits", "lineage", "limitations", "quality"}
PROVIDER_KEYS = {"status", "observed_at", "source", "license_tag", "last_modified"}
MEASURED_KEYS = {"status", "observed_at", "files", "row_count", "profile_sha256"}
FILE_KEYS = {"path", "bytes", "sha256"}
RIGHTS_KEYS = {"status", "license", "collection_basis", "permitted_uses",
               "attested_by", "attested_at", "evidence_sha256"}
SCHEMA_KEYS = {"status", "fields"}
FIELD_KEYS = {"name", "type", "nullable"}
SPLITS_KEYS = {"status", "definitions"}
SPLIT_KEYS = {"name", "role", "files", "row_count", "commitment_sha256"}
ACTIVITY = re.compile(r"[a-z][a-z0-9-]{0,39}\Z")
LINEAGE_KEYS = {"activity", "inputs", "tool", "at"}
QUALITY_KEYS = {"check", "status", "value", "observed_at"}


class ManifestError(ValueError):
    """The manifest is malformed. Nothing downstream may rely on it."""


def _fail(message):
    raise ManifestError(message)


def _keys(value, keys, what):
    if not isinstance(value, dict) or set(value) != keys:
        _fail(f"{what}: unexpected or missing keys")
    return value


def _stamp(value, what, optional=False):
    if value is None and optional:
        return None
    if not isinstance(value, str) or not STAMP.fullmatch(value):
        _fail(f"{what}: invalid UTC time")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        _fail(f"{what}: invalid UTC time")
    return value


def _text(value, what, limit=200, optional=False):
    if value is None and optional:
        return None
    if (not isinstance(value, str) or not value or len(value) > limit
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        _fail(f"{what}: invalid text")
    return value


def _count(value, what, optional=False):
    if value is None and optional:
        return None
    if type(value) is not int or not 0 <= value <= 10**15:
        _fail(f"{what}: invalid count")
    return value


def _digest(value, what, optional=False):
    if value is None and optional:
        return None
    if not isinstance(value, str) or not SHA256.fullmatch(value):
        _fail(f"{what}: invalid sha256")
    return value


def _unique_sorted(rows, key, what):
    seen = [key(row) for row in rows]
    if len(seen) != len(set(seen)):
        _fail(f"{what}: duplicate entry")
    return sorted(rows, key=key)


def dataset_id(repo):
    """Typed dataset identifier for one Hub repository."""
    if not isinstance(repo, str) or not REPO_ID.fullmatch(repo):
        _fail("dataset repository identity invalid")
    return "dataset:" + repo


def revision_id(entry):
    """Typed identifier of one immutable revision."""
    return entry["id"] + "@" + entry["revision"]


def _provider(value):
    _keys(value, PROVIDER_KEYS, "provider")
    if value["status"] != "REPORTED":
        _fail("provider: provider metadata is REPORTED, never measured or attested")
    return {"status": "REPORTED",
            "observed_at": _stamp(value["observed_at"], "provider.observed_at"),
            "source": _text(value["source"], "provider.source"),
            "license_tag": _text(value["license_tag"], "provider.license_tag", optional=True),
            "last_modified": _text(value["last_modified"], "provider.last_modified", optional=True)}


def _files(rows, what):
    if not isinstance(rows, list) or len(rows) > 10_000:
        _fail(f"{what}: invalid file list")
    out = []
    for row in rows:
        _keys(row, FILE_KEYS, what)
        path = row["path"]
        if (not isinstance(path, str) or not REL_PATH.fullmatch(path)
                or any(part in ("", ".", "..") for part in path.split("/"))):
            _fail(f"{what}: invalid relative path")
        out.append({"path": path, "bytes": _count(row["bytes"], what),
                    "sha256": _digest(row["sha256"], what)})
    return _unique_sorted(out, lambda r: r["path"], what)


def _measured(value):
    _keys(value, MEASURED_KEYS, "measured")
    status = value["status"]
    if status == "UNAVAILABLE":
        if (value["files"] != [] or value["row_count"] is not None
                or value["profile_sha256"] is not None or value["observed_at"] is not None):
            _fail("measured: UNAVAILABLE carries no measured facts")
        return {"status": "UNAVAILABLE", "observed_at": None, "files": [],
                "row_count": None, "profile_sha256": None}
    if status != "MEASURED":
        _fail("measured: status must be MEASURED or UNAVAILABLE")
    files = _files(value["files"], "measured.files")
    if not files:
        _fail("measured: MEASURED requires at least one hashed file")
    return {"status": "MEASURED",
            "observed_at": _stamp(value["observed_at"], "measured.observed_at"),
            "files": files,
            "row_count": _count(value["row_count"], "measured.row_count", optional=True),
            "profile_sha256": _digest(value["profile_sha256"], "measured.profile_sha256",
                                      optional=True)}


def _rights(value):
    _keys(value, RIGHTS_KEYS, "rights")
    status = value["status"]
    if status not in RIGHTS_STATES:
        _fail("rights: unknown status")
    uses = value["permitted_uses"]
    if (not isinstance(uses, list) or any(use not in PERMITTED_USES for use in uses)
            or len(uses) != len(set(uses))):
        _fail("rights: invalid permitted uses")
    out = {"status": status,
           "license": _text(value["license"], "rights.license", optional=True),
           "collection_basis": _text(value["collection_basis"], "rights.collection_basis",
                                     limit=500, optional=True),
           "permitted_uses": sorted(uses),
           "attested_by": _text(value["attested_by"], "rights.attested_by", optional=True),
           "attested_at": _stamp(value["attested_at"], "rights.attested_at", optional=True),
           "evidence_sha256": _digest(value["evidence_sha256"], "rights.evidence_sha256",
                                      optional=True)}
    attestation = (out["attested_by"], out["attested_at"], out["evidence_sha256"])
    if status == "ATTESTED":
        if None in attestation or out["license"] is None or out["collection_basis"] is None:
            _fail("rights: ATTESTED requires licence, basis, attestor, time and evidence digest")
    else:
        if any(item is not None for item in attestation) or uses:
            _fail("rights: only an ATTESTED record may name an attestor or permitted uses")
        if status == "MISSING" and (out["license"] or out["collection_basis"]):
            _fail("rights: MISSING carries no rights statement")
    return out


def _schema(value):
    _keys(value, SCHEMA_KEYS, "schema")
    if value["status"] == "UNAVAILABLE":
        if value["fields"] != []:
            _fail("schema: UNAVAILABLE carries no fields")
        return {"status": "UNAVAILABLE", "fields": []}
    if value["status"] != "MEASURED" or not isinstance(value["fields"], list) or not value["fields"]:
        _fail("schema: status must be MEASURED with fields, or UNAVAILABLE")
    fields = []
    for row in value["fields"]:
        _keys(row, FIELD_KEYS, "schema.fields")
        if row["type"] not in FIELD_TYPES or type(row["nullable"]) is not bool:
            _fail("schema.fields: invalid type")
        fields.append({"name": _text(row["name"], "schema.fields.name"),
                       "type": row["type"], "nullable": row["nullable"]})
    return {"status": "MEASURED", "fields": _unique_sorted(fields, lambda r: r["name"], "schema")}


def _splits(value, measured):
    _keys(value, SPLITS_KEYS, "splits")
    status = value["status"]
    if status not in SPLIT_STATES or not isinstance(value["definitions"], list):
        _fail("splits: invalid status or definitions")
    known = {row["path"] for row in measured["files"]}
    rows = []
    for row in value["definitions"]:
        _keys(row, SPLIT_KEYS, "splits.definitions")
        if (not isinstance(row["name"], str) or not NAME.fullmatch(row["name"])
                or row["role"] not in SPLIT_ROLES):
            _fail("splits.definitions: invalid name or role")
        files = row["files"]
        if (not isinstance(files, list) or len(files) != len(set(files))
                or any(not isinstance(path, str) for path in files)):
            _fail("splits.definitions: invalid file list")
        if row["role"] == "sealed":
            # Sealed content is custodian-held: it is never listed among measured files.
            if files:
                _fail("splits.definitions: a sealed split lists no files")
        elif not files or any(path not in known for path in files):
            _fail("splits.definitions: split file is not a measured file")
        rows.append({"name": row["name"], "role": row["role"], "files": sorted(files),
                     "row_count": _count(row["row_count"], "splits.row_count", optional=True),
                     "commitment_sha256": _digest(row["commitment_sha256"],
                                                  "splits.commitment_sha256", optional=True)})
    rows = _unique_sorted(rows, lambda r: r["name"], "splits")
    if status == "NONE_DECLARED" and rows:
        _fail("splits: NONE_DECLARED carries no definitions")
    if status == "VERIFIED":
        if not rows or any(r["row_count"] is None or r["commitment_sha256"] is None for r in rows):
            _fail("splits: VERIFIED requires a count and commitment for every split")
        claimed = [path for row in rows for path in row["files"]]
        if len(claimed) != len(set(claimed)):
            _fail("splits: one file is claimed by two splits")
    return {"status": status, "definitions": rows}


def _lineage(rows):
    if not isinstance(rows, list) or len(rows) > 1_000:
        _fail("lineage: invalid list")
    out = []
    for row in rows:
        _keys(row, LINEAGE_KEYS, "lineage")
        inputs = row["inputs"]
        if (not isinstance(inputs, list) or len(inputs) != len(set(inputs))
                or any(not isinstance(i, str) or not TYPED_ID.fullmatch(i) for i in inputs)):
            _fail("lineage: inputs must be typed immutable revision identifiers")
        if row["tool"] is not None and (not isinstance(row["tool"], str)
                                        or not TYPED_ID.fullmatch(row["tool"])):
            _fail("lineage: tool must be a typed immutable revision identifier, or null")
        # A short code, not free text: this value reaches the public graph.
        if not isinstance(row["activity"], str) or not ACTIVITY.fullmatch(row["activity"]):
            _fail("lineage: activity must be a lowercase code")
        out.append({"activity": row["activity"],
                    "inputs": sorted(inputs), "tool": row["tool"],
                    "at": _stamp(row["at"], "lineage.at")})
    return out  # order is the recorded order of transformations


def _quality(rows):
    if not isinstance(rows, list) or len(rows) > 1_000:
        _fail("quality: invalid list")
    out = []
    for row in rows:
        _keys(row, QUALITY_KEYS, "quality")
        value = row["value"]
        if row["status"] not in QUALITY_STATES:
            _fail("quality: invalid status")
        _count(value, "quality.value", optional=True)
        out.append({"check": _text(row["check"], "quality.check"), "status": row["status"],
                    "value": value,
                    "observed_at": _stamp(row["observed_at"], "quality.observed_at",
                                          optional=row["status"] == "NOT_RUN")})
    return _unique_sorted(out, lambda r: r["check"], "quality")


def _entry(value):
    _keys(value, ENTRY_KEYS, "dataset")
    identity = value["id"]
    if (not isinstance(identity, str) or not identity.startswith("dataset:")
            or not REPO_ID.fullmatch(identity[len("dataset:"):])):
        _fail("dataset: invalid typed id")
    if not isinstance(value["revision"], str) or not SHA40.fullmatch(value["revision"]):
        _fail("dataset: revision must be an immutable 40-hex commit")
    if value["visibility"] not in ("public", "private"):
        _fail("dataset: invalid visibility")
    limitations = value["limitations"]
    if not isinstance(limitations, list):
        _fail("dataset: invalid limitations")
    measured = _measured(value["measured"])
    return {"id": identity, "revision": value["revision"], "visibility": value["visibility"],
            "provider": _provider(value["provider"]), "measured": measured,
            "rights": _rights(value["rights"]), "schema": _schema(value["schema"]),
            "splits": _splits(value["splits"], measured),
            "lineage": _lineage(value["lineage"]),
            "limitations": [_text(item, "limitations", limit=500) for item in limitations],
            "quality": _quality(value["quality"])}


def validate(manifest):
    """Return the normalized manifest, or raise ManifestError."""
    _keys(manifest, {"schema", "scope", "observed_at", "datasets"}, "manifest")
    if manifest["schema"] != SCHEMA or manifest["scope"] not in SCOPES:
        _fail("manifest: unknown schema or scope")
    if not isinstance(manifest["datasets"], list) or len(manifest["datasets"]) > 100_000:
        _fail("manifest: invalid dataset list")
    rows = [_entry(row) for row in manifest["datasets"]]
    if manifest["scope"] == "public-only" and any(r["visibility"] != "public" for r in rows):
        _fail("manifest: a public-only manifest may not name a private dataset")
    rows = _unique_sorted(rows, lambda r: (r["id"].casefold(), r["revision"]), "manifest")
    return {"schema": SCHEMA, "scope": manifest["scope"],
            "observed_at": _stamp(manifest["observed_at"], "manifest.observed_at"),
            "datasets": rows}


def canonical_bytes(manifest):
    """Deterministic serialization: same facts, same bytes."""
    return (json.dumps(validate(manifest), ensure_ascii=True, indent=2, sort_keys=True)
            + "\n").encode("utf-8")


def manifest_sha256(manifest):
    return hashlib.sha256(canonical_bytes(manifest)).hexdigest()


def add_revision(manifest, entry):
    """Append one revision. An existing (id, revision) row is never replaced."""
    current = validate(manifest)
    row = _entry(entry)
    key = (row["id"].casefold(), row["revision"])
    for existing in current["datasets"]:
        if (existing["id"].casefold(), existing["revision"]) == key:
            if existing != row:
                _fail("manifest: a recorded revision is immutable and cannot be rewritten")
            return current
    current["datasets"].append(row)
    return validate(current)


def find(manifest, identity, revision):
    """Exact-revision lookup. There is no 'latest': a caller names the commit."""
    for row in validate(manifest)["datasets"]:
        if row["id"] == identity and row["revision"] == revision:
            return row
    return None


def export_public(manifest):
    """Project an approved-environment manifest onto its public rows.

    Private datasets leave only a count: no identifier, revision, path or field
    name crosses the boundary. A public row's lineage keeps only inputs that are
    themselves public rows of this manifest; every other input, and the tool
    identifier, is withheld and counted, because nothing here proves it public.
    """
    current = validate(manifest)
    public = [row for row in current["datasets"] if row["visibility"] == "public"]
    known_public = {revision_id(row) for row in public}
    withheld = {"withheld_private_revisions": len(current["datasets"]) - len(public),
                "withheld_lineage_inputs": 0, "withheld_lineage_tools": 0}
    projected = []
    for row in public:
        row = dict(row)
        steps = []
        for step in row["lineage"]:
            kept = [source for source in step["inputs"] if source in known_public]
            withheld["withheld_lineage_inputs"] += len(step["inputs"]) - len(kept)
            withheld["withheld_lineage_tools"] += step["tool"] is not None
            steps.append({"activity": step["activity"], "inputs": kept, "tool": None,
                          "at": step["at"]})
        row["lineage"] = steps
        projected.append(row)
    exported = validate({"schema": SCHEMA, "scope": "public-only",
                         "observed_at": current["observed_at"], "datasets": projected})
    return exported, withheld
