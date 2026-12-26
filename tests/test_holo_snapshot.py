"""Run the browser's actual snapshot contract in the repository's offline gate."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HoloSnapshotContract(unittest.TestCase):
    def test_browser_snapshot_contract(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js 20+ is required for the Holo frontend contract tests")
        result = subprocess.run(
            [node, "--test", "tests/holo_snapshot.test.mjs"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
