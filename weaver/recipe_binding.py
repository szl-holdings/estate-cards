# SPDX-License-Identifier: Apache-2.0
"""Bind a training recipe to exact admitted dataset revisions and frozen held-out splits.

A binding names commits and split commitments, never rows. Sealed and held-out
splits enter only by commitment and can never appear as training input. A
binding is evidence for a launch gate; it starts no training.
"""
from __future__ import annotations

import hashlib
import json
import re

from weaver import dataset_manifest as dm
from weaver import dataset_profile as dp
from weaver import training_admission as ta

SCHEMA = "szl.recipe-binding/v1"
RECIPE_ID = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}\Z")
TRAIN_ROLES = ("train", "validation")
HELDOUT_ROLES = ("test", "heldout", "sealed")


class BindingError(ValueError):
    """The recipe cannot be bound. Carries one stable reason code."""


def _split(row, name):
    for split in row["splits"]["definitions"]:
        if split["name"] == name:
            return split
    raise BindingError("SPLIT_NOT_IN_MANIFEST")


def _refs(rows, keys):
    if not isinstance(rows, list) or not rows:
        raise BindingError("RECIPE_INCOMPLETE")
    out = []
    for ref in rows:
        if not isinstance(ref, dict) or set(ref) != keys:
            raise BindingError("RECIPE_REFERENCE_INVALID")
        out.append(ref)
    return out


def _key(ref):
    return ref["dataset"] + "@" + ref["revision"] + "#" + ref["split"]


def bind(recipe, manifest, admissions, overlap_evidence=()):
    """Return the binding record or raise BindingError.

    ``overlap_evidence`` is a list of ``dataset_profile.profile`` reports. Each
    covers one training/held-out pair and names its two splits by their full
    reference ``dataset id@revision#split``. A report counts only when both of
    its split commitments equal the commitments recorded in the manifest and it
    reports no shared row. The commitments tie the report to the exact splits;
    the shared-row count itself is trusted, because recounting needs the rows.
    Accept reports only from the run that read those rows.

    A pair inside one revision is covered by that revision's verified, replayed
    splits, unless the held-out split is sealed: sealed rows are never replayed,
    so a sealed pair always needs its own report (made by the custodian with the
    same commitment key). An unmeasured pair is refused, not assumed clean.
    """
    if (not isinstance(recipe, dict) or set(recipe) != {"recipe_id", "training", "heldout"}
            or not isinstance(recipe["recipe_id"], str)
            or not RECIPE_ID.fullmatch(recipe["recipe_id"])):
        raise BindingError("RECIPE_INVALID")
    current = dm.validate(manifest)
    training = _refs(recipe["training"], {"dataset", "revision", "split"})
    heldout = _refs(recipe["heldout"], {"dataset", "revision", "split", "commitment_sha256"})
    measured_pairs = {}
    for report in overlap_evidence:
        try:
            names = sorted(report["splits"])
            pair = report["overlap"]
            ok = (report["schema"] == dp.SCHEMA and len(names) == 2 and len(pair) == 1
                  and [pair[0]["a"], pair[0]["b"]] == names
                  and type(pair[0]["shared_rows"]) is int and pair[0]["shared_rows"] >= 0)
            commitments = {name: report["splits"][name]["commitment_sha256"] for name in names}
        except (KeyError, TypeError, IndexError):
            ok = False
        if not ok or frozenset(names) in measured_pairs:
            raise BindingError("OVERLAP_EVIDENCE_INVALID")
        measured_pairs[frozenset(names)] = {"shared_rows": pair[0]["shared_rows"],
                                            "commitments": commitments,
                                            "profile_sha256": dp.profile_sha256(report)}

    def resolve(ref, roles, purpose):
        row = dm.find(current, ref["dataset"], ref["revision"])
        if row is None:
            raise BindingError("REVISION_NOT_IN_MANIFEST")
        split = _split(row, ref["split"])
        if split["role"] not in roles:
            raise BindingError("SEALED_OR_HELDOUT_SPLIT_USED_FOR_TRAINING"
                               if purpose == "training" else "TRAINING_SPLIT_USED_AS_HELDOUT")
        if row["splits"]["status"] != "VERIFIED" or split["commitment_sha256"] is None:
            raise BindingError("SPLIT_COMMITMENT_UNVERIFIED")
        if not any(ta.is_admitted(record, row, purpose) for record in admissions):
            raise BindingError("DATASET_NOT_ADMITTED_FOR_" + purpose.upper())
        return {"dataset": row["id"], "revision": row["revision"], "split": split["name"],
                "role": split["role"], "row_count": split["row_count"],
                "commitment_sha256": split["commitment_sha256"],
                "row_sha256": ta.row_sha256(row)}

    bound_training = [resolve(ref, TRAIN_ROLES, "training") for ref in training]
    bound_heldout = []
    for ref in heldout:
        bound = resolve(ref, HELDOUT_ROLES, "evaluation")
        if ref["commitment_sha256"] != bound["commitment_sha256"]:
            raise BindingError("HELDOUT_COMMITMENT_MISMATCH")
        bound_heldout.append(bound)

    keys = [_key(ref) for ref in bound_training + bound_heldout]
    if len(keys) != len(set(keys)):
        raise BindingError("SPLIT_REFERENCED_TWICE")
    evidence = []
    for train in bound_training:
        for held in bound_heldout:
            same = (train["dataset"], train["revision"]) == (held["dataset"], held["revision"])
            if same and held["role"] != "sealed":
                continue  # compared by that revision's own verified, replayed splits
            item = measured_pairs.get(frozenset((_key(train), _key(held))))
            if item is None:
                raise BindingError("SEALED_OVERLAP_NOT_MEASURED" if same
                                   else "CROSS_REVISION_OVERLAP_NOT_MEASURED")
            if (item["commitments"][_key(train)] != train["commitment_sha256"]
                    or item["commitments"][_key(held)] != held["commitment_sha256"]):
                raise BindingError("OVERLAP_EVIDENCE_NOT_BOUND_TO_SPLITS")
            if item["shared_rows"] != 0:
                raise BindingError("TRAINING_HELDOUT_OVERLAP")
            evidence.append({"a": _key(train), "b": _key(held), "shared_rows": 0,
                             "profile_sha256": item["profile_sha256"]})

    body = {"schema": SCHEMA, "recipe_id": recipe["recipe_id"],
            "training": sorted(bound_training, key=_key),
            "heldout": sorted(bound_heldout, key=_key),
            "overlap_evidence": sorted(evidence, key=lambda e: (e["a"], e["b"])),
            "launch_authorized": False}
    body["binding_sha256"] = _digest(body)
    return body


