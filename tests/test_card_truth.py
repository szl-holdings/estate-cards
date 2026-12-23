# SPDX-License-Identifier: MIT
"""Synthetic fail-closed source/readme and card-honesty checks: no network or secrets."""
import builtins
import io
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch
from xml.etree import ElementTree as ET

from weaver import cards

AUDIT = {
    "generated_at": "2026-11-20T08:20:00Z",
    "hf_models": {"total": 401},
    "hf_datasets": {"total": 172},
    "hf_spaces": {"total": 78},
    "mesh": {"files": []},
}


class Response:
    status = 200
    def __init__(self, data=b"# Valid existing README\n", content_type="text/plain; charset=utf-8"):
        self.data = data
        self.headers = {"Content-Type": content_type}
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self, limit):
        return self.data[:limit]


class CardTruthTest(unittest.TestCase):
    def test_model_card_uses_no_credential_and_does_not_claim_training(self):
        with patch.object(builtins, "open", side_effect=AssertionError("credential read")):
            text, assets = cards.model_card("SZLHOLDINGS/example", AUDIT)
        self.assertIn("model namespace", text)
        self.assertIn("Training / held-out evaluation:** UNKNOWN", text)
        self.assertIn("Artifact rights and weights:** NOT_REVIEWED", text)
        self.assertNotIn("trained artifact in the governed factory", text)
        self.assertTrue(assets)

    def test_model_card_distinguishes_unmapped_org_from_canonical_source(self):
        unknown, _ = cards.model_card("SZLHOLDINGS/unmapped-model", AUDIT)
        self.assertIn(
            "- **GitHub organization:** https://github.com/szl-holdings (repository mapping unavailable)",
            unknown.splitlines(),
        )
        self.assertNotIn("**Canonical source:**", unknown)
        self.assertNotIn("https://github.com/szl-holdings (org)", unknown)

        known, _ = cards.model_card("SZLHOLDINGS/szl-khipu", AUDIT)
        self.assertIn(
            "- **Canonical source:** [szl-khipu](https://github.com/szl-holdings/szl-khipu)",
            known.splitlines(),
        )
        self.assertNotIn("repository mapping unavailable", known)

    def test_metadata_cannot_smuggle_training_or_html(self):
        for value in ({"trained": "YES"}, {"signature_verified": "true"},
                      {"architecture": "<script>alert(1)</script>"},
                      {"parameters": "2B\nrights=cleared"}, []):
            with self.subTest(meta=value):
                with self.assertRaises(cards.CardReadHold):
                    cards.model_card("SZLHOLDINGS/example", AUDIT, value)

    def test_declared_metadata_is_labeled_unverified_and_html_escaped(self):
        body, _ = cards.model_card("SZLHOLDINGS/example", AUDIT,
                                   {"architecture": "Transformer & Experts"})
        self.assertIn("Declared architecture (unverified)", body)
        self.assertIn("Transformer &amp; Experts", body)
        self.assertNotIn("Transformer & Experts", body)

    def test_dataset_purpose_is_not_signed_data_provenance(self):
        body, _ = cards.dataset_card("SZLHOLDINGS/example", AUDIT, "<script>alert(1)</script>")
        self.assertIn("&lt;script&gt;", body)
        self.assertNotIn("<script>", body)
        self.assertIn("not independent dataset-lineage receipts", body)
        with self.assertRaises(cards.CardReadHold):
            cards.dataset_card("SZLHOLDINGS/example", AUDIT, "x\nunverified claim")

    def test_same_slug_in_distinct_hub_namespaces(self):
        repo_id = "SZLHOLDINGS/training-ledger-explorer"
        for kind, prefix, label in (
            ("space", "spaces/", "A Space in"),
            ("dataset", "datasets/", "A dataset repository"),
            ("model", "", "model namespace"),
        ):
            with self.subTest(kind=kind):
                body, assets, _ = cards.build_card(kind, repo_id, AUDIT, "")
                self.assertIn("](https://huggingface.co/" + prefix + repo_id + ")", body)
                self.assertIn(label, body)
                if kind != "model":
                    self.assertIn("org-context.svg", assets)
                    self.assertNotIn("mesh-receipts.svg", assets)
                    self.assertIn("repository mapping unavailable", body)
                    self.assertNotIn("**Canonical source:**", body)
                    self.assertNotIn('src="assets/szl-card/mesh-receipts.svg"', body)

    def test_space_card_preserves_mapped_source_without_unrelated_mesh_chart(self):
        audit = dict(AUDIT, mesh={
            "label": "MEASURED",
            "fetched_at": "2026-11-23T04:46:11Z",
            "source": "hf khipu-scholar-runs tree mesh/",
            "files": ["mesh/kimi-frontier-op-20261120.json"],
        })
        body, assets = cards.space_card("SZLHOLDINGS/llm-router-live", audit)
        self.assertIn("**Canonical source:** https://github.com/szl-holdings/szl-router", body)
        self.assertNotIn("mesh-receipts.svg", assets)
        self.assertNotIn("mesh-receipts.svg", body)
        self.assertIn("org-context.svg", assets)

    def test_mesh_receipt_chart_stays_on_the_measured_dataset_only(self):
        files = [
            "mesh/cto-capability-chatgpt-outside-review-20261120.json",
            "mesh/cto-capability-chatgpt-outside-review-r2-20261120.json",
            "mesh/cto-capability-chatgpt-outside-review-r3-20261120.json",
            "mesh/cto-capability-chatgpt-outside-review-r4-20261120.json",
            "mesh/cto-capability-chatgpt-outside-review-r5-20261120.json",
            "mesh/eval-khipu-structure-v1-boot.json",
            "mesh/eval-khipu-structure-v1-crash.json",
            "mesh/eval-khipu-structure-v1-eval.json",
            "mesh/eval-khipu-structure-v1-parked.json",
            "mesh/eval-khipu-structure-v1-preds.jsonl",
            "mesh/eval-khipu-structure-v1-state.json",
            "mesh/kimi-frontier-op-20261120.json",
        ]
        audit = dict(AUDIT, mesh={
            "label": "MEASURED",
            "fetched_at": "2026-11-23T04:46:11Z",
            "source": "hf khipu-scholar-runs tree mesh/",
            "files": files,
        })
        body, assets = cards.dataset_card("SZLHOLDINGS/khipu-scholar-runs", audit)
        svg = assets["mesh-receipts.svg"]
        self.assertIn('alt="Receipt families on khipu-scholar-runs mesh/"', body)
        self.assertIn('src="assets/szl-card/mesh-receipts.svg"', body)
        self.assertIn("cto-capability-chatgpt-outside-rev", svg)
        self.assertIn("eval-khipu-structure", svg)
        self.assertIn("hf khipu-scholar-runs tree mesh/", svg)
        self.assertIn("captured 2026-11-23T04:46:11Z", svg)
        self.assertIn("(MEASURED)", svg)
        root_texts = [node.text for node in ET.fromstring(svg).findall("{*}text")]
        self.assertIn("cto-capability-chatgpt-outside-rev", root_texts)
        self.assertEqual(root_texts.count("5"), 1)
        self.assertIn("6", root_texts)

        unrelated = (
            ("dataset", "SZLHOLDINGS/frontier-54-runs"),
            ("dataset", "SZLHOLDINGS/example"),
            ("space", "SZLHOLDINGS/llm-router-live"),
            ("space", "SZLHOLDINGS/khipu-scholar-runs"),
            ("model", "SZLHOLDINGS/szl-khipu"),
            ("model", "SZLHOLDINGS/salad-khipu-scholar-v1"),
            ("model", "SZLHOLDINGS/khipu-scholar-runs"),
        )
        for kind, repo in unrelated:
            with self.subTest(kind=kind, repo=repo):
                built, built_assets, _ = cards.build_card(kind, repo, audit, "")
                self.assertNotIn("mesh-receipts.svg", built_assets)
                self.assertNotIn("mesh-receipts.svg", built)
        unmapped, _ = cards.dataset_card("SZLHOLDINGS/example", audit)
        self.assertIn("repository mapping unavailable", unmapped)
        self.assertNotIn("https://github.com/szl-holdings (org)", unmapped)
        self.assertNotIn("**Canonical source:**", unmapped)

    def test_mesh_chart_is_withheld_without_a_measured_listing(self):
        files = ["mesh/kimi-frontier-op-20261120.json"]
        source = "hf khipu-scholar-runs tree mesh/"
        for mesh in (
            {"files": files, "source": source},
            {"label": "REPORTED", "files": files, "source": source, "fetched_at": "2026-11-23T04:46:11Z"},
            {"label": "MEASURED", "files": files, "source": "hf other-dataset tree mesh/", "fetched_at": "2026-11-23T04:46:11Z"},
            {"label": "MEASURED", "files": [], "source": source},
        ):
            with self.subTest(mesh=mesh):
                _, assets = cards.dataset_card("SZLHOLDINGS/khipu-scholar-runs", dict(AUDIT, mesh=mesh))
                self.assertNotIn("mesh-receipts.svg", assets)

    def test_refresh_preserves_exact_prefix_and_suffix_for_all_card_kinds(self):
        repo = "SZLHOLDINGS/example"
        heading = "\n\n---\n\n## SZL estate showcase card\n\n"
        prefix = "# Authored content ▷  \n\n" + heading
        suffix = "\r\n\r\n<!-- HOLO3D:v1 -->\r\nLater section with <sub>credits</sub>.  \n"
        for kind in ("model", "dataset", "space"):
            with self.subTest(kind=kind):
                footer = cards._footer(kind, repo, "2026-11-20T06:11:56Z")
                before = prefix + "Old showcase\n" + footer + suffix
                with patch.object(cards, "now", return_value="2026-11-30T23:30:00Z"):
                    after, _, mode = cards.build_card(kind, repo, AUDIT, before)
                    repeat, _, _ = cards.build_card(kind, repo, AUDIT, after)
                self.assertEqual(mode, "replace-marked")
                self.assertTrue(after.startswith(prefix))
                self.assertTrue(after.endswith(suffix))
                self.assertNotIn("Old showcase", after)
                self.assertEqual(repeat, after)

    def test_refresh_refuses_truncated_mismatched_and_duplicate_footers(self):
        repo = "SZLHOLDINGS/example"
        prefix = "# Curated\n\n---\n\n## SZL estate showcase card\n\nOld showcase\n"
        footer = cards._footer("space", repo, "2026-11-20T06:11:56Z")
        for ambiguous in (
            footer.split("\n", 1)[0] + "\n<sub>A later author's note</sub>",
            footer.removesuffix("</sub>") + "\n\nAnother section</sub>",
            cards._footer("space", "SZLHOLDINGS/different", "2026-11-20T06:11:56Z"),
            footer + "\n" + footer,
        ):
            with self.subTest(ambiguous=ambiguous), self.assertRaisesRegex(
                ValueError, "SOURCE_CARD_SECTION_UNBOUND"
            ):
                cards.build_card("space", repo, AUDIT, prefix + ambiguous)

    def test_curated_readme_is_appended_not_replaced(self):
        existing = "# Curated source\n" + "Historical details.\n" * 40 + "\r\n  \t"
        body, _, mode = cards.build_card("space", "SZLHOLDINGS/example", AUDIT, existing)
        self.assertEqual(mode, "append")
        self.assertTrue(body.startswith(existing))
        self.assertIn("SZL estate showcase card", body)

    def test_http_404_without_metadata_proof_stays_held(self):
        error = urllib.error.HTTPError("https://huggingface.co/test", 404, "not found", {}, None)
        with patch.object(cards, "_auth_headers", return_value={"Authorization": "Bearer synthetic"}), \
             patch.object(cards._READ_OPENER, "open", side_effect=error):
            with self.assertRaisesRegex(cards.CardReadHold, "CARD_SOURCE_UNVERIFIED"):
                cards.fetch_readme("SZLHOLDINGS/example", "model")

    def test_upstream_rejection_never_becomes_compose_permission(self):
        for code in (401, 403, 429, 503):
            error = urllib.error.HTTPError("https://huggingface.co/test", code, "error", {}, None)
            with self.subTest(code=code):
                with patch.object(cards, "_auth_headers", return_value={"Authorization": "Bearer test"}), \
                     patch.object(cards._READ_OPENER, "open", side_effect=error):
                    with self.assertRaisesRegex(cards.CardReadHold, "CARD_READ_UNAVAILABLE"):
                        cards.fetch_readme("SZLHOLDINGS/example", "model")

    def test_network_timeout_fails_closed(self):
        with patch.object(cards, "_auth_headers", return_value={"Authorization": "Bearer test"}), \
             patch.object(cards._READ_OPENER, "open", side_effect=TimeoutError("hung")):
            with self.assertRaisesRegex(cards.CardReadHold, "CARD_READ_UNAVAILABLE"):
                cards.fetch_readme("SZLHOLDINGS/example", "dataset")

    def test_source_read_is_bounded_and_exact(self):
        body = b"---\ntitle: Existing\n---\nCurated source content.\n"
        with patch.object(cards, "_auth_headers", return_value={"Authorization": "Bearer test"}), \
             patch.object(cards._READ_OPENER, "open", return_value=Response(body)):
            self.assertEqual(cards.fetch_readme("SZLHOLDINGS/example", "dataset").encode(), body)

    def test_empty_html_invalid_encoding_and_oversize_fail(self):
        cases = (
            (Response(b""), "CARD_READ_EMPTY"),
            (Response(b"<html>challenge</html>", "text/html"), "CARD_READ_CONTENT_TYPE_INVALID"),
            (Response(b"\xff\xfe"), "CARD_READ_NOT_UTF8"),
            (Response(b"a" * (cards.README_LIMIT + 1)), "CARD_READ_TOO_LARGE"),
        )
        for response, reason in cases:
            with self.subTest(reason=reason):
                with patch.object(cards, "_auth_headers", return_value={"Authorization": "Bearer test"}), \
                     patch.object(cards._READ_OPENER, "open", return_value=response):
                    with self.assertRaisesRegex(cards.CardReadHold, reason):
                        cards.fetch_readme("SZLHOLDINGS/example", "model")

    def test_bad_repo_id_fails_before_authentication(self):
        for value in ("SZLHOLDINGS/../other", "other/name", "SZLHOLDINGS/name?test", ""):
            with self.subTest(value=value):
                with patch.object(cards, "_auth_headers", side_effect=AssertionError("credential accessed")):
                    with self.assertRaisesRegex(cards.CardReadHold, "CARD_SOURCE_ID_INVALID"):
                        cards.fetch_readme(value, "model")

    def test_missing_auth_is_generic_hold(self):
        with patch.object(builtins, "open", side_effect=OSError("synthetic no auth")):
            with self.assertRaisesRegex(cards.CardReadHold, "CARD_AUTH_UNAVAILABLE"):
                cards._auth_headers()

    def test_redirect_cannot_forward_bearer_to_any_origin(self):
        request = urllib.request.Request(
            "https://huggingface.co/models/SZLHOLDINGS/example/raw/main/README.md",
            headers={"Authorization": "Bearer synthetic"},
        )
        with self.assertRaisesRegex(cards.CardReadHold, "CARD_READ_REDIRECT_REFUSED"):
            cards._NoRedirect().redirect_request(
                request, io.BytesIO(b""), 302, "Moved", {}, "https://evil.example/steal",
            )


