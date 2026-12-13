"""Fail-closed tests for the deterministic holo-layer compiler."""
import hashlib
import json
import math
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from weaver import holo


def sample_spec(**overrides):
    spec = {
        "title": "sample-card",
        "head": "a1b2c3d4e5f6",
        "generated_utc": "2026-12-12T00:00:00Z",
        "nodes": [
            {"name": f"artifact-{i:02d}.json", "receiptish": i % 2 == 0}
            for i in range(12)
        ],
    }
    spec.update(overrides)
    return spec


class ProjectionTest(unittest.TestCase):
    def test_origin_axes_projection_matches_lineage_formula(self):
        px, py, depth = holo.proj((1.0, 0.0, 0.0), 0.0, 0.0)
        self.assertAlmostEqual(px, 0.866)
        self.assertAlmostEqual(py, 0.5)
        self.assertAlmostEqual(depth, 0.15)

    def test_quarter_turn_y_rotates_x_into_z(self):
        px, py, depth = holo.proj((1.0, 0.0, 0.0), math.pi / 2, 0.0)
        self.assertAlmostEqual(px, -0.866, places=3)
        self.assertAlmostEqual(py, 0.5)
        self.assertAlmostEqual(depth, 0.05, places=3)

    def test_depth_axis_tilt_rotates_y(self):
        px, py, depth = holo.proj((0.0, 1.0, 0.0), 0.0, math.pi / 2)
        self.assertAlmostEqual(px, -0.866, places=3)
        self.assertAlmostEqual(py, 0.5)
        self.assertAlmostEqual(depth, 0.05, places=3)


class SpecValidationTest(unittest.TestCase):
    def assert_violation(self, spec, fragment):
        with self.assertRaises(holo.HoloSpecError) as ctx:
            holo.compile_holo_layer(spec)
        self.assertIn(fragment, str(ctx.exception))

    def test_non_object_spec_fails_closed(self):
        self.assert_violation(["not", "a", "dict"], "spec must be a JSON object")

    def test_missing_or_bad_title_fails_closed(self):
        self.assert_violation({"nodes": [{"name": "a"}]}, "title")
        self.assert_violation({"title": "   ", "nodes": [{"name": "a"}]}, "must not be empty")
        self.assert_violation(
            {"title": "t" * 49, "nodes": [{"name": "a"}]}, "exceeds 48 characters"
        )
        self.assert_violation(
            {"title": "bad\x1btitle", "nodes": [{"name": "a"}]}, "control characters"
        )

    def test_bad_head_fails_closed(self):
        self.assert_violation(sample_spec(head="XYZ123"), "lowercase hex")
        self.assert_violation(sample_spec(head="abc12"), "lowercase hex")
        self.assert_violation(sample_spec(head="a" * 41), "lowercase hex")

    def test_bad_seed_fails_closed(self):
        self.assert_violation(sample_spec(seed=-1), "seed must be an integer")
        self.assert_violation(sample_spec(seed=2 ** 64), "seed must be an integer")
        self.assert_violation(sample_spec(seed=1.5), "seed must be an integer")
        self.assert_violation(sample_spec(seed=True), "seed must be an integer")

    def test_missing_or_bad_nodes_fail_closed(self):
        self.assert_violation({"title": "t"}, "nodes is required")
        self.assert_violation(sample_spec(nodes=[]), "1..256")
        self.assert_violation(sample_spec(nodes={"name": "a"}), "nodes must be a list")
        self.assert_violation(
            sample_spec(nodes=[{"name": "a"}] * 257), "1..256"
        )

    def test_bad_node_entries_fail_closed(self):
        self.assert_violation(sample_spec(nodes=["bare"]), "nodes[0] must be an object")
        self.assert_violation(sample_spec(nodes=[{}]), "nodes[0].name")
        self.assert_violation(sample_spec(nodes=[{"name": 7}]), "must be a string")
        self.assert_violation(sample_spec(nodes=[{"name": ""}]), "must not be empty")
        self.assert_violation(
            sample_spec(nodes=[{"name": "n" * 61}]), "exceeds 60 characters"
        )
        self.assert_violation(
            sample_spec(nodes=[{"name": "a\nb"}]), "control characters"
        )
        self.assert_violation(
            sample_spec(nodes=[{"name": "a", "receiptish": "yes"}]),
            "receiptish must be a boolean",
        )

    def test_bad_palette_fails_closed(self):
        self.assert_violation(sample_spec(palette=5), "palette index")
        self.assert_violation(sample_spec(palette=-1), "palette index")
        self.assert_violation(sample_spec(palette=["#123456"]), "exactly 3 #rrggbb")
        self.assert_violation(sample_spec(palette=["#12345", "#123456", "#123456"]), "exactly 3 #rrggbb")
        self.assert_violation(sample_spec(palette=["#123456", "#12345G", "#123456"]), "exactly 3 #rrggbb")
        self.assert_violation(sample_spec(palette="warm"), "palette must be an index")

    def test_bad_stamp_fails_closed(self):
        self.assert_violation(sample_spec(generated_utc="2026-11-25"), "must look like")
        self.assert_violation(sample_spec(generated_utc=20261125), "must look like")

    def test_violations_raise_before_any_output(self):
        try:
            holo.compile_holo_layer(sample_spec(title=""))
        except holo.HoloSpecError:
            pass
        else:
            self.fail("expected fail-closed violation")


