# SPDX-License-Identifier: Apache-2.0
"""Run the dataset evidence page contract, and check the page accepts the Python graph."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_dataset_factory import NO_RIGHTS, T1, Fixture
from weaver import dataset_evidence_graph as graph
from weaver import dataset_manifest as dm

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "hf" / "README-space" / "dataset-evidence" / "evidence-graph.mjs"


class DatasetEvidencePageContract(unittest.TestCase):
    def setUp(self):
        self.node = shutil.which("node")
        self.assertIsNotNone(self.node, "Node.js 20+ is required for the frontend contract tests")

    def test_browser_graph_contract(self):
        result = subprocess.run([self.node, "--test", "tests/dataset_evidence.test.mjs"], cwd=ROOT,
                                text=True, capture_output=True, timeout=60, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_page_accepts_the_graph_the_python_builder_emits(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = Fixture(tmp, rights=NO_RIGHTS)
            built = graph.build(fx.manifest(), observed_at=T1,
                                profiles={dm.revision_id(fx.entry): fx.report},
                                assessments=[fx.assess()])
            path = Path(tmp) / "graph.json"
            path.write_bytes(graph.canonical_bytes(built))
            script = (
                "import { readFileSync } from 'node:fs';"
                f"import {{ validateGraph, tableRows }} from {json.dumps(MODULE.as_uri())};"
                "const g = validateGraph(JSON.parse(readFileSync(process.argv[1], 'utf8')));"
                "console.log(JSON.stringify([g.nodes.length, tableRows(g).length]));")
            result = subprocess.run([self.node, "--input-type=module", "-e", script, str(path)],
                                    text=True, capture_output=True, timeout=60, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), [len(built["nodes"])] * 2)

    def test_command_builds_the_page_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = Fixture(tmp)
            files = {"manifest": fx.manifest(), "profile": fx.report, "assessment": fx.assess()}
            args = []
            for name, value in files.items():
                path = Path(tmp) / (name + ".json")
                path.write_text(json.dumps(value), encoding="utf-8")
                args += ["--" + name, str(path)]
            out = Path(tmp) / "out"
            command = [sys.executable, "tools/dataset_evidence.py", *args, "--observed-at", T1,
                       "--out", str(out)]
            result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=60,
                                    check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(sorted(p.name for p in out.iterdir()),
                             ["app.mjs", "evidence-graph.mjs", "graph.json", "index.html", "style.css"])
            built = json.loads((out / "graph.json").read_text(encoding="utf-8"))
            self.assertEqual(built["withheld"]["unmatched_profiles"], 0)
            again = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=60,
                                   check=False)
            self.assertNotEqual(again.returncode, 0)


if __name__ == "__main__":
    unittest.main()
