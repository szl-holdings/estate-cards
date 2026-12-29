#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Croissant 1.1 metadata builder for estate data files (fail-closed, zero invention).

Facts (sha256, byte size, record counts, field names and types) are MEASURED from
the file bytes. Responsible-AI statements are copied ONLY from the metadata you
supply (--rai-json); anything missing is reported on stderr under missing_rai and
is NEVER invented or silently filled.

NO certification claim is made: the output is a compatibility mapping to the
MLCommons Croissant 1.1 vocabulary; the vocabulary version is recorded in the
metadata via dct:conformsTo. Lineage: szl-brand docs/croissant-11-mapping-v1.md
(PROPOSE_ONLY draft, cited as mapping doctrine, not as authorization).

Spec: https://github.com/mlcommons/croissant/blob/main/docs/croissant-spec-1.1.md
Standard declaration: "dct:conformsTo": "http://mlcommons.org/croissant/1.1"
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CROISSANT_CONFORMS_TO = "http://mlcommons.org/croissant/1.1"
VOCABULARY_VERSION = "Croissant 1.1 (MLCommons, published 2026-01-29)"

CONTEXT = {
    "@language": "en",
    "@vocab": "https://schema.org/",
    "citeAs": "cr:citeAs",
    "column": "cr:column",
    "conformsTo": "dct:conformsTo",
    "cr": "http://mlcommons.org/croissant/",
    "rai": "http://mlcommons.org/croissant/RAI/",
    "data": {"@id": "cr:data", "@type": "@json"},
    "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
    "dct": "http://purl.org/dc/terms/",
    "examples": {"@id": "cr:examples", "@type": "@json"},
    "extract": "cr:extract",
    "field": "cr:field",
    "fileObject": "cr:fileObject",
    "format": "cr:format",
    "isLiveDataset": "cr:isLiveDataset",
    "key": "cr:key",
    "md5": "cr:md5",
    "path": "cr:path",
    "recordSet": "cr:recordSet",
    "references": "cr:references",
    "sc": "https://schema.org/",
    "separator": "cr:separator",
    "source": "cr:source",
    "subField": "cr:subField",
}

RAI_KEYS = [
    "dataCollection",
    "dataCollectionType",
    "dataPreprocessingProtocol",
    "dataBiases",
    "dataLimitations",
    "dataUseCases",
    "dataSocialImpact",
    "personalSensitiveInformation",
    "dataReleaseMaintenancePlan",
]