class DeterminismTest(unittest.TestCase):
    def test_same_spec_compiles_byte_identical_outputs(self):
        first = holo.compile_holo_layer(sample_spec())
        second = holo.compile_holo_layer(sample_spec())
        self.assertEqual(first["svg"], second["svg"])
        self.assertEqual(first["manifest_text"], second["manifest_text"])
        self.assertEqual(first["svg_sha256"], second["svg_sha256"])
        self.assertEqual(first["manifest_sha256"], second["manifest_sha256"])

    def test_different_seed_changes_the_render(self):
        base = holo.compile_holo_layer(sample_spec())
        other = holo.compile_holo_layer(sample_spec(seed=987654321))
        self.assertNotEqual(base["svg"], other["svg"])

    def test_explicit_palette_changes_the_render(self):
        base = holo.compile_holo_layer(sample_spec())
        other = holo.compile_holo_layer(sample_spec(palette=["#000000", "#111111", "#222222"]))
        self.assertNotEqual(base["svg"], other["svg"])

    def test_head_derives_the_lineage_seed(self):
        by_head = holo.compile_holo_layer(sample_spec(head="a1b2c3d4e5f6", seed=None))
        by_seed = holo.compile_holo_layer(
            sample_spec(head="a1b2c3d4e5f6", seed=int("a1b2c3d4", 16))
        )
        self.assertEqual(by_head["svg"], by_seed["svg"])
        self.assertEqual(by_head["manifest"]["seed"], int("a1b2c3d4", 16))

    def test_default_seed_matches_lineage_default(self):
        no_head = holo.compile_holo_layer(
            sample_spec(head=None, nodes=[{"name": "only-artifact.json", "receiptish": True}])
        )
        explicit = holo.compile_holo_layer(
            sample_spec(head=None, seed=20261125, nodes=[{"name": "only-artifact.json", "receiptish": True}])
        )
        self.assertEqual(no_head["svg"], explicit["svg"])


class ManifestTest(unittest.TestCase):
    def setUp(self):
        self.result = holo.compile_holo_layer(sample_spec())

    def test_manifest_is_sorted_json_with_schema(self):
        manifest = json.loads(self.result["manifest_text"])
        self.assertEqual(manifest["schema"], holo.SCHEMA)
        self.assertEqual(
            self.result["manifest_text"], json.dumps(manifest, indent=1, sort_keys=True)
        )

    def test_manifest_records_nodes_seed_and_honesty(self):
        manifest = self.result["manifest"]
        self.assertEqual(manifest["node_count"], 12)
        self.assertEqual(len(manifest["nodes"]), 12)
        self.assertEqual(manifest["nodes"][0]["name"], "artifact-00.json")
        self.assertTrue(manifest["nodes"][0]["receiptish"])
        self.assertEqual(manifest["head"], "a1b2c3d4e5f6")
        self.assertEqual(manifest["seed"], int("a1b2c3d4", 16))
        self.assertIn("no capability claims", manifest["honesty"])

    def test_manifest_sha256_is_verified_and_printed_in_footer(self):
        digest = hashlib.sha256(self.result["manifest_text"].encode("utf-8")).hexdigest()
        self.assertEqual(digest, self.result["manifest_sha256"])
        self.assertIn(f"manifest256 {digest[:16]}", self.result["svg"])
        svg_digest = hashlib.sha256(self.result["svg"].encode("utf-8")).hexdigest()
        self.assertEqual(svg_digest, self.result["svg_sha256"])

    def test_digest_graph_is_acyclic(self):
        manifest_text = self.result["manifest_text"]
        svg = self.result["svg"]
        svg_sha = self.result["svg_sha256"]
        self.assertNotIn(svg_sha, svg)
        self.assertNotIn(svg_sha, manifest_text)
        self.assertNotIn("svg_sha256", manifest_text)
        self.assertIn(f"manifest256 {self.result['manifest_sha256'][:16]}", svg)

    def test_omitted_stamp_stays_omitted(self):
        result = holo.compile_holo_layer(sample_spec(generated_utc=None))
        self.assertNotIn("generated_utc", json.loads(result["manifest_text"]))
        self.assertIn("NOT-STAMPED", result["svg"])


