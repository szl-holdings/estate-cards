# SPDX-License-Identifier: Apache-2.0
"""Dataset factory acceptance tests. Synthetic fixtures only: no network, no secrets.

Covers exact revision replay, missing and unknown rights, mismatched hashes,
split overlap, schema drift, duplicate records, a missing observation, the
private/public export boundary, deterministic output and behaviour under
``python -O``.
"""
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from weaver import dataset_evidence_graph as graph
from weaver import dataset_manifest as dm
from weaver import dataset_profile as dp
from weaver import recipe_binding as rb
from weaver import training_admission as ta

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("croissant11", ROOT / "tools" / "croissant11.py")
croissant11 = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(croissant11)

REV = "a" * 40
REV2 = "b" * 40
T0 = "2026-12-29T10:00:00Z"
T1 = "2026-12-29T11:00:00Z"
ROW_MARKER = "synthetic-row-marker-7f3c"
TRAIN = [{"text": f"{ROW_MARKER} train {i}", "label": "pos" if i % 4 else "neg", "n": i}
         for i in range(40)]
TEST = [{"text": f"{ROW_MARKER} test {i}", "label": "pos" if i % 2 else "neg", "n": i}
        for i in range(12)]
RIGHTS = {"status": "ATTESTED", "license": "MIT", "collection_basis": "synthetic fixture",
          "permitted_uses": ["evaluation", "training", "redistribution"],
          "attested_by": "fixture attestor", "attested_at": T0, "evidence_sha256": "c" * 64}
NO_RIGHTS = {"status": "MISSING", "license": None, "collection_basis": None,
             "permitted_uses": [], "attested_by": None, "attested_at": None,
             "evidence_sha256": None}
ACCESS = {"status": "ACCESSIBLE", "revision": REV, "observed_at": T0}


def write_jsonl(path, rows):
    path.write_bytes(("\n".join(json.dumps(row, sort_keys=True) for row in rows) + "\n")
                     .encode("utf-8"))


class Fixture:
    """A synthetic two-split dataset on disk, its profile and its manifest row."""

    def __init__(self, tmp, train=None, test=None, rights=None, repo="SZLHOLDINGS/fixture",
                 revision=REV, visibility="public", quality=()):
        self.root = Path(tmp)
        write_jsonl(self.root / "train.jsonl", TRAIN if train is None else train)
        write_jsonl(self.root / "test.jsonl", TEST if test is None else test)
        self.splits = {"train": [self.root / "train.jsonl"], "test": [self.root / "test.jsonl"]}
        self.report = dp.profile(self.splits, root=self.root, label_field="label")
        blocks = dp.manifest_blocks(self.report, {"train": "train", "test": "heldout"}, T0)
        self.entry = {
            "id": dm.dataset_id(repo), "revision": revision, "visibility": visibility,
            "provider": {"status": "REPORTED", "observed_at": T0, "source": "hub-api",
                         "license_tag": "mit", "last_modified": None},
            "rights": copy.deepcopy(RIGHTS if rights is None else rights),
            "lineage": [], "limitations": ["synthetic fixture"], "quality": list(quality),
            **blocks,
        }

    def manifest(self, scope="public-only"):
        return {"schema": dm.SCHEMA, "scope": scope, "observed_at": T0, "datasets": [self.entry]}

    def assess(self, purpose="training", access=ACCESS, replay="same"):
        return ta.assess(self.entry, purpose=purpose, access=access, assessed_at=T1,
                         replay=self.report if replay == "same" else replay)

    def approval(self, record):
        return {"approved_by": "fixture owner", "approved_at": T1,
                "dataset": record["dataset"], "revision": record["revision"],
                "purpose": record["purpose"], "assessment_sha256": ta.record_sha256(record)}

    def admit(self, record, approval=None):
        access = dict(ACCESS, revision=self.entry["revision"])
        return ta.admit(record, self.approval(record) if approval is None else approval,
                        entry=self.entry, access=access, replay=self.report)

    def admitted(self, purpose):
        access = dict(ACCESS, revision=self.entry["revision"])
        return self.admit(self.assess(purpose, access=access))


class DatasetFactoryTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def fixture(self, name="a", **kwargs):
        path = self.tmp / name
        path.mkdir()
        return Fixture(path, **kwargs)

    # exact revision replay -------------------------------------------------
    def test_exact_revision_replay_is_review_ready_and_never_self_admits(self):
        fx = self.fixture()
        record = fx.assess()
        self.assertEqual(record["state"], "ELIGIBLE_FOR_OWNER_REVIEW")
        self.assertEqual(record["reasons"], [])
        self.assertIs(record["admission_authorized"], False)
        self.assertEqual(record["next_action"]["code"], "OWNER_REVIEW")
        replayed = dp.profile(fx.splits, root=fx.root, label_field="label")
        self.assertEqual(dp.canonical_bytes(replayed), dp.canonical_bytes(fx.report))
        self.assertEqual(record["profile_sha256"], fx.entry["measured"]["profile_sha256"])

    def test_owner_approval_must_name_the_exact_assessment(self):
        fx = self.fixture()
        record = fx.assess()
        approval = dict(fx.approval(record), assessment_sha256="0" * 64)
        with self.assertRaises(ta.AdmissionError):
            fx.admit(record, approval)
        approval["assessment_sha256"] = ta.record_sha256(record)
        admitted = fx.admit(record, approval)
        self.assertEqual(admitted["state"], "ADMITTED")
        self.assertTrue(ta.is_admitted(admitted, fx.entry, "training"))
        self.assertFalse(ta.is_admitted(admitted, fx.entry, "evaluation"))
        forged = dict(record, state="ADMITTED", admission_authorized=True)
        self.assertFalse(ta.is_admitted(forged, fx.entry, "training"))
        held = self.fixture("held", rights=NO_RIGHTS)
        with self.assertRaises(ta.AdmissionError):
            held.admit(held.assess())
        renamed = dict(admitted, approval=dict(admitted["approval"], approved_by=""))
        self.assertFalse(ta.is_admitted(renamed, fx.entry, "training"))

    def test_hand_written_review_ready_assessment_is_refused(self):
        held = self.fixture(rights=NO_RIGHTS)
        code, text = ta.READY_ACTION
        forged = dict(held.assess(), state="ELIGIBLE_FOR_OWNER_REVIEW", reasons=[],
                      next_action={"code": code, "text": text})
        with self.assertRaises(ta.AdmissionError) as ctx:
            held.admit(forged)
        self.assertEqual(str(ctx.exception), "assessment does not match the supplied evidence")
        good = self.fixture("good")
        stale = good.assess()
        good.entry["rights"] = copy.deepcopy(NO_RIGHTS)  # rights withdrawn after the assessment
        with self.assertRaises(ta.AdmissionError):
            good.admit(stale)

    def test_inaccessible_or_unread_revision_holds(self):
        fx = self.fixture()
        gone = fx.assess(access={"status": "INACCESSIBLE", "revision": REV, "observed_at": T0})
        self.assertEqual((gone["state"], gone["next_action"]["code"]),
                         ("HOLD", "REVISION_INACCESSIBLE"))
        moved = fx.assess(access={"status": "ACCESSIBLE", "revision": REV2, "observed_at": T0})
        self.assertEqual(moved["reasons"], ["REVISION_ACCESS_UNVERIFIED"])
        unread = fx.assess(access={"status": "UNVERIFIED", "revision": REV, "observed_at": None})
        self.assertEqual(unread["reasons"], ["REVISION_ACCESS_UNVERIFIED"])

    # rights ----------------------------------------------------------------
    def test_missing_rights_hold(self):
        record = self.fixture(rights=NO_RIGHTS).assess()
        self.assertEqual(record["state"], "HOLD")
        self.assertEqual(record["reasons"], ["RIGHTS_MISSING"])
        self.assertEqual(record["next_action"]["code"], "RIGHTS_MISSING")

    def test_unknown_and_unverified_rights_hold(self):
        for status in ("UNKNOWN", "UNVERIFIED"):
            rights = dict(NO_RIGHTS, status=status, license="MIT")
            record = self.fixture(status.lower(), rights=rights).assess()
            self.assertEqual(record["reasons"], ["RIGHTS_" + status])

    def test_provider_licence_tag_is_not_a_rights_attestation(self):
        fx = self.fixture(rights=NO_RIGHTS)
        self.assertEqual(fx.entry["provider"]["license_tag"], "mit")
        self.assertEqual(fx.assess()["state"], "HOLD")
        claimed = dict(NO_RIGHTS, status="UNVERIFIED", permitted_uses=["training"])
        fx.entry["rights"] = claimed
        with self.assertRaises(dm.ManifestError):
            dm.validate(fx.manifest())

    def test_use_outside_attested_rights_holds(self):
        rights = dict(RIGHTS, permitted_uses=["evaluation"])
        fx = self.fixture(rights=rights)
        self.assertEqual(fx.assess("training")["reasons"], ["USE_NOT_PERMITTED"])
        self.assertEqual(fx.assess("evaluation")["state"], "ELIGIBLE_FOR_OWNER_REVIEW")
        self.assertEqual(fx.assess("release")["reasons"], ["USE_NOT_PERMITTED"])

    # bytes -----------------------------------------------------------------
    def test_mismatched_hashes_hold(self):
        fx = self.fixture()
        write_jsonl(fx.root / "train.jsonl", TRAIN[:-1] + [dict(TRAIN[-1], n=999)])
        replay = dp.profile(fx.splits, root=fx.root, label_field="label")
        record = fx.assess(replay=replay)
        self.assertEqual(record["state"], "HOLD")
        self.assertIn("HASH_MISMATCH", record["reasons"])
        self.assertEqual(record["next_action"]["code"], "HASH_MISMATCH")

    def test_missing_observation_holds(self):
        fx = self.fixture()
        fx.entry["measured"] = {"status": "UNAVAILABLE", "observed_at": None, "files": [],
                                "row_count": None, "profile_sha256": None}
        fx.entry["schema"] = {"status": "UNAVAILABLE", "fields": []}
        fx.entry["splits"] = {"status": "NONE_DECLARED", "definitions": []}
        record = fx.assess(replay=None)
        self.assertEqual(record["reasons"], ["MISSING_OBSERVATION", "SPLITS_NOT_DECLARED"])
        self.assertEqual(record["next_action"]["code"], "MISSING_OBSERVATION")
        self.assertEqual(self.fixture("b").assess(replay=None)["reasons"], ["REPLAY_MISSING"])

    def test_unavailable_measurement_cannot_carry_numbers(self):
        fx = self.fixture()
        fx.entry["measured"] = dict(fx.entry["measured"], status="UNAVAILABLE")
        with self.assertRaises(dm.ManifestError):
            dm.validate(fx.manifest())

    # splits ----------------------------------------------------------------
    def test_split_overlap_holds_and_reports_only_a_count(self):
        fx = self.fixture(test=TEST + TRAIN[:3])
        self.assertEqual(fx.report["overlap"], [{"a": "test", "b": "train", "shared_rows": 3}])
        self.assertEqual(fx.entry["splits"]["status"], "UNVERIFIED")
        record = fx.assess()
        self.assertEqual(record["reasons"], ["SPLITS_UNVERIFIED", "SPLIT_OVERLAP"])

    def test_schema_drift_between_splits_holds(self):
        drifted = [{"text": row["text"], "label": row["label"], "n": str(row["n"]), "extra": 1}
                   for row in TEST]
        path = self.tmp / "drift"
        path.mkdir()
        write_jsonl(path / "train.jsonl", TRAIN)
        write_jsonl(path / "test.jsonl", drifted)
        report = dp.profile({"train": [path / "train.jsonl"], "test": [path / "test.jsonl"]},
                            root=path)
        self.assertEqual(report["schema_drift"], [{"a": "test", "b": "train", "only_a": ["extra"],
                                                   "only_b": [], "type_changed": ["n"]}])
        with self.assertRaises(dp.ProfileError):
            dp.manifest_blocks(report, {"train": "train", "test": "heldout"}, T0)

    def test_schema_drift_from_the_recorded_revision_holds(self):
        fx = self.fixture()
        write_jsonl(fx.root / "train.jsonl", [dict(row, added=True) for row in TRAIN])
        replay = dp.profile(fx.splits, root=fx.root, label_field="label")
        self.assertIn("HASH_MISMATCH", fx.assess(replay=replay)["reasons"])
        fx.entry["measured"]["files"] = sorted(
            (f for s in replay["splits"].values() for f in s["files"]), key=lambda f: f["path"])
        reasons = fx.assess(replay=replay)["reasons"]
        self.assertIn("SCHEMA_DRIFT_FROM_RECORD", reasons)
        self.assertIn("SPLIT_SCHEMA_DRIFT", reasons)

    def test_duplicate_records_hold_until_reviewed(self):
        fx = self.fixture(train=TRAIN + TRAIN[:2])
        self.assertEqual(fx.report["splits"]["train"]["duplicate_rows"], 2)
        self.assertEqual(fx.assess()["reasons"], ["DUPLICATE_RECORDS_UNREVIEWED"])
        wrong = self.fixture("wrong", train=TRAIN + TRAIN[:2], quality=[
            {"check": "duplicate_rows", "status": "ACCEPTED", "value": 1, "observed_at": T0}])
        self.assertEqual(wrong.assess()["reasons"], ["DUPLICATE_RECORDS_UNREVIEWED"])
        accepted = self.fixture("ok", train=TRAIN + TRAIN[:2], quality=[
            {"check": "duplicate_rows", "status": "ACCEPTED", "value": 2, "observed_at": T0}])
        self.assertEqual(accepted.assess()["state"], "ELIGIBLE_FOR_OWNER_REVIEW")

    def test_class_balance_is_reported_without_labels(self):
        balance = self.fixture().report["splits"]["train"]["label_balance"]
        self.assertEqual(balance, {"field": "label", "classes": 2, "largest_class_rows": 30,
                                   "smallest_class_rows": 10, "rows_without_label": 0})

    def test_keyed_commitments_differ_and_need_a_real_key(self):
        fx = self.fixture()
        keyed = dp.profile(fx.splits, root=fx.root, key=b"k" * 32)
        self.assertEqual(keyed["commitment"], "hmac-sha256")
        self.assertNotEqual(keyed["splits"]["test"]["commitment_sha256"],
                            fx.report["splits"]["test"]["commitment_sha256"])
        with self.assertRaises(dp.ProfileError):
            dp.profile(fx.splits, root=fx.root, key=b"short")

    def test_unsupported_or_malformed_inputs_are_refused(self):
        (self.tmp / "x.parquet").write_bytes(b"PAR1")
        (self.tmp / "bad.jsonl").write_bytes(b"{not json}\n")
        (self.tmp / "list.jsonl").write_bytes(b"[1]\n")
        for name in ("x.parquet", "bad.jsonl", "list.jsonl"):
            with self.assertRaises(dp.ProfileError):
                dp.profile({"train": [self.tmp / name]}, root=self.tmp)
        with self.assertRaises(dp.ProfileError):
            dp.profile({"train": [ROOT / "LICENSE"]}, root=self.tmp)

    # manifest --------------------------------------------------------------
    def test_manifest_is_deterministic_and_revisions_are_immutable(self):
        fx = self.fixture()
        manifest = fx.manifest()
        first = dm.canonical_bytes(manifest)
        shuffled = json.loads(json.dumps(manifest))
        shuffled["datasets"][0] = dict(reversed(list(shuffled["datasets"][0].items())))
        self.assertEqual(dm.canonical_bytes(shuffled), first)
        self.assertEqual(dm.canonical_bytes(json.loads(first)), first)
        newer = copy.deepcopy(fx.entry)
        newer["revision"] = REV2
        grown = dm.add_revision(manifest, newer)
        self.assertEqual([row["revision"] for row in grown["datasets"]], [REV, REV2])
        self.assertEqual(dm.add_revision(grown, fx.entry), grown)
        rewritten = copy.deepcopy(fx.entry)
        rewritten["limitations"] = ["rewritten"]
        with self.assertRaises(dm.ManifestError):
            dm.add_revision(grown, rewritten)
        self.assertIsNone(dm.find(grown, fx.entry["id"], "c" * 40))

    def test_manifest_rejects_mutable_revisions_and_unknown_keys(self):
        fx = self.fixture()
        for mutate in (lambda e: e.update(revision="main"),
                       lambda e: e.update(extra=1),
                       lambda e: e["provider"].update(status="MEASURED"),
                       lambda e: e["rights"].update(permitted_uses=["anything"]),
                       lambda e: e["splits"]["definitions"][0].update(files=["missing.jsonl"])):
            entry = copy.deepcopy(fx.entry)
            mutate(entry)
            with self.assertRaises(dm.ManifestError):
                dm.validate(dict(fx.manifest(), datasets=[entry]))

    def test_private_public_export_boundary(self):
        public = self.fixture("pub")
        private = self.fixture("priv", repo="SZLHOLDINGS/private-secret-name", revision=REV2,
                               visibility="private")
        both = {"schema": dm.SCHEMA, "scope": "approved-environment", "observed_at": T0,
                "datasets": [public.entry, private.entry]}
        with self.assertRaises(dm.ManifestError):
            dm.validate(dict(both, scope="public-only"))
        exported, withheld = dm.export_public(both)
        self.assertEqual(withheld, {"withheld_private_revisions": 1,
                                    "withheld_lineage_inputs": 0, "withheld_lineage_tools": 0})
        out = graph.canonical_bytes(graph.build(
            both, observed_at=T1,
            profiles={dm.revision_id(public.entry): public.report,
                      dm.revision_id(private.entry): private.report},
            assessments=[public.assess(), private.assess(access=dict(ACCESS, revision=REV2))]))
        for blob in (dm.canonical_bytes(exported), out):
            self.assertNotIn(b"private-secret-name", blob)
            self.assertNotIn(REV2.encode(), blob)
        built = json.loads(out)
        self.assertEqual(built["withheld"], {"unmatched_profiles": 1,
                                             "withheld_admission_records": 1,
                                             "withheld_lineage_inputs": 0,
                                             "withheld_lineage_tools": 0,
                                             "withheld_private_revisions": 1})

    def test_an_uncompared_split_pair_is_never_verified(self):
        fx = self.fixture()
        report = copy.deepcopy(fx.report)
        report["overlap"] = []
        with self.assertRaises(dp.ProfileError) as ctx:
            dp.manifest_blocks(report, {"train": "train", "test": "heldout"}, T0)
        self.assertEqual(str(ctx.exception), "OVERLAP_NOT_MEASURED_FOR_EVERY_PAIR")

    def test_a_recorded_type_that_differs_from_the_replay_holds(self):
        fx = self.fixture()
        field = next(f for f in fx.entry["schema"]["fields"] if f["name"] == "n")
        field["nullable"] = not field["nullable"]
        self.assertIn("SCHEMA_DRIFT_FROM_RECORD", fx.assess()["reasons"])

    def test_lineage_activity_is_a_code_not_free_text(self):
        fx = self.fixture()
        fx.entry["lineage"] = [{"activity": "filtered from SZLHOLDINGS/private-name", "at": T0,
                                "tool": None, "inputs": []}]
        with self.assertRaises(dm.ManifestError):
            dm.validate(fx.manifest())

    def test_public_lineage_never_names_a_private_source(self):
        private = self.fixture("priv", repo="SZLHOLDINGS/private-secret-name", revision=REV2,
                               visibility="private")
        source = self.fixture("src", repo="SZLHOLDINGS/public-source")
        public = self.fixture("pub")
        public.entry["lineage"] = [{
            "activity": "filter", "at": T0, "tool": "tool:szl-holdings/private-tool@" + REV,
            "inputs": [dm.revision_id(private.entry), dm.revision_id(source.entry),
                       "dataset:SZLHOLDINGS/not-in-manifest@" + "d" * 40]}]
        both = {"schema": dm.SCHEMA, "scope": "approved-environment", "observed_at": T0,
                "datasets": [public.entry, private.entry, source.entry]}
        exported, withheld = dm.export_public(both)
        self.assertEqual(withheld, {"withheld_private_revisions": 1,
                                    "withheld_lineage_inputs": 2, "withheld_lineage_tools": 1})
        built = graph.build(both, observed_at=T1)
        for blob in (dm.canonical_bytes(exported), graph.canonical_bytes(built)):
            for needle in (b"private-secret-name", b"private-tool", b"not-in-manifest",
                           REV2.encode()):
                self.assertNotIn(needle, blob)
        step = [n for n in built["nodes"] if n["kind"] == "transformation"]
        self.assertEqual(len(step), 1)
        self.assertIn({"source": dm.revision_id(source.entry), "target": step[0]["id"],
                       "kind": "USED_BY"}, built["edges"])
        looped = copy.deepcopy(both)
        looped["datasets"][2]["lineage"] = [{"activity": "loop", "at": T0, "tool": None,
                                             "inputs": [dm.revision_id(public.entry)]}]
        with self.assertRaises(graph.GraphError):
            graph.build(looped, observed_at=T1)

    def test_no_row_content_or_label_leaves_the_environment(self):
        fx = self.fixture()
        binding = rb.bind(self.recipe(fx), fx.manifest(),
                          [fx.admitted("training"), fx.admitted("evaluation")])
        outputs = [dp.canonical_bytes(fx.report), dm.canonical_bytes(fx.manifest()),
                   ta.canonical_bytes(fx.assess()), rb.canonical_bytes(binding),
                   graph.canonical_bytes(graph.build(
                       fx.manifest(), observed_at=T1,
                       profiles={dm.revision_id(fx.entry): fx.report},
                       assessments=[fx.assess()], bindings=[binding]))]
        for blob in outputs:
            for needle in (ROW_MARKER.encode(), b'"pos"', b'"neg"', b"fixture attestor"
                           if blob is outputs[-1] else ROW_MARKER.encode()):
                self.assertNotIn(needle, blob)

    # recipe binding ----------------------------------------------------------
    def recipe(self, fx, heldout_split="test"):
        commitment = fx.report["splits"]["test"]["commitment_sha256"]
        return {"recipe_id": "fixture-recipe",
                "training": [{"dataset": fx.entry["id"], "revision": REV, "split": "train"}],
                "heldout": [{"dataset": fx.entry["id"], "revision": REV, "split": heldout_split,
                             "commitment_sha256": commitment}]}

    def test_recipe_binds_only_admitted_exact_revisions(self):
        fx = self.fixture()
        admissions = [fx.admitted("training"), fx.admitted("evaluation")]
        binding = rb.bind(self.recipe(fx), fx.manifest(), admissions)
        self.assertIs(binding["launch_authorized"], False)
        self.assertEqual(rb.bind(self.recipe(fx), fx.manifest(), admissions), binding)
        self.assertTrue(rb.verify(binding, fx.manifest(), admissions))
        with self.assertRaises(rb.BindingError):
            rb.verify(binding, fx.manifest(), [])
        revoked = copy.deepcopy(fx.manifest())
        revoked["datasets"][0]["rights"] = copy.deepcopy(NO_RIGHTS)
        with self.assertRaises(rb.BindingError):
            rb.verify(binding, revoked, admissions)
        swapped = copy.deepcopy(binding)
        swapped["training"], swapped["heldout"] = swapped["heldout"], swapped["training"]
        swapped["binding_sha256"] = rb._digest(swapped)
        with self.assertRaises(rb.BindingError):
            rb.verify(swapped, fx.manifest(), admissions)
        with self.assertRaises(rb.BindingError) as ctx:
            rb.bind(self.recipe(fx), fx.manifest(), [admissions[1]])
        self.assertEqual(str(ctx.exception), "DATASET_NOT_ADMITTED_FOR_TRAINING")
        with self.assertRaises(rb.BindingError) as ctx:
            rb.bind(self.recipe(fx), fx.manifest(), [fx.assess("training"), admissions[1]])
        self.assertEqual(str(ctx.exception), "DATASET_NOT_ADMITTED_FOR_TRAINING")
        other = dict(self.recipe(fx))
        other["training"] = [dict(other["training"][0], revision=REV2)]
        with self.assertRaises(rb.BindingError) as ctx:
            rb.bind(other, fx.manifest(), admissions)
        self.assertEqual(str(ctx.exception), "REVISION_NOT_IN_MANIFEST")

    def test_heldout_split_is_frozen_and_never_trains(self):
        fx = self.fixture()
        admissions = [fx.admitted("training"), fx.admitted("evaluation")]
        leaking = self.recipe(fx)
        leaking["training"] = [dict(leaking["training"][0], split="test")]
        with self.assertRaises(rb.BindingError) as ctx:
            rb.bind(leaking, fx.manifest(), admissions)
        self.assertEqual(str(ctx.exception), "SEALED_OR_HELDOUT_SPLIT_USED_FOR_TRAINING")
        moved = self.recipe(fx)
        moved["heldout"][0]["commitment_sha256"] = "d" * 64
        with self.assertRaises(rb.BindingError) as ctx:
            rb.bind(moved, fx.manifest(), admissions)
        self.assertEqual(str(ctx.exception), "HELDOUT_COMMITMENT_MISMATCH")
        binding = rb.bind(self.recipe(fx), fx.manifest(), admissions)
        tampered = dict(binding, launch_authorized=True)
        with self.assertRaises(rb.BindingError) as ctx:
            rb.verify(tampered, fx.manifest(), admissions)
        self.assertEqual(str(ctx.exception), "BINDING_TAMPERED")
        changed = copy.deepcopy(fx.manifest())
        changed["datasets"][0]["splits"]["definitions"][0]["commitment_sha256"] = "e" * 64
        with self.assertRaises(rb.BindingError):
            rb.verify(binding, changed, admissions)

    def test_sealed_split_binds_only_with_a_measured_comparison(self):
        fx = self.fixture()
        vault = self.tmp / "custodian"
        vault.mkdir()
        sealed_rows = [{"text": f"{ROW_MARKER} sealed {i}", "label": "pos", "n": i} for i in range(5)]
        write_jsonl(vault / "sealed.jsonl", sealed_rows)
        train_key = f"{fx.entry['id']}@{REV}#train"
        vault_key = f"{fx.entry['id']}@{REV}#vault"
        compare = lambda: dp.profile({train_key: [fx.root / "train.jsonl"],
                                      vault_key: [vault / "sealed.jsonl"]}, root=self.tmp)
        report = compare()
        fx.entry["splits"]["definitions"].append({
            "name": "vault", "role": "sealed", "files": [], "row_count": 5,
            "commitment_sha256": report["splits"][vault_key]["commitment_sha256"]})
        admissions = [fx.admitted("training"), fx.admitted("evaluation")]
        recipe = {"recipe_id": "sealed-eval",
                  "training": [{"dataset": fx.entry["id"], "revision": REV, "split": "train"}],
                  "heldout": [{"dataset": fx.entry["id"], "revision": REV, "split": "vault",
                               "commitment_sha256":
                                   report["splits"][vault_key]["commitment_sha256"]}]}
        with self.assertRaises(rb.BindingError) as ctx:
            rb.bind(recipe, fx.manifest(), admissions)
        self.assertEqual(str(ctx.exception), "SEALED_OVERLAP_NOT_MEASURED")
        bound = rb.bind(recipe, fx.manifest(), admissions, [report])
        self.assertEqual(bound["overlap_evidence"][0]["shared_rows"], 0)
        self.assertNotIn(ROW_MARKER.encode(), rb.canonical_bytes(bound))
        write_jsonl(vault / "sealed.jsonl", sealed_rows + TRAIN[:1])
        with self.assertRaises(rb.BindingError) as ctx:
            rb.bind(recipe, fx.manifest(), admissions, [compare()])
        self.assertEqual(str(ctx.exception), "OVERLAP_EVIDENCE_NOT_BOUND_TO_SPLITS")
        leaking = dict(recipe, training=[{"dataset": fx.entry["id"], "revision": REV,
                                          "split": "vault"}])
        with self.assertRaises(rb.BindingError) as ctx:
            rb.bind(leaking, fx.manifest(), admissions, [report])
        self.assertEqual(str(ctx.exception), "SEALED_OR_HELDOUT_SPLIT_USED_FOR_TRAINING")

    def test_cross_revision_overlap_must_be_measured(self):
        a = self.fixture("a")
        other = [{"text": f"other {i}", "label": "pos", "n": i} for i in range(40)]
        b = self.fixture("b", repo="SZLHOLDINGS/other", revision=REV2, train=other,
                         test=TEST + TRAIN[:4])
        manifest = {"schema": dm.SCHEMA, "scope": "public-only", "observed_at": T0,
                    "datasets": [a.entry, b.entry]}
        admissions = [a.admitted("training"), b.admitted("evaluation")]
        a_key, b_key = f"{a.entry['id']}@{REV}#train", f"{b.entry['id']}@{REV2}#test"
        shared = dp.profile({a_key: [a.root / "train.jsonl"], b_key: [b.root / "test.jsonl"]},
                            root=self.tmp)
        recipe = {"recipe_id": "cross",
                  "training": [{"dataset": a.entry["id"], "revision": REV, "split": "train"}],
                  "heldout": [{"dataset": b.entry["id"], "revision": REV2, "split": "test",
                               "commitment_sha256":
                                   b.report["splits"]["test"]["commitment_sha256"]}]}
        with self.assertRaises(rb.BindingError) as ctx:
            rb.bind(recipe, manifest, admissions)
        self.assertEqual(str(ctx.exception), "CROSS_REVISION_OVERLAP_NOT_MEASURED")
        self.assertEqual(shared["overlap"][0]["shared_rows"], 4)
        with self.assertRaises(rb.BindingError) as ctx:
            rb.bind(recipe, manifest, admissions, [shared])
        self.assertEqual(str(ctx.exception), "TRAINING_HELDOUT_OVERLAP")
        claimed = copy.deepcopy(shared)
        claimed["overlap"][0]["shared_rows"] = 0
        claimed["splits"][b_key]["commitment_sha256"] = "f" * 64
        with self.assertRaises(rb.BindingError) as ctx:
            rb.bind(recipe, manifest, admissions, [claimed])
        self.assertEqual(str(ctx.exception), "OVERLAP_EVIDENCE_NOT_BOUND_TO_SPLITS")
        for junk in ({"a": a_key, "b": b_key, "shared_rows": 0, "profile_sha256": "f" * 64},
                     "not a report"):
            with self.assertRaises(rb.BindingError) as ctx:
                rb.bind(recipe, manifest, admissions, [junk])
            self.assertEqual(str(ctx.exception), "OVERLAP_EVIDENCE_INVALID")
        c = self.fixture("c", repo="SZLHOLDINGS/clean", revision=REV2, train=other)
        clean_manifest = dict(manifest, datasets=[a.entry, c.entry])
        c_key = f"{c.entry['id']}@{REV2}#test"
        clean = dp.profile({a_key: [a.root / "train.jsonl"], c_key: [c.root / "test.jsonl"]},
                           root=self.tmp)
        clean_recipe = dict(recipe, heldout=[{
            "dataset": c.entry["id"], "revision": REV2, "split": "test",
            "commitment_sha256": c.report["splits"]["test"]["commitment_sha256"]}])
        clean_admissions = [admissions[0], c.admitted("evaluation")]
        bound = rb.bind(clean_recipe, clean_manifest, clean_admissions, [clean])
        self.assertEqual(len(bound["overlap_evidence"]), 1)
        self.assertTrue(rb.verify(bound, clean_manifest, clean_admissions, [clean]))
        with self.assertRaises(rb.BindingError):
            rb.verify(bound, clean_manifest, clean_admissions)

    # evidence graph ----------------------------------------------------------
    def test_evidence_graph_is_deterministic_and_marks_unmeasured_facts(self):
        fx = self.fixture(rights=NO_RIGHTS)
        kwargs = {"observed_at": T1, "assessments": [fx.assess()]}
        built = graph.build(fx.manifest(), **kwargs)
        self.assertEqual(graph.canonical_bytes(built),
                         graph.canonical_bytes(graph.build(fx.manifest(), **kwargs)))
        nodes = {node["id"]: node for node in built["nodes"]}
        rid = dm.revision_id(fx.entry)
        self.assertEqual(nodes[f"metric:{rid}#profile"]["state"], "UNAVAILABLE")
        self.assertNotIn("value", nodes[f"metric:{rid}#profile"]["detail"])
        self.assertEqual(nodes["rights:" + rid]["state"], "MISSING")
        admission = nodes[f"admission:{rid}#training"]
        self.assertEqual(admission["state"], "HOLD")
        self.assertEqual(admission["detail"]["next_action_code"], "RIGHTS_MISSING")
        ids = set(nodes)
        self.assertTrue(all(e["source"] in ids and e["target"] in ids for e in built["edges"]))
        with_profile = graph.build(fx.manifest(), profiles={rid: fx.report}, **kwargs)
        measured = {n["id"]: n for n in with_profile["nodes"]}
        self.assertEqual(measured[f"metric:{rid}#duplicate_rows"]["detail"]["value"], 0)
        self.assertEqual(measured[f"metric:{rid}#duplicate_rows"]["state"], "MEASURED")
        stale = copy.deepcopy(fx.report)
        stale["splits"]["train"]["rows"] += 1
        mismatch = graph.build(fx.manifest(), profiles={rid: stale}, **kwargs)
        self.assertEqual({n["id"]: n for n in mismatch["nodes"]}
                         [f"metric:{rid}#duplicate_rows"]["state"], "MISMATCH")

    # croissant ---------------------------------------------------------------
    def test_croissant_default_bytes_are_unchanged_and_extension_is_opt_in(self):
        payload = self.tmp / "fixture.json"
        payload.write_text(json.dumps({"rows": [{"a": 1}, {"a": 2}]}) + "\n", encoding="utf-8")
        args = dict(name="fixture", url="https://example.invalid/d", license_id="MIT",
                    description="fixture description (supplied by test)")
        plain, _ = croissant11.build_croissant11(payload, **args)
        self.assertNotIn("identifier", plain)
        self.assertNotIn("prov", plain["@context"])
        fx = self.fixture()
        digest = croissant11.sha256_file(payload)
        fx.entry["measured"]["files"][0]["sha256"] = digest
        fx.entry["lineage"] = [{"activity": "filter", "inputs": ["dataset:SZLHOLDINGS/src@" + REV2],
                                "tool": "tool:szl-holdings/estate-cards@" + REV, "at": T0}]
        qualified, notes = croissant11.build_croissant11(payload, qualification=fx.entry, **args)
        self.assertEqual(qualified["identifier"], dm.revision_id(fx.entry))
        self.assertEqual(qualified["prov:wasDerivedFrom"], [{"@id": "dataset:SZLHOLDINGS/src@" + REV2}])
        splits = [r for r in qualified["recordSet"] if r["name"] == "splits"][0]
        self.assertEqual([row["splits/url"] for row in splits["data"]],
                         ["cr:TestSplit", "cr:TrainingSplit"])
        self.assertIn("evaluation, redistribution, training", qualified["usageInfo"])
        self.assertEqual(croissant11.serialize(qualified), croissant11.serialize(
            croissant11.build_croissant11(payload, qualification=fx.entry, **args)[0]))
        self.assertEqual(croissant11.serialize(plain), croissant11.serialize(
            croissant11.build_croissant11(payload, **args)[0]))
        held = copy.deepcopy(fx.entry)
        held["rights"] = copy.deepcopy(NO_RIGHTS)
        held["splits"]["status"] = "UNVERIFIED"
        unverified, notes = croissant11.build_croissant11(payload, qualification=held, **args)
        self.assertNotIn("usageInfo", unverified)
        self.assertFalse([r for r in unverified["recordSet"] if r["name"] == "splits"])
        self.assertIn("rights (MISSING, permitted uses not written)", notes)
        self.assertIn("splits (UNVERIFIED, not written)", notes)
        fx.entry["measured"]["files"][0]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            croissant11.build_croissant11(payload, qualification=fx.entry, **args)

    # interpreter modes -------------------------------------------------------
    def test_gates_hold_under_optimized_python(self):
        code = (
            "import json, sys\n"
            "from weaver import dataset_manifest as dm, training_admission as ta\n"
            "entry = json.loads(sys.stdin.read())\n"
            "access = {'status': 'ACCESSIBLE', 'revision': entry['revision'], "
            "'observed_at': '2026-12-29T10:00:00Z'}\n"
            "r = ta.assess(entry, purpose='training', access=access, "
            "assessed_at='2026-12-29T11:00:00Z')\n"
            "bad = dict(entry, revision='main')\n"
            "try:\n"
            "    dm.validate({'schema': dm.SCHEMA, 'scope': 'public-only', "
            "'observed_at': '2026-12-29T10:00:00Z', 'datasets': [bad]})\n"
            "    refused = False\n"
            "except dm.ManifestError:\n"
            "    refused = True\n"
            "print(json.dumps([r['state'], r['reasons'], refused, sys.flags.optimize]))\n")
        fx = self.fixture(rights=NO_RIGHTS)
        seen = []
        for flags in ((), ("-O",), ("-OO",)):
            result = subprocess.run([sys.executable, "-B", *flags, "-c", code], cwd=ROOT,
                                    input=json.dumps(fx.entry), text=True, capture_output=True,
                                    timeout=60, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            seen.append(json.loads(result.stdout))
        self.assertEqual([row[3] for row in seen], [0, 1, 2])
        for row in seen:
            self.assertEqual(row[:3], ["HOLD", ["REPLAY_MISSING", "RIGHTS_MISSING"], True])


if __name__ == "__main__":
    unittest.main()