ENCODING_FORMATS = {
    ".json": "application/json",
    ".jsonl": "application/jsonl",
    ".csv": "text/csv",
    ".md": "text/markdown",
    ".parquet": "application/x-parquet",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _sc_type(value: Any) -> str:
    """Map a measured Python value to a schema.org data type (fail-closed)."""
    if isinstance(value, bool):
        return "sc:Boolean"
    if isinstance(value, int):
        return "sc:Integer"
    if isinstance(value, float):
        return "sc:Float"
    if isinstance(value, str):
        return "sc:Text"
    raise ValueError(f"unmappable value type for Croissant field: {type(value)!r}")


def _fields_for_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Measure field names/types from actual record contents (never invented)."""
    keys: List[str] = []
    for rec in records:
        for key in rec:
            if key not in keys:
                keys.append(key)
    fields: List[Dict[str, Any]] = []
    for key in keys:
        types = set()
        nullable = False
        for rec in records:
            value = rec.get(key)
            if value is None:
                nullable = True
            else:
                types.add(_sc_type(value))
        if not types:
            raise ValueError(f"field {key!r} has no non-null measured value")
        if len(types) > 1:
            raise ValueError(f"field {key!r} has mixed measured types {sorted(types)}")
        field: Dict[str, Any] = {"@type": "cr:Field", "name": key, "dataType": types.pop()}
        if nullable:
            field["description"] = "nullable: yes (measured)"
        fields.append(field)
    return fields


def _record_sets(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Build record sets from top-level list values, measured from the records."""
    sets: List[Dict[str, Any]] = []
    for key, value in doc.items():
        if not isinstance(value, list) or not value:
            continue
        if all(isinstance(item, dict) for item in value):
            sets.append({
                "@type": "cr:RecordSet",
                "name": key,
                "description": f"{len(value)} records (measured)",
                "field": _fields_for_records(value),
            })
        elif all(isinstance(item, str) for item in value):
            sets.append({
                "@type": "cr:RecordSet",
                "name": key,
                "description": f"{len(value)} text items (measured)",
                "field": [{"@type": "cr:Field", "name": "item", "dataType": "sc:Text"}],
            })
    return sets


def _latest_timestamp(doc: Dict[str, Any]) -> Optional[str]:
    """Measure the latest ts-like value across record lists (never invented)."""
    stamps: List[str] = []
    for value in doc.values():
        if isinstance(value, list):
            for item in value:
                if isinstance(item, dict) and isinstance(item.get("ts"), str):
                    stamps.append(item["ts"])
    return max(stamps) if stamps else None


PROV_NAMESPACE = "http://www.w3.org/ns/prov#"
SPLIT_URLS = {
    "train": "cr:TrainingSplit",
    "validation": "cr:ValidationSplit",
    "test": "cr:TestSplit",
    "heldout": "cr:TestSplit",
    "sealed": "cr:TestSplit",
}
_REVISION_ID = re.compile(r"dataset:[A-Za-z0-9][A-Za-z0-9._/-]{0,119}@[0-9a-f]{40}\Z")


def _apply_qualification(dataset: Dict[str, Any], row: Dict[str, Any]) -> List[str]:
    """Add facts from one dataset-manifest row (weaver/dataset_manifest.py). Opt-in.

    Writes only what the row records as MEASURED, VERIFIED or ATTESTED. Anything
    else is returned as a note and left out of the metadata. The described file
    must be one of the row's measured files, by SHA-256, or the build fails.
    """
    try:
        identifier = row["id"] + "@" + row["revision"]
        measured = row["measured"]
        rights = row["rights"]
        splits = row["splits"]
        lineage = row["lineage"]
        hashes = {item["sha256"] for item in measured["files"]}
    except (KeyError, TypeError):
        raise ValueError("qualification row is not a dataset-manifest row") from None
    if not _REVISION_ID.fullmatch(identifier):
        raise ValueError("qualification row has no immutable typed revision id")
    if measured["status"] != "MEASURED" or dataset["distribution"]["sha256"] not in hashes:
        raise ValueError("file bytes are not a measured file of the recorded revision")

    notes: List[str] = []
    dataset["@context"] = dict(CONTEXT, prov=PROV_NAMESPACE)
    dataset["identifier"] = identifier

    if rights["status"] == "ATTESTED":
        if rights["license"] != dataset["license"]:
            raise ValueError("licence differs from the attested rights record")
        dataset["usageInfo"] = (
            "Permitted uses (human-attested " + rights["attested_at"] + ", evidence sha256 "
            + rights["evidence_sha256"] + "): " + ", ".join(sorted(rights["permitted_uses"]))
        )
    else:
        notes.append("rights (" + rights["status"] + ", permitted uses not written)")

    if splits["status"] == "VERIFIED":
        if any(item.get("name") == "splits" for item in dataset.get("recordSet", [])):
            raise ValueError("data file already has a record set named 'splits'")
        dataset.setdefault("recordSet", []).append({
            "@type": "cr:RecordSet",
            "@id": "splits",
            "name": "splits",
            "dataType": "cr:Split",
            "key": {"@id": "splits/name"},
            "description": "split row counts and commitments (measured)",
            "field": [
                {"@type": "cr:Field", "@id": "splits/name", "name": "name", "dataType": "sc:Text"},
                {"@type": "cr:Field", "@id": "splits/url", "name": "url", "dataType": "sc:URL"},
                {"@type": "cr:Field", "@id": "splits/rows", "name": "rows", "dataType": "sc:Integer"},
                {"@type": "cr:Field", "@id": "splits/commitment", "name": "commitment",
                 "dataType": "sc:Text"},
            ],
            "data": [
                {"splits/name": item["name"], "splits/url": SPLIT_URLS[item["role"]],
                 "splits/rows": item["row_count"], "splits/commitment": item["commitment_sha256"]}
                for item in sorted(splits["definitions"], key=lambda item: item["name"])
            ],
        })
    else:
        notes.append("splits (" + splits["status"] + ", not written)")

    sources = sorted({source for step in lineage for source in step["inputs"]})
    if sources:
        dataset["prov:wasDerivedFrom"] = [{"@id": source} for source in sources]
    return notes


def build_croissant11(
    data_path: Path,
    name: str,
    url: str,
    license_id: str,
    creator: str = "SZL Holdings",
    source_url: Optional[str] = None,
    description_key: Optional[str] = None,
    description: Optional[str] = None,
    rai: Optional[Dict[str, Any]] = None,
    qualification: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], List[str]]:
    """Build a Croissant 1.1 JSON-LD dict. Returns (metadata, missing_rai).

    Every measured fact comes from the file bytes; narrative strings come only
    from the caller-supplied arguments or keys of the file itself.

    ``qualification`` is optional: one dataset-manifest row. Without it the
    output is byte-identical to earlier versions. With it, the revision id,
    verified splits, lineage sources and attested permitted uses are added, and
    anything not verified is appended to the returned notes instead.
    """
    raw = data_path.read_bytes()
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"unparseable data file {data_path}: {exc}") from exc
    if not isinstance(doc, dict):
        raise ValueError("top-level JSON must be an object for this builder")

    if description is None and description_key is not None:
        value = doc.get(description_key)
        if not isinstance(value, str) or not value:
            raise ValueError(f"description key {description_key!r} missing/not text in file")
        description = value
    if not description:
        raise ValueError("description required (supply one or --description-key)")

    file_name = data_path.name
    distribution: Dict[str, Any] = {
        "@type": "cr:FileObject",
        "name": file_name,
        "contentSize": str(len(raw)),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "encodingFormat": ENCODING_FORMATS.get(data_path.suffix.lower(), "application/octet-stream"),
    }
    if source_url:
        distribution["url"] = source_url

    dataset: Dict[str, Any] = {
        "@context": CONTEXT,
        "@type": "sc:Dataset",
        "conformsTo": CROISSANT_CONFORMS_TO,
        "name": name,
        "description": description,
        "url": url,
        "license": license_id,
        "creator": {"@type": "sc:Organization", "name": creator},
        "isLiveDataset": False,
        "distribution": distribution,
    }
    record_sets = _record_sets(doc)
    if record_sets:
        dataset["recordSet"] = record_sets
    latest = _latest_timestamp(doc)
    if latest:
        dataset["dateModified"] = latest

    missing_rai: List[str] = []
    if rai is not None:
        allowed = {key: rai[key] for key in RAI_KEYS if key in rai}
        missing_rai = [key for key in RAI_KEYS if key not in rai]
        if allowed:
            dataset["rai"] = allowed
    else:
        missing_rai = list(RAI_KEYS)
    if qualification is not None:
        missing_rai = missing_rai + _apply_qualification(dataset, qualification)
    return dataset, missing_rai