class SvgStructureTest(unittest.TestCase):
    def setUp(self):
        self.result = holo.compile_holo_layer(sample_spec())
        self.svg = ET.fromstring(self.result["svg"])

    def test_svg_parses_with_lineage_canvas(self):
        self.assertEqual(self.svg.get("width"), "960")
        self.assertEqual(self.svg.get("height"), "540")
        self.assertEqual(self.svg.get("viewBox"), "0 0 960 540")
        self.assertTrue(self.svg.findall("{*}defs"))

    def test_node_count_matches_spec(self):
        glow = [
            circle
            for circle in self.svg.findall("{*}circle")
            if circle.get("filter") == "url(#glow)" and circle.get("r") != "18"
        ]
        self.assertEqual(len(glow), 12)

    def test_receiptish_nodes_use_the_first_palette_color(self):
        manifest = self.result["manifest"]
        palette = manifest["palette"]
        cores = [
            circle
            for circle in self.svg.findall("{*}circle")
            if circle.get("fill-opacity") == "0.85"
        ]
        self.assertEqual(len(cores), 12)
        colors = {circle.get("fill") for circle in cores}
        self.assertEqual(colors, {palette[0], palette[1]})

    def test_labels_are_depth_limited_and_truncated(self):
        spec = sample_spec(
            nodes=[{"name": f"a-really-long-artifact-name-{i:02d}-suffix.json"} for i in range(20)]
        )
        svg = ET.fromstring(holo.compile_holo_layer(spec)["svg"])
        labels = [node.text for node in svg.findall("{*}text")]
        rendered = [text for text in labels if text and text.startswith("a-really-long")]
        self.assertEqual(len(rendered), 14)
        for text in rendered:
            self.assertTrue(text.endswith("..."))
            self.assertLessEqual(len(text), 26)

    def test_badge_and_title_are_present(self):
        texts = [node.text for node in self.svg.findall("{*}text")]
        self.assertIn("HOLO LAYER v2", texts)
        self.assertIn("sample-card", texts)
        self.assertIn("RECEIPTS CHAIN 3D HOLO v2 - 12 measured artifacts - HEAD a1b2c3d4e5f6", texts)

    def test_names_and_title_are_xml_escaped(self):
        spec = sample_spec(
            title="card<1>",
            generated_utc=None,
            nodes=[{"name": "a<b>&.json"}, {"name": "c.json"}],
        )
        svg_text = holo.compile_holo_layer(spec)["svg"]
        svg = ET.fromstring(svg_text)
        texts = [node.text for node in svg.findall("{*}text")]
        self.assertIn("a<b>&.json", texts)
        self.assertIn("card<1>", texts)
        self.assertTrue(
            any(t.startswith("generated NOT-STAMPED (deterministic compile)") for t in texts)
        )

    def test_no_active_or_external_svg_content(self):
        svg = self.result["svg"].lower()
        for banned in ("<script", "onload", "onerror", "foreignobject", "xlink", "data:", "<image", "href=\"http"):
            self.assertNotIn(banned, svg)

    def test_depth_order_ties_break_by_original_index(self):
        pts = [(0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 0.0, 0.0)]
        order = holo.depth_order(pts, 0.0, 0.0)
        self.assertEqual([entry[1] for entry in order][:2], [0, 1])

    def test_stamp_appears_in_footer_when_supplied(self):
        svg = self.result["svg"]
        self.assertIn("generated 2026-12-12T00:00:00Z", svg)


