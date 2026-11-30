# SPDX-License-Identifier: MIT
"""Synthetic fail-closed Croissant 1.1 builder checks: no network or secrets.

The flagship drift gate is load-bearing: if data/evalten-a11oy-mini-20261129.json
is edited without regenerating data/croissant-11/evalten-a11oy-mini-20261129.jsonld,
these tests fail. Facts are measured from file bytes; nothing is invented.
"""
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "croissant11", REPO_ROOT / "tools" / "croissant11.py"
)
croissant11 = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(croissant11)

FLAGSHIP_DATA = REPO_ROOT / "data" / "evalten-a11oy-mini-20261129.json"
FLAGSHIP_JSONLD = REPO_ROOT / "data" / "croissant-11" / "evalten-a11oy-mini-20261129.jsonld"
FLAGSHIP_URL = "https://huggingface.co/datasets/SZLHOLDINGS/evalten-results-20261129"
FLAGSHIP_SOURCE = (
    "https://github.com/szl-holdings/estate-cards/blob/main/"
    "data/evalten-a11oy-mini-20261129.json"
)


def _write_fixture(tmpdir: Path, payload) -> Path:
    path = tmpdir / "fixture.json"
    path.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    return path


def _build_flagship():
    return croissant11.build_croissant11(
        FLAGSHIP_DATA,
        name="evalten-a11oy-mini-20261129",
        url=FLAGSHIP_URL,
        license_id="MIT",
        creator="SZL Holdings",
        source_url=FLAGSHIP_SOURCE,
        description_key="note",
    )


class Croissant11BuilderTest(unittest.TestCase):
    def test_measured_facts_match_file_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = {"rows": [{"a": 1, "b": "x"}, {"a": 2, "b": "y"}]}
            path = _write_fixture(root, payload)
            dataset, missing = croissant11.build_croissant11(
                path, name="fixture", url="https://example.invalid/d", license_id="MIT", description="fixture description (supplied by test)"
            )
            dist = dataset["distribution"]
            raw = path.read_bytes()
            self.assertEqual(dist["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(dist["contentSize"], str(len(raw)))
            self.assertEqual(dist["encodingFormat"], "application/json")
            record_set = next(r for r in dataset["recordSet"] if r["name"] == "rows")
            self.assertIn("2 records (measured)", record_set["description"])
            self.assertEqual(missing, croissant11.RAI_KEYS)

    def test_field_types_measured_from_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = {
                "rows": [
                    {"n": 1, "f": 1.5, "ok": True, "s": "a", "hole": None},
                    {"n": 2, "f": 2.5, "ok": False, "s": "b", "hole": "filled"},
                ]
            }
            path = _write_fixture(root, payload)
            dataset, _ = croissant11.build_croissant11(
                path, name="fixture", url="https://example.invalid/d", license_id="MIT", description="fixture description (supplied by test)"
            )
            record_set = next(r for r in dataset["recordSet"] if r["name"] == "rows")
            by_name = {f["name"]: f for f in record_set["field"]}
            self.assertEqual(by_name["n"]["dataType"], "sc:Integer")
            self.assertEqual(by_name["f"]["dataType"], "sc:Float")
            self.assertEqual(by_name["ok"]["dataType"], "sc:Boolean")
            self.assertEqual(by_name["s"]["dataType"], "sc:Text")
            self.assertEqual(by_name["hole"]["dataType"], "sc:Text")
            self.assertEqual(by_name["hole"]["description"], "nullable: yes (measured)")

    def test_mixed_types_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = _write_fixture(root, {"rows": [{"v": 1}, {"v": "two"}]})
            with self.assertRaises(ValueError):
                croissant11.build_croissant11(
                    path, name="fixture", url="https://example.invalid/d", license_id="MIT", description="fixture description (supplied by test)"
                )

    def test_unparseable_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "bad.json"
            path.write_text("{not json", encoding="utf-8")
            with self.assertRaises(ValueError):
                croissant11.build_croissant11(
                    path, name="fixture", url="https://example.invalid/d", license_id="MIT", description="fixture description (supplied by test)"
                )

    def test_deterministic_serialization(self):
        first, _ = _build_flagship()
        second, _ = _build_flagship()
        self.assertEqual(croissant11.serialize(first), croissant11.serialize(second))

    def test_conforms_to_croissant_11_and_records_version(self):
        dataset, _ = _build_flagship()
        self.assertEqual(dataset["conformsTo"], "http://mlcommons.org/croissant/1.1")
        self.assertEqual(dataset["@type"], "sc:Dataset")
        self.assertIn("cr", dataset["@context"])
        self.assertIn("dct", dataset["@context"])
        self.assertFalse(dataset["isLiveDataset"])

    def test_description_copied_from_file_key_not_invented(self):
        dataset, _ = _build_flagship()
        note = json.loads(FLAGSHIP_DATA.read_text(encoding="utf-8"))["note"]
        self.assertEqual(dataset["description"], note)

    def test_rai_never_invented_and_missing_listed(self):
        dataset, missing = _build_flagship()
        self.assertNotIn("rai", dataset)
        self.assertEqual(missing, croissant11.RAI_KEYS)
        supplied = {"dataBiases": "stated by the owner only"}
        dataset2, missing2 = croissant11.build_croissant11(
            FLAGSHIP_DATA,
            name="evalten-a11oy-mini-20261129",
            url=FLAGSHIP_URL,
            license_id="MIT",
            description_key="note",
            rai=supplied,
        )
        self.assertEqual(dataset2["rai"], supplied)
        self.assertEqual(missing2, [k for k in croissant11.RAI_KEYS if k != "dataBiases"])

    def test_flagship_drift_gate_committed_metadata_matches_rebuild(self):
        dataset, _ = _build_flagship()
        rebuilt = croissant11.serialize(dataset)
        committed = FLAGSHIP_JSONLD.read_bytes()
        self.assertEqual(rebuilt, committed)

    def test_no_certification_claim_in_committed_metadata(self):
        committed = FLAGSHIP_JSONLD.read_text(encoding="utf-8").lower()
        self.assertNotIn("certif", committed)
        rebuilt = croissant11.serialize(_build_flagship()[0]).decode("utf-8").lower()
        self.assertNotIn("certif", rebuilt)


if __name__ == "__main__":
    unittest.main()
