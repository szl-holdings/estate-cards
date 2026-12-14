"""Public-only showcase contract. Synthetic data, no credentials or network."""
import copy
import json
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from weaver import public_showcase as s


def fixture():
    return {
        "schema": s.SCHEMA, "scope": "public-only", "observed_at": "2026-12-14T12:00:00Z",
        "github": [{"name": "example", "private": False, "language": "Python", "stars": 0,
                    "forks": None, "archived": False, "pushed_at": None, "license": "MIT"}],
        "hf": {"models": [], "datasets": [], "spaces": [
            {"id": "SZLHOLDINGS/example", "private": False, "downloads": None, "likes": 0,
             "sdk": "docker", "last_modified": None}]},
        "kernels": s.KERNEL.copy(),
    }


class PublicShowcaseTest(unittest.TestCase):
    def test_zero_unknown_and_real_zero_metrics(self):
        result = s.render(fixture())
        page = result["docs/PUBLIC_SHOWCASE.md"]
        self.assertIn("| Hugging Face models | 0 |", page)
        self.assertIn("| Hugging Face kernels | UNKNOWN |", page)
        self.assertIn("No download leaderboard is claimed", page)
        self.assertIn("| Python | 0 | Unknown |", page)
        self.assertIn("| Unknown | 0 | docker |", page)
        self.assertIn("not a signed execution receipt", page)
        self.assertEqual(page.count(chr(96)*3), 6)
        self.assertNotIn(chr(92)+chr(96), page)
        root = ET.fromstring(result["assets/public-showcase-holo.svg"])
        self.assertEqual(root.attrib["role"], "img")
        self.assertIn("HF models: 0", root.find("{http://www.w3.org/2000/svg}desc").text)

    def test_reject_private_ambiguous_or_malformed_rows(self):
        for value in (True, None, 0, "false"):
            for kind in ("github", "spaces"):
                data = fixture()
                rows = data["github"] if kind == "github" else data["hf"][kind]
                rows[0]["private"] = value
                with self.subTest(value=value, kind=kind), self.assertRaises(ValueError):
                    s.render(data)
        data = fixture()
        data["hf"]["spaces"][0]["id"] = "SZLHOLDINGS/../private"
        with self.assertRaises(ValueError):
            s.render(data)

    def test_reject_owner_scope_and_duplicate_identity(self):
        data = fixture()
        data["scope"] = "owner-visible"
        with self.assertRaises(ValueError):
            s.render(data)
        data = fixture()
        other = copy.deepcopy(data["github"][0])
        other["name"] = "EXAMPLE"
        data["github"].append(other)
        with self.assertRaises(ValueError):
            s.render(data)

    def test_reject_unmeasured_counts_and_unverified_kernel_claim(self):
        for value in (True, -1, "0", 1.5):
            data = fixture()
            data["github"][0]["stars"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                s.render(data)
        data = fixture()
        data["kernels"]["status"] = "MEASURED"
        with self.assertRaises(ValueError):
            s.render(data)
        data = fixture()
        data["observed_at"] = "2026-02-31T12:00:00Z"
        with self.assertRaises(ValueError):
            s.render(data)

    def test_output_deterministic_and_does_not_render_metadata_markup(self):
        data = fixture()
        data["github"][0]["language"] = "<script>bad</script>"
        self.assertEqual(s.render(data), s.render(data))
        self.assertNotIn("<script>", s.render(data)["docs/PUBLIC_SHOWCASE.md"])
        self.assertEqual(s.canonical_bytes(data), s.canonical_bytes(json.loads(s.canonical_bytes(data))))

    def test_checked_in_outputs_reproduce(self):
        root = Path(__file__).resolve().parents[1]
        source = root / "data/public-showcase.json"
        data = json.loads(source.read_bytes())
        self.assertEqual(source.read_bytes(), s.canonical_bytes(data))
        for name, content in s.render(data).items():
            self.assertEqual((root / name).read_bytes(), content.encode("utf-8"), name)


if __name__ == "__main__":
    unittest.main()