class CliTest(unittest.TestCase):
    def _spec_file(self, tmp, payload):
        path = Path(tmp) / "spec.json"
        if isinstance(payload, str):
            path.write_text(payload, encoding="utf-8")
        else:
            path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_self_test_passes_without_touching_the_source_tree(self):
        before = set(os.listdir("."))
        self.assertEqual(holo.main(["--self-test"]), 0)
        self.assertEqual(set(os.listdir(".")), before)

    def test_compile_writes_deterministic_outputs(self):
        with TemporaryDirectory() as tmp, TemporaryDirectory() as out1, TemporaryDirectory() as out2:
            spec_path = self._spec_file(tmp, sample_spec())
            self.assertEqual(holo.main([str(spec_path), "--out-dir", out1]), 0)
            o1 = Path(out1)
            svg1 = (o1 / "receipt-chain-3d-v2.svg").read_text(encoding="utf-8")
            man1 = (o1 / "holo-manifest-v2.json").read_text(encoding="utf-8")
            self.assertTrue(svg1.startswith("<svg"))
            self.assertEqual(json.loads(man1)["schema"], holo.SCHEMA)
            self.assertEqual(holo.main([str(spec_path), "--out-dir", out2]), 0)
            o2 = Path(out2)
            svg2 = (o2 / "receipt-chain-3d-v2.svg").read_text(encoding="utf-8")
            man2 = (o2 / "holo-manifest-v2.json").read_text(encoding="utf-8")
            self.assertEqual(svg1, svg2)
            self.assertEqual(man1, man2)

    def test_overwrite_of_existing_outputs_is_explicit_and_atomic(self):
        with TemporaryDirectory() as tmp, TemporaryDirectory() as out:
            spec_path = self._spec_file(tmp, sample_spec())
            o = Path(out)
            (o / "receipt-chain-3d-v2.svg").write_text("stale", encoding="utf-8")
            (o / "holo-manifest-v2.json").write_text("stale", encoding="utf-8")
            self.assertEqual(holo.main([str(spec_path), "--out-dir", out]), 0)
            self.assertNotEqual((o / "receipt-chain-3d-v2.svg").read_text(encoding="utf-8"), "stale")
            self.assertEqual(list(p.name for p in o.iterdir()).count("receipt-chain-3d-v2.svg.tmp"), 0)

    def test_no_partial_artifacts_when_output_directory_fails(self):
        with TemporaryDirectory() as tmp:
            spec_path = self._spec_file(tmp, sample_spec())
            blocker = Path(tmp) / "blocker"
            blocker.write_text("not a directory", encoding="utf-8")
            self.assertEqual(holo.main([str(spec_path), "--out-dir", str(blocker)]), 2)
            self.assertTrue(blocker.is_file())
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["blocker", "spec.json"])

    def test_violating_spec_exits_one(self):
        with TemporaryDirectory() as tmp:
            spec_path = self._spec_file(tmp, {"title": "x", "nodes": []})
            self.assertEqual(holo.main([str(spec_path), "--out-dir", tmp]), 1)

    def test_malformed_json_exits_one(self):
        with TemporaryDirectory() as tmp:
            spec_path = self._spec_file(tmp, "{not json at all")
            self.assertEqual(holo.main([str(spec_path), "--out-dir", tmp]), 1)

    def test_non_finite_json_tokens_exit_one(self):
        with TemporaryDirectory() as tmp:
            spec_path = self._spec_file(tmp, '{"title": "x", "seed": NaN, "nodes": [{"name": "a"}]}')
            self.assertEqual(holo.main([str(spec_path), "--out-dir", tmp]), 1)
            spec_path = self._spec_file(tmp, '{"title": "x", "seed": Infinity, "nodes": [{"name": "a"}]}')
            self.assertEqual(holo.main([str(spec_path), "--out-dir", tmp]), 1)

    def test_missing_spec_or_arguments_exit_two(self):
        self.assertEqual(holo.main([]), 2)
        self.assertEqual(holo.main(["spec.json"]), 2)
        self.assertEqual(holo.main(["no-such-spec.json", "--out-dir", "."]), 2)

    def test_fresh_processes_with_different_hash_seeds_and_locale_agree(self):
        code = (
            "import json, sys; "
            "from weaver import holo; "
            "spec = json.load(open(sys.argv[1], encoding='utf-8')); "
            "print(holo.compile_holo_layer(spec)['svg_sha256'])"
        )
        digests = []
        with TemporaryDirectory() as tmp:
            spec_path = self._spec_file(tmp, sample_spec())
            for env_overrides in (
                {"PYTHONHASHSEED": "1", "TZ": "Asia/Tokyo", "LANG": "C.UTF-8", "LC_ALL": "C"},
                {"PYTHONHASHSEED": "2", "TZ": "America/New_York", "LANG": "en_US.UTF-8"},
            ):
                env = dict(os.environ)
                env.update(env_overrides)
                completed = subprocess.run(
                    [sys.executable, "-B", "-c", code, str(spec_path)],
                    capture_output=True,
                    text=True,
                    env=env,
                    check=True,
                )
                digests.append(completed.stdout.strip())
        self.assertEqual(digests[0], digests[1])
        self.assertEqual(digests[0], holo.compile_holo_layer(sample_spec())["svg_sha256"])


if __name__ == "__main__":
    unittest.main()
