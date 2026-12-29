# SPDX-License-Identifier: Apache-2.0
"""Dataset release and training-admission state. Fail-closed, one next action.

``assess`` never admits anything. Its best outcome is
ELIGIBLE_FOR_OWNER_REVIEW; only ``admit`` with a named owner approval bound to
the exact assessment digest yields ADMITTED. An admission record is evidence for
a later launch gate. It starts no training and publishes nothing.

Missing or unverified rights, an inaccessible or unread revision, unverified
splits, a missing observation or any byte mismatch keep the dataset on HOLD.
"""
from __future__ import annotations

import hashlib
import json

from weaver import dataset_manifest as dm
from weaver import dataset_profile as dp

SCHEMA = "szl.training-admission/v1"
PURPOSES = {"training": "training", "evaluation": "evaluation", "release": "redistribution"}
ACCESS_STATES = ("ACCESSIBLE", "INACCESSIBLE", "UNVERIFIED")

# Fixed priority order. The first reason present decides the single next action.
NEXT_ACTIONS = (
    ("REVISION_INACCESSIBLE",
     "Restore read access to the recorded commit, or record the new commit as a new "
     "revision. The recorded revision stays in the manifest."),
    ("REVISION_ACCESS_UNVERIFIED",
     "Read the recorded commit from the provider and record the observation time."),
    ("MISSING_OBSERVATION",
     "Profile the files of the recorded commit inside the approved environment."),
    ("REPLAY_MISSING",
     "Replay the profile against the exact recorded commit and supply it to the assessment."),
    ("HASH_MISMATCH",
     "Stop. File bytes differ from the recorded revision. Fetch the exact commit again and "
     "compare digests before any use."),
    ("SCHEMA_DRIFT_FROM_RECORD",
     "Stop. Measured fields differ from the recorded schema. Record the change as a new "
     "revision."),
    ("PROFILE_MISMATCH",
     "Stop. The replayed profile differs from the recorded profile digest. Find the "
     "difference before any use."),
    ("RIGHTS_MISSING",
     "Obtain a rights statement from the dataset's source and have a named person attest it "
     "with an evidence digest."),
    ("RIGHTS_UNKNOWN",
     "Establish the collection basis and licence, then have a named person attest them with "
     "an evidence digest."),
    ("RIGHTS_UNVERIFIED",
     "Have a named person attest the stated rights and bind the attestation to an evidence "
     "digest."),
    ("USE_NOT_PERMITTED",
     "The attested rights do not cover this purpose. Obtain rights for it or use the dataset "
     "only for its permitted uses."),
    ("SPLITS_NOT_DECLARED",
     "Declare the splits and their roles, then measure a commitment for each."),
    ("SPLITS_UNVERIFIED",
     "Measure every split, compare every pair for shared rows and record the commitments."),
    ("SPLIT_OVERLAP",
     "Remove the rows shared between splits and record the result as a new revision."),
    ("SPLIT_SCHEMA_DRIFT",
     "Reconcile the fields that differ between splits and record the result as a new "
     "revision."),
    ("DUPLICATE_RECORDS_UNREVIEWED",
     "Review the duplicate rows: remove them in a new revision, or record an ACCEPTED "
     "duplicate_rows quality check with the measured count."),
)
REASONS = tuple(code for code, _ in NEXT_ACTIONS)
ADMITTED_ACTION = ("NONE", "Admitted for this purpose at this revision only. Launch, "
                   "publication and deployment have their own gates.")
READY_ACTION = ("OWNER_REVIEW",
                "Request owner review of this assessment. Nothing is admitted until the owner "
                "approves this exact assessment digest.")


class AdmissionError(ValueError):
    """The admission request is invalid. No state changes."""


def row_sha256(entry):
    """Digest of one normalized manifest row."""
    return _sha(_entry(entry))


def _sha(value):
    return hashlib.sha256((json.dumps(value, ensure_ascii=True, sort_keys=True,
                                      separators=(",", ":"))).encode("ascii")).hexdigest()