def serialize(dataset: Dict[str, Any]) -> bytes:
    """Deterministic serialization: same input facts, same bytes out."""
    return (json.dumps(dataset, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Croissant 1.1 metadata builder (fail-closed)")
    parser.add_argument("data_path", type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--license", required=True)
    parser.add_argument("--creator", default="SZL Holdings")
    parser.add_argument("--source-url", default=None)
    parser.add_argument("--description-key", default=None)
    parser.add_argument("--rai-json", type=Path, default=None)
    parser.add_argument("--qualification-json", type=Path, default=None,
                        help="one dataset-manifest row (weaver/dataset_manifest.py)")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    rai = None
    if args.rai_json is not None:
        rai = json.loads(args.rai_json.read_text(encoding="utf-8"))
        if not isinstance(rai, dict):
            print("rai-json must be an object", file=sys.stderr)
            return 2
    qualification = None
    if args.qualification_json is not None:
        qualification = json.loads(args.qualification_json.read_text(encoding="utf-8"))
        if not isinstance(qualification, dict):
            print("qualification-json must be an object", file=sys.stderr)
            return 2
    try:
        dataset, missing_rai = build_croissant11(
            args.data_path,
            name=args.name,
            url=args.url,
            license_id=args.license,
            creator=args.creator,
            source_url=args.source_url,
            description_key=args.description_key,
            rai=rai,
            qualification=qualification,
        )
    except ValueError as exc:
        print(f"FAIL-CLOSED: {exc}", file=sys.stderr)
        return 2

    payload = serialize(dataset)
    if args.out is not None:
        args.out.write_bytes(payload)
        print(f"wrote {args.out} ({len(payload)} bytes, {VOCABULARY_VERSION})", file=sys.stderr)
    else:
        sys.stdout.buffer.write(payload)
    if missing_rai:
        print(
            "missing (NOT filled, never invented): " + ", ".join(missing_rai),
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
