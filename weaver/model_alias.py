"""Offline alias-card candidate. Does not publish, rename, qualify, or load models."""
from __future__ import annotations
import hashlib
import json
import re
import unicodedata
from collections.abc import Mapping, Callable

ID = re.compile(r"SZLHOLDINGS/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", re.ASCII)
REV = re.compile(r"[0-9a-f]{40}", re.ASCII)
SHA = re.compile(r"[0-9a-f]{64}", re.ASCII)
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.ASCII)
def _display_name(value: object) -> bool:
    """Require canonical Unicode spelling, Latin letters, and visible separators."""
    if not isinstance(value, str) or not 1 <= len(value) <= 64:
        return False
    if unicodedata.normalize("NFC", value) != value or value != value.strip():
        return False
    def letter(c: str) -> bool:
        return unicodedata.category(c).startswith("L") and unicodedata.name(c, "").startswith("LATIN ")
    return (letter(value[0]) or value[0] in "0123456789") and all(
        letter(c) or c in "0123456789 .'-\u2019" for c in value
    )

def candidate(record: object, *, verify_public: Callable | None = None,
              verify_alias: Callable | None = None) -> dict:
    hold = {"status":"HOLD","card":None,"publication_authorized":False}
    if not isinstance(record, Mapping) or record.get("visibility") != "PUBLIC":
        return hold
    rid, rev = record.get("repo_id"), record.get("revision")
    alias, slug = record.get("display_alias"), record.get("alias_slug")
    digest = record.get("artifact_sha256")
    specs = ((rid,ID),(rev,REV),(slug,SLUG),(digest,SHA))
    if any(not isinstance(v,str) or not pat.fullmatch(v) for v,pat in specs):
        return hold
    if not _display_name(alias) or len(slug) > 96:
        return hold
    if rev == "0"*40 or digest == "0"*64:
        return hold
    # Only these public identity fields participate in the approved mapping.
    # Receipt or prediction objects, raw private paths and arbitrary card
    # content are never copied into the output.
    binding={"repo_id":rid,"revision":rev,"artifact_sha256":digest,
             "display_alias":alias,"alias_slug":slug}
    canonical=json.dumps(binding,ensure_ascii=True,sort_keys=True,separators=(",",":")).encode("ascii")
    try:
        if verify_public is None or verify_alias is None:
            return hold
        if verify_public(rid,rev,digest) is not True or verify_alias(canonical) is not True:
            return hold
    except Exception:
        return hold
    return {"status":"PUBLIC_CARD_CANDIDATE","publication_authorized":False,
            "card":{**binding,"alias_binding_sha256":hashlib.sha256(canonical).hexdigest(),
                    "training_evidence":"NOT_ESTABLISHED_BY_ALIAS",
                    "evaluation_verified":False,"production_authorized":False}}