class CardCanonicalRoutesTest(unittest.TestCase):
    """Live-observed route semantics, synthetic network-free request validation."""

    def test_model_readme_uses_canonical_route_not_false_404_models_prefix(self):
        called = []

        def fake_open(request, timeout):
            called.append(request.full_url)
            return Response(b"# Existing curated model card\n")

        with (
            patch.object(cards, "_auth_headers", return_value={"Authorization": "Bearer synthetic"}),
            patch.object(cards._READ_OPENER, "open", side_effect=fake_open),
        ):
            result = cards.fetch_readme("SZLHOLDINGS/SZL-Khipu-Yachay-Nano", "model")
        self.assertEqual(result, "# Existing curated model card\n")
        self.assertEqual(
            called,
            ["https://huggingface.co/SZLHOLDINGS/SZL-Khipu-Yachay-Nano/raw/main/README.md"],
        )

    def test_dataset_uses_specific_route_and_space_direct_read_is_denied(self):
        called = []

        def fake_open(request, timeout):
            called.append(request.full_url)
            return Response()

        with (
            patch.object(cards, "_auth_headers", return_value={"Authorization": "Bearer synthetic"}),
            patch.object(cards._READ_OPENER, "open", side_effect=fake_open),
        ):
            self.assertTrue(cards.fetch_readme("SZLHOLDINGS/example", "dataset"))
            with self.assertRaisesRegex(cards.CardReadHold, "CARD_SOURCE_ID_INVALID"):
                cards.fetch_readme("SZLHOLDINGS/example", "space")
        self.assertEqual(called, [
            "https://huggingface.co/datasets/SZLHOLDINGS/example/raw/main/README.md"
        ])


if __name__ == "__main__":
    unittest.main()


class SourceMappingFallbackTest(unittest.TestCase):
    """An unknown Space/repo pair must never emit an org-root source declaration."""

    def test_source_for_unknown_pair_is_none_not_org_root(self):
        from weaver.policy import GH, source_for

        assert source_for("SZLHOLDINGS/a11oy") == GH + "/a11oy"
        assert source_for("SZLHOLDINGS/not-a-mapped-space") is None
        # An org-root URL without a repository path is not a source.
        assert "(org)" not in str(source_for("SZLHOLDINGS/not-a-mapped-space"))