def canonical_bytes(record):
    return (json.dumps(record, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")


def record_sha256(record):
    return hashlib.sha256(canonical_bytes(record)).hexdigest()


def _entry(entry):
    wrapped = dm.validate({"schema": dm.SCHEMA, "scope": "approved-environment",
                           "observed_at": "2000-01-01T00:00:00Z", "datasets": [entry]})
    return wrapped["datasets"][0]


def assess(entry, *, purpose, access, assessed_at, replay=None):
    """Assess one manifest row for one purpose. Returns a HOLD or review-ready record.

    ``access`` is ``{"status", "revision", "observed_at"}`` from a provider read
    of the exact commit. ``replay`` is a fresh ``dataset_profile.profile`` report.
    """
    if purpose not in PURPOSES:
        raise AdmissionError("unknown purpose")
    row = _entry(entry)
    assessed_at = dm._stamp(assessed_at, "assessed_at")
    if (not isinstance(access, dict) or set(access) != {"status", "revision", "observed_at"}
            or access["status"] not in ACCESS_STATES):
        raise AdmissionError("invalid access observation")
    found = set()

    if access["status"] == "INACCESSIBLE":
        found.add("REVISION_INACCESSIBLE")
    elif (access["status"] != "ACCESSIBLE" or access["revision"] != row["revision"]
          or access["observed_at"] is None):
        found.add("REVISION_ACCESS_UNVERIFIED")
    else:
        dm._stamp(access["observed_at"], "access.observed_at")

    measured = row["measured"]["status"] == "MEASURED" and row["schema"]["status"] == "MEASURED"
    if not measured:
        found.add("MISSING_OBSERVATION")
    elif replay is None:
        found.add("REPLAY_MISSING")
    else:
        if not isinstance(replay, dict) or replay.get("schema") != dp.SCHEMA:
            raise AdmissionError("invalid replay profile")
        replay_files = sorted((f for s in replay["splits"].values() for f in s["files"]),
                              key=lambda f: f["path"])
        recorded = {s["name"] for s in row["splits"]["definitions"] if s["role"] != "sealed"}
        if replay_files != row["measured"]["files"]:
            found.add("HASH_MISMATCH")
        else:
            try:
                measured = dp.manifest_blocks(replay, dict.fromkeys(replay["splits"], "train"),
                                              assessed_at)["schema"]
            except dp.ProfileError:
                measured = None
            if measured != row["schema"]:
                found.add("SCHEMA_DRIFT_FROM_RECORD")
            elif (dp.profile_sha256(replay) != row["measured"]["profile_sha256"]
                  or (recorded and recorded != set(replay["splits"]))):
                found.add("PROFILE_MISMATCH")
        if any(pair["shared_rows"] for pair in replay["overlap"]):
            found.add("SPLIT_OVERLAP")
        if replay["schema_drift"]:
            found.add("SPLIT_SCHEMA_DRIFT")
        duplicates = sum(s["duplicate_rows"] for s in replay["splits"].values())
        accepted = any(q["check"] == "duplicate_rows" and q["status"] == "ACCEPTED"
                       and q["value"] == duplicates for q in row["quality"])
        if duplicates and not accepted:
            found.add("DUPLICATE_RECORDS_UNREVIEWED")

    rights = row["rights"]
    if rights["status"] != "ATTESTED":
        found.add("RIGHTS_" + rights["status"])
    elif PURPOSES[purpose] not in rights["permitted_uses"]:
        found.add("USE_NOT_PERMITTED")

    if purpose != "release":
        if row["splits"]["status"] == "NONE_DECLARED":
            found.add("SPLITS_NOT_DECLARED")
        elif row["splits"]["status"] != "VERIFIED":
            found.add("SPLITS_UNVERIFIED")

    reasons = [code for code in REASONS if code in found]
    if len(reasons) != len(found):
        raise AdmissionError("unranked hold reason")  # a new reason must be given a next action
    code, text = next(((c, t) for c, t in NEXT_ACTIONS if c in found), READY_ACTION)
    return {
        "schema": SCHEMA,
        "dataset": row["id"],
        "revision": row["revision"],
        "purpose": purpose,
        "assessed_at": assessed_at,
        "state": "HOLD" if reasons else "ELIGIBLE_FOR_OWNER_REVIEW",
        "reasons": reasons,
        "next_action": {"code": code, "text": text},
        "manifest_row_sha256": _sha(row),
        "profile_sha256": dp.profile_sha256(replay) if replay is not None else None,
        "admission_authorized": False,
    }


def admit(assessment, approval, *, entry, access, replay=None):
    """Bind a named owner approval to one exact assessment. Returns the ADMITTED record.

    The assessment is recomputed from the manifest row, the access observation
    and the replayed profile. A record that ``assess`` would not produce from
    that evidence is refused, so a hand-written "review-ready" record cannot be
    admitted. Record authenticity after that rests on where records are stored
    (a reviewed, signed commit history), not on this module.
    """
    if not isinstance(assessment, dict) or assessment.get("purpose") not in PURPOSES:
        raise AdmissionError("only a review-ready assessment can be admitted")
    recomputed = assess(entry, purpose=assessment["purpose"], access=access,
                        assessed_at=assessment.get("assessed_at"), replay=replay)
    if recomputed != assessment:
        raise AdmissionError("assessment does not match the supplied evidence")
    if (not isinstance(assessment, dict) or assessment.get("schema") != SCHEMA
            or assessment.get("state") != "ELIGIBLE_FOR_OWNER_REVIEW" or assessment.get("reasons")
            or assessment.get("admission_authorized") is not False):
        raise AdmissionError("only a review-ready assessment can be admitted")
    keys = {"approved_by", "approved_at", "dataset", "revision", "purpose", "assessment_sha256"}
    if not isinstance(approval, dict) or set(approval) != keys:
        raise AdmissionError("invalid owner approval")
    for field in ("dataset", "revision", "purpose"):
        if approval[field] != assessment[field]:
            raise AdmissionError("owner approval names a different " + field)
    if approval["assessment_sha256"] != record_sha256(assessment):
        raise AdmissionError("owner approval is not bound to this assessment")
    record = dict(assessment)
    record.update({
        "state": "ADMITTED",
        "next_action": {"code": ADMITTED_ACTION[0], "text": ADMITTED_ACTION[1]},
        "admission_authorized": True,
        "approval": {"approved_by": dm._text(approval["approved_by"], "approved_by"),
                     "approved_at": dm._stamp(approval["approved_at"], "approved_at"),
                     "assessment_sha256": approval["assessment_sha256"]},
    })
    return record


def is_admitted(record, row, purpose):
    """True only for an ADMITTED record that still matches the manifest row exactly."""
    if not isinstance(record, dict) or record.get("state") != "ADMITTED":
        return False
    approval = record.get("approval")
    if not isinstance(approval, dict) or record.get("admission_authorized") is not True:
        return False
    if set(approval) != {"approved_by", "approved_at", "assessment_sha256"}:
        return False
    try:
        dm._text(approval["approved_by"], "approved_by")
        dm._stamp(approval["approved_at"], "approved_at")
    except dm.ManifestError:
        return False
    if record.get("schema") != SCHEMA or record.get("purpose") not in PURPOSES:
        return False
    original = {k: v for k, v in record.items() if k != "approval"}
    code, text = READY_ACTION
    original.update({"state": "ELIGIBLE_FOR_OWNER_REVIEW", "admission_authorized": False,
                     "next_action": {"code": code, "text": text}})
    return (record.get("dataset") == row["id"] and record.get("revision") == row["revision"]
            and record.get("purpose") == purpose and record.get("reasons") == []
            and record.get("manifest_row_sha256") == _sha(_entry(row))
            and approval.get("assessment_sha256") == record_sha256(original))
