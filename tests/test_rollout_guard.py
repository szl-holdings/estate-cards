# SPDX-License-Identifier: MIT
"""Fail-closed source-only tests. No real Hub calls, secrets or deployments."""
import contextlib
import io
import json
import os
import pathlib
import tempfile
import unittest
from unittest.mock import patch

from weaver import cards, rollout_hf

class RolloutGuardTests(unittest.TestCase):
    def fake_queue(self, items):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        root = pathlib.Path(td.name)
        (root / "data").mkdir()
        (root / "data" / "audit-latest.json").write_text("{}", encoding="utf-8")
        queue = root / "queue.jsonl"
        queue.write_text("".join(json.dumps(item)+"\n" for item in items), encoding="utf-8")
        for name, value in {
            "ROOT": str(root), "Q": str(queue),
            "RCPT": str(root / "rollout_receipts.jsonl"),
            "STATE": str(root / "rollout_state.json"),
            "STOP": str(root / "STOP"),
        }.items():
            p=patch.object(rollout_hf, name, value)
            p.start()
            self.addCleanup(p.stop)
        return root

    def test_import_only_uses_explicit_environment(self):
        with patch.dict(os.environ, {}, clear=True), \
             patch("builtins.open", side_effect=AssertionError("token file access")):
            with self.assertRaisesRegex(cards.CardReadHold, "CARD_AUTH_UNAVAILABLE"):
                cards._auth_headers()
            with self.assertRaisesRegex(RuntimeError, "EXPLICIT_CARD_PUBLISH_TOKEN_REQUIRED"):
                rollout_hf._publisher_token()

    def test_space_commit_denied_before_network(self):
        # All source-owned Space READMEs require their canonical GitHub publisher.
        # The known 2026-11-22 failures must remain denied even with a forged
        # per-target card admission and a test-only publishing token.
        for space in (
            "SZLHOLDINGS/khipu-proof-loom",
            "SZLHOLDINGS/szl-model-inference-lab",
            "SZLHOLDINGS/szl-constellation",
            "SZLHOLDINGS/szl-constellation-staging",
        ):
            with self.subTest(space=space):
                with patch.dict(os.environ, {
                    "SZL_HF_CARD_PUBLISH_TOKEN": "synthetic-test-only",
                    "SZL_HF_CARD_APPROVED_TARGET": "space:" + space,
                }, clear=True), \
                     patch.object(rollout_hf, "_publisher_token",
                                  side_effect=AssertionError("credential requested")), \
                     patch.object(rollout_hf._COMMIT_OPENER, "open",
                                  side_effect=AssertionError("network")):
                    status, reason = rollout_hf.ndjson_commit(
                        space, "space", [("README.md", "changed")], approved=True)
                    self.assertEqual(
                        (status, reason),
                        (403, "SOURCE_OWNED_SPACE_PUBLISHER_REQUIRED"),
                    )

    def test_source_managed_model_denied_before_credentials(self):
        with patch.dict(os.environ, {
            "SZL_HF_CARD_PUBLISH_TOKEN": "synthetic-test-only",
            "SZL_HF_CARD_APPROVED_TARGET": "model:SZLHOLDINGS/SZL-Khipu-1.5B-GGUF",
        }, clear=True), \
             patch.object(rollout_hf.policy, "source_managed", return_value=True), \
             patch.object(rollout_hf, "_publisher_token", side_effect=AssertionError("credential")), \
             patch.object(rollout_hf._COMMIT_OPENER, "open", side_effect=AssertionError("network")):
            status, reason = rollout_hf.ndjson_commit(
                "SZLHOLDINGS/SZL-Khipu-1.5B-GGUF",
                "model", [("README.md", "changed")], approved=True)
            self.assertEqual(
                (status, reason),
                (403, "SOURCE_OWNED_REPOSITORY_PUBLISHER_REQUIRED"),
            )

    def test_model_direct_commit_without_admission_denied(self):
        with patch.object(rollout_hf.urllib.request, "urlopen", side_effect=AssertionError("network")):
            code, reason=rollout_hf.ndjson_commit("SZLHOLDINGS/m","model",[],approved=False)
        self.assertEqual((code,reason),(403,"EXPLICIT_OWNER_CARD_ADMISSION_REQUIRED"))
        # A caller cannot impersonate operator approval with approved=True.
        with patch.dict(os.environ, {}, clear=True):
            code, reason = rollout_hf.ndjson_commit("SZLHOLDINGS/m", "model", [], approved=True)
        self.assertEqual((code,reason),(403,"EXPLICIT_OWNER_CARD_ADMISSION_REQUIRED"))

    def test_publisher_dry_run_reads_the_checked_in_data_queue(self):
        # The checked-in queue lives at data/queue.jsonl. A root queue.jsonl
        # does not exist, and a publisher that still looks there prints NO_QUEUE.
        root = pathlib.Path(rollout_hf.ROOT)
        queue = root / "data" / "queue.jsonl"
        self.assertEqual(pathlib.Path(rollout_hf.Q), queue)
        self.assertTrue(queue.is_file())
        self.assertFalse((root / "queue.jsonl").exists())
        builder = (root / "weaver" / "build_queue.py").read_text(encoding="utf-8")
        self.assertIn("os.path.join(ROOT, 'data', 'queue.jsonl')", builder)
        self.assertNotIn("os.path.join(ROOT, 'queue.jsonl')", builder)
        items = [json.loads(line) for line in queue.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertGreater(len(items), 0)
        scratch_dir = tempfile.TemporaryDirectory()
        self.addCleanup(scratch_dir.cleanup)
        scratch = pathlib.Path(scratch_dir.name)
        stdout = io.StringIO()
        with patch.dict(os.environ, {}, clear=True), \
             patch.object(rollout_hf, "RCPT", str(scratch / "rollout_receipts.jsonl")), \
             patch.object(rollout_hf, "STATE", str(scratch / "rollout_state.json")), \
             patch.object(rollout_hf, "STOP", str(scratch / "STOP")), \
             patch.object(rollout_hf.cardbox, "fetch_readme", side_effect=AssertionError("fetch")), \
             patch.object(rollout_hf, "ndjson_commit", side_effect=AssertionError("commit")), \
             patch.object(rollout_hf, "_publisher_token", side_effect=AssertionError("credential")), \
             contextlib.redirect_stdout(stdout):
            self.assertFalse(rollout_hf._target_admitted("SZLHOLDINGS/test-model", "model"))
            rollout_hf.main([])
        text = stdout.getvalue()
        self.assertNotIn("NO_QUEUE", text)
        self.assertIn("QUEUE %d " % len(items), text)
        self.assertIn("ROLLOUT_PASS_DONE", text)
        self.assertFalse((scratch / "rollout_state.json").exists())
        receipts = [
            json.loads(line)
            for line in (scratch / "rollout_receipts.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(len(receipts), len(items))
        saw_space = False
        for row in receipts:
            if row.get("status") == "skipped_source_managed":
                self.assertNotIn("ok", row)
                self.assertNotIn("decision", row)
                continue
            self.assertIs(row.get("ok"), False)
            if row.get("kind") == "space":
                saw_space = True
                self.assertEqual(row.get("decision"), "SOURCE_OWNED_SPACE_PUBLISHER_REQUIRED")
            else:
                self.assertEqual(row.get("decision"), "DRY_RUN_REVIEW_REQUIRED")
        self.assertTrue(saw_space)

    def test_publisher_receipts_use_the_checked_in_data_ledger(self):
        root = pathlib.Path(rollout_hf.ROOT)
        ledger = root / "data" / "rollout_receipts.jsonl"
        self.assertEqual(pathlib.Path(rollout_hf.RCPT), ledger)
        self.assertTrue(ledger.is_file())
        self.assertFalse((root / "rollout_receipts.jsonl").exists())

    def test_default_dry_run_no_fetch_or_commit(self):
        root=self.fake_queue([
            {"kind":"space","repo":"SZLHOLDINGS/khipu-proof-loom"},
            {"kind":"model","repo":"SZLHOLDINGS/test-model"},
            {"kind":"dataset","repo":"SZLHOLDINGS/test-data"},
        ])
        with patch.dict(os.environ, {}, clear=True), \
             patch.object(rollout_hf.cardbox,"fetch_readme",side_effect=AssertionError("fetch")), \
             patch.object(rollout_hf,"ndjson_commit",side_effect=AssertionError("commit")):
            rollout_hf.main([])
        decisions=[json.loads(l)["decision"] for l in (root/"rollout_receipts.jsonl").read_text().splitlines()]
        self.assertEqual(decisions,[
            "SOURCE_OWNED_SPACE_PUBLISHER_REQUIRED",
            "DRY_RUN_REVIEW_REQUIRED", "DRY_RUN_REVIEW_REQUIRED"])
        self.assertFalse((root/"rollout_state.json").exists())

    def test_apply_without_token_does_not_touch_space_or_network(self):
        root=self.fake_queue([
            {"kind":"space","repo":"SZLHOLDINGS/khipu-proof-loom"},
            {"kind":"model","repo":"SZLHOLDINGS/test-model"},
        ])
        with patch.dict(os.environ, {"SZL_HF_CARD_APPROVED_TARGET":"model:SZLHOLDINGS/test-model"}, clear=True), \
             patch.object(rollout_hf.cardbox,"fetch_readme",side_effect=AssertionError("fetch")), \
             patch.object(rollout_hf,"ndjson_commit",side_effect=AssertionError("commit")):
            rollout_hf.main(["--apply", "--repo", "SZLHOLDINGS/test-model"])
        decisions=[json.loads(l)["decision"] for l in (root/"rollout_receipts.jsonl").read_text().splitlines()]
        self.assertEqual(decisions,["EXPLICIT_CARD_PUBLISH_TOKEN_REQUIRED"])

    def test_invalid_repo_and_kind(self):
        root=self.fake_queue([
            {"kind":"model","repo":"SZLHOLDINGS/../escape"},
            {"kind":"other","repo":"SZLHOLDINGS/test"},
        ])
        with patch.object(rollout_hf,"ndjson_commit",side_effect=AssertionError("commit")):
            rollout_hf.main([])
        decisions=[json.loads(l)["decision"] for l in (root/"rollout_receipts.jsonl").read_text().splitlines()]
        self.assertEqual(decisions,["INVALID_REPOSITORY","INVALID_REPOSITORY_KIND"])

    def test_unrecognized_override_rejected(self):
        with self.assertRaisesRegex(ValueError,"USAGE"):
            rollout_hf.main(["--override-space"])

    def test_private_model_read_reuses_explicit_publish_token_without_redirect(self):
        from unittest.mock import MagicMock
        response = MagicMock()
        response.status = 200
        response.headers.get.return_value = "text/plain"
        response.read.return_value = b"# Existing curated metadata"
        response.__enter__.return_value = response
        with patch.dict(os.environ, {"SZL_HF_CARD_PUBLISH_TOKEN":"synthetic-test-only"}, clear=True):
            with patch.object(cards._READ_OPENER, "open", return_value=response) as opener:
                actual = cards.fetch_readme("SZLHOLDINGS/test-model", "model")
        self.assertEqual(actual, "# Existing curated metadata")
        request = opener.call_args.args[0]
        self.assertEqual(request.full_url,
                         "https://huggingface.co/SZLHOLDINGS/test-model/raw/main/README.md")
        self.assertEqual(request.get_header("Authorization"), "Bearer synthetic-test-only")
        self.assertEqual(opener.call_count, 1)

    def test_verified_missing_readme_requires_metadata_identity(self):
        from unittest.mock import MagicMock
        from urllib.error import HTTPError
        missing = HTTPError("https://huggingface.co/", 404, "not found", {}, None)
        metadata = MagicMock()
        metadata.status = 200
        metadata.headers.get.return_value = "application/json"
        metadata.read.return_value = b'{"id":"SZLHOLDINGS/test-model"}'
        metadata.__enter__.return_value = metadata
        with patch.dict(os.environ, {"SZL_HF_CARD_PUBLISH_TOKEN":"synthetic-test-only"}, clear=True):
            with patch.object(cards._READ_OPENER, "open", side_effect=[missing, metadata]) as opener:
                self.assertEqual(cards.fetch_readme("SZLHOLDINGS/test-model", "model"), "")
        self.assertEqual(opener.call_count, 2)
        self.assertEqual(opener.call_args.args[0].full_url,
                         "https://huggingface.co/api/models/SZLHOLDINGS/test-model")

    def test_missing_repo_or_unavailable_readme_never_composes(self):
        from urllib.error import HTTPError
        for status, expected_calls, reason in (
            (404, 2, "CARD_SOURCE_UNVERIFIED"),
            (429, 1, "CARD_READ_UNAVAILABLE"),
        ):
            errors = [HTTPError("https://huggingface.co/", status, "unavailable", {}, None)
                      for _ in range(expected_calls)]
            with self.subTest(status=status):
                with patch.dict(os.environ, {"SZL_HF_CARD_PUBLISH_TOKEN":"synthetic-test-only"}, clear=True):
                    with patch.object(cards._READ_OPENER, "open", side_effect=errors) as opener:
                        with self.assertRaisesRegex(cards.CardReadHold, reason):
                            cards.fetch_readme("SZLHOLDINGS/test-model", "model")
                self.assertEqual(opener.call_count, expected_calls)

    def test_readme_reader_rejects_redirect_and_space_namespace(self):
        with patch.object(cards._READ_OPENER, "open", side_effect=AssertionError("network")) as opener:
            for repo, kind in (("SZLHOLDINGS/anatomy", "space"), ("SZLHOLDINGS/../escape", "model")):
                with self.subTest(repo=repo):
                    with self.assertRaisesRegex(cards.CardReadHold, "CARD_SOURCE_ID_INVALID"):
                        cards.fetch_readme(repo, kind)
            opener.assert_not_called()
        with self.assertRaisesRegex(cards.CardReadHold, "CARD_READ_REDIRECT_REFUSED"):
            cards._NoRedirect().redirect_request(None, None, 302, "Found", {},
                                                  "https://example.invalid")

    def test_model_apply_synthetic_writer_only(self):
        root=self.fake_queue([{"kind":"model","repo":"SZLHOLDINGS/test-model"}])
        with patch.dict(os.environ, {"SZL_HF_CARD_PUBLISH_TOKEN":"test-only",
                                     "SZL_HF_CARD_APPROVED_TARGET":"model:SZLHOLDINGS/test-model"}, clear=True), \
             patch.object(rollout_hf.cardbox,"fetch_readme",return_value="# curated"), \
             patch.object(rollout_hf.cardbox,"build_card",return_value=("card",{},"append")), \
             patch.object(rollout_hf,"ndjson_commit",return_value=(200,"")) as writer, \
             patch.object(rollout_hf.time,"sleep",return_value=None):
            rollout_hf.main(["--apply", "--repo", "SZLHOLDINGS/test-model"])
        writer.assert_called_once_with("SZLHOLDINGS/test-model","model",
            [("README.md","card")],approved=True)
        self.assertEqual(json.loads((root/"rollout_state.json").read_text())["done"],["SZLHOLDINGS/test-model"])

    def test_apply_requires_one_exact_repo_selector(self):
        for args in (["--apply"], ["--apply", "--repo", "SZLHOLDINGS/../escape"],
                     ["--apply", "--repo", "SZLHOLDINGS/m", "--all"]):
            with self.subTest(args=args), self.assertRaisesRegex(ValueError, "USAGE"):
                rollout_hf.main(args)

    def test_apply_requires_exact_operator_target_even_with_token(self):
        root = self.fake_queue([{"kind":"model","repo":"SZLHOLDINGS/test-model"}])
        with patch.dict(os.environ, {"SZL_HF_CARD_PUBLISH_TOKEN":"test-only"}, clear=True), \
             patch.object(rollout_hf.cardbox,"fetch_readme",side_effect=AssertionError("fetch")), \
             patch.object(rollout_hf,"ndjson_commit",side_effect=AssertionError("write")):
            rollout_hf.main(["--apply","--repo","SZLHOLDINGS/test-model"])
        decisions=[json.loads(line)["decision"] for line in
                   (root/"rollout_receipts.jsonl").read_text().splitlines()]
        self.assertEqual(decisions, ["EXPLICIT_OWNER_CARD_ADMISSION_REQUIRED"])
        self.assertFalse((root/"rollout_state.json").exists())

    def test_apply_touches_only_exact_approved_queue_row(self):
        root=self.fake_queue([
            {"kind":"dataset","repo":"SZLHOLDINGS/other-data"},
            {"kind":"model","repo":"SZLHOLDINGS/test-model"},
            {"kind":"model","repo":"SZLHOLDINGS/other-model"},
        ])
        env={"SZL_HF_CARD_PUBLISH_TOKEN":"test-only",
             "SZL_HF_CARD_APPROVED_TARGET":"model:SZLHOLDINGS/test-model"}
        with patch.dict(os.environ,env,clear=True), \
             patch.object(rollout_hf.cardbox,"fetch_readme",return_value="# curated") as fetch, \
             patch.object(rollout_hf.cardbox,"build_card",return_value=("card",{},"append")), \
             patch.object(rollout_hf,"ndjson_commit",return_value=(200,"")) as writer, \
             patch.object(rollout_hf.time,"sleep",return_value=None):
            rollout_hf.main(["--apply","--repo","SZLHOLDINGS/test-model"])
        fetch.assert_called_once_with("SZLHOLDINGS/test-model","model")
        writer.assert_called_once_with("SZLHOLDINGS/test-model","model",
                                       [("README.md","card")],approved=True)
        self.assertEqual(json.loads((root/"rollout_state.json").read_text())["done"],
                         ["SZLHOLDINGS/test-model"])

    def test_duplicate_approval_target_refuses_all_network(self):
        self.fake_queue([
            {"kind":"model","repo":"SZLHOLDINGS/test-model"},
            {"kind":"model","repo":"SZLHOLDINGS/test-model"},
        ])
        env={"SZL_HF_CARD_PUBLISH_TOKEN":"test-only",
             "SZL_HF_CARD_APPROVED_TARGET":"model:SZLHOLDINGS/test-model"}
        with patch.dict(os.environ,env,clear=True), \
             patch.object(rollout_hf.cardbox,"fetch_readme",side_effect=AssertionError("fetch")):
            with self.assertRaisesRegex(ValueError, "EXPLICIT_APPROVED_REPOSITORY"):
                rollout_hf.main(["--apply","--repo","SZLHOLDINGS/test-model"])

    def test_curated_card_refresh_is_idempotent_and_preserves_license(self):
        audit = {
            "hf_models": {"total": 401}, "hf_datasets": {"total": 172},
            "hf_spaces": {"total": 78}, "generated_at": "2026-11-20T08:00:00Z",
            "mesh": {"files": []},
        }
        curated = "---\nlicense: apache-2.0\n---\n\n# Model\n" + ("Public research.\n" * 60)
        first, _assets, mode = cards.build_card(
            "model", "SZLHOLDINGS/test-model", audit, curated)
        self.assertEqual(mode, "append")
        second, _assets, mode = cards.build_card(
            "model", "SZLHOLDINGS/test-model", audit, first)
        self.assertEqual(mode, "replace-marked")
        self.assertTrue(second.startswith(curated.rstrip()))
        self.assertEqual(second.count("## SZL estate showcase card"), 1)
        self.assertEqual(second.count(cards.CARD_MARK), 1)
        self.assertIn("license: apache-2.0", second)
        self.assertIn("weight and evaluation qualification NOT VERIFIED", second)
        self.assertNotIn("trained artifact in the governed factory", second)
        third, _assets, mode = cards.build_card(
            "model", "SZLHOLDINGS/test-model", audit, second)
        self.assertEqual(mode, "replace-marked")
        self.assertEqual(third.count("## SZL estate showcase card"), 1)

    def test_malformed_card_marker_fails_closed(self):
        audit = {
            "hf_models": {"total": 1}, "hf_datasets": {"total": 1},
            "hf_spaces": {"total": 1}, "generated_at": "2026-11-20T00:00:00Z",
            "mesh": {"files": []},
        }
        with self.assertRaisesRegex(ValueError, "SOURCE_CARD_SECTION_UNBOUND"):
            cards.build_card(
                "dataset", "SZLHOLDINGS/test-data", audit,
                "# Curated\n" + cards.CARD_MARK + " truncated")


    def test_unavailable_readme_cannot_overwrite_a_model_card(self):
        root = self.fake_queue([{"kind":"model","repo":"SZLHOLDINGS/test-model"}])
        with patch.dict(os.environ, {"SZL_HF_CARD_PUBLISH_TOKEN":"test-only",
                                     "SZL_HF_CARD_APPROVED_TARGET":"model:SZLHOLDINGS/test-model"}, clear=True), \
             patch.object(rollout_hf.cardbox, "fetch_readme", return_value=None), \
             patch.object(rollout_hf, "ndjson_commit", side_effect=AssertionError("commit")), \
             patch.object(rollout_hf.time, "sleep", return_value=None):
            rollout_hf.main(["--apply", "--repo", "SZLHOLDINGS/test-model"])
        rows=[json.loads(l) for l in (root/"rollout_receipts.jsonl").read_text().splitlines()]
        self.assertEqual(len(rows),1)
        self.assertIn("README_READ_UNAVAILABLE_FAIL_CLOSED",rows[0].get("err",""))
        self.assertFalse((root/"rollout_state.json").exists())


if __name__=="__main__":
    unittest.main()