def _digest(body):
    payload = {k: v for k, v in body.items() if k != "binding_sha256"}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=True, sort_keys=True,
                                     separators=(",", ":")).encode("ascii")).hexdigest()


def canonical_bytes(binding):
    return (json.dumps(binding, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")


def verify(binding, manifest, admissions, overlap_evidence=()):
    """Re-establish a stored binding from current evidence. Returns True or raises.

    The recipe is rebuilt from the stored binding and bound again against the
    current manifest rows, admissions and overlap evidence. Any difference
    (changed rights, a withdrawn admission, a changed split, a role swap, or a
    binding that ``bind`` would never have produced) is refused.
    """
    if (not isinstance(binding, dict) or binding.get("schema") != SCHEMA
            or binding.get("launch_authorized") is not False
            or binding.get("binding_sha256") != _digest(binding)):
        raise BindingError("BINDING_TAMPERED")
    try:
        recipe = {"recipe_id": binding["recipe_id"],
                  "training": [{k: ref[k] for k in ("dataset", "revision", "split")}
                               for ref in binding["training"]],
                  "heldout": [{k: ref[k] for k in ("dataset", "revision", "split",
                                                   "commitment_sha256")}
                              for ref in binding["heldout"]]}
    except (KeyError, TypeError):
        raise BindingError("BINDING_TAMPERED") from None
    if bind(recipe, manifest, admissions, overlap_evidence) != binding:
        raise BindingError("BOUND_EVIDENCE_CHANGED")
    return True
