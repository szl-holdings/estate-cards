"""Preserve authored card bytes, including short dataset metadata."""
import unittest
from unittest.mock import patch

from weaver import cards


REPO = "SZLHOLDINGS/fixture-card"
HEADING = "\n\n---\n\n## SZL estate showcase card\n\n"
NOW = "2026-12-27T00:00:00Z"


class CardPreservationTests(unittest.TestCase):
    def render(self, value, kind="dataset"):
        with patch.object(cards, "now", return_value=NOW), \
             patch.object(cards, "dataset_card", return_value=("# Generated\n", {})), \
             patch.object(cards, "model_card", return_value=("# Generated\n", {})):
            return cards.build_card(kind, REPO, {}, value)

    def test_short_authored_markdown_and_exact_line_endings_survive(self):
        for text in ("# Data\nTerms: original.\n", "note  \r\n", "é — 測試\r\n", "   \n"):
            with self.subTest(text=text):
                rendered, _, mode = self.render(text)
                self.assertTrue(rendered.startswith(text))
                self.assertEqual(rendered.count(HEADING), 1)
                self.assertEqual(self.render(rendered)[0], rendered)

    def test_header_only_and_inline_dashes_are_preserved(self):
        for text in (
            "---\nlicense: apache-2.0\ntags: [a---b]\n---",
            "\ufeff---\r\nlicense: mit\r\nconfigs:\r\n- config_name: default\r\n  data_files: x---y.parquet\r\n---\r\n",
            "---\nbase_model: owner/model\n---\n# Short card\n",
        ):
            with self.subTest(text=text):
                rendered, _, mode = self.render(text, "model" if "base_model" in text else "dataset")
                self.assertEqual(mode, "append")
                self.assertTrue(rendered.startswith(text))
                self.assertEqual(self.render(rendered, "model" if "base_model" in text else "dataset")[0], rendered)

    def test_empty_card_can_be_refreshed_without_duplicate_managed_section(self):
        rendered, _, mode = self.render("")
        self.assertEqual(mode, "compose")
        self.assertFalse(rendered.lstrip().startswith("---"))
        self.assertEqual(rendered.count(HEADING), 1)
        again, _, mode = self.render(rendered)
        self.assertEqual(mode, "replace-marked")
        self.assertEqual(again, rendered)

    def test_double_and_unclosed_header_hold_before_rendering(self):
        for text in (
            "---\ntags: [new]\n---\n---\nlicense: apache-2.0\n---\n# Data\n",
            "---\r\ntags: [new]\r\n---\r\n\r\n---\r\nlicense: mit\r\n---\r\n",
            "\ufeff---\nlicense: mit\n# missing closing line",
        ):
            with self.subTest(text=text):
                with patch.object(cards, "dataset_card", side_effect=AssertionError("rendered")) as render:
                    with self.assertRaisesRegex(cards.CardReadHold, "^CARD_FRONT_MATTER_AMBIGUOUS$"):
                        cards.build_card("dataset", REPO, {}, text)
                    render.assert_not_called()

    def test_managed_heading_without_matching_marker_is_held(self):
        with self.assertRaisesRegex(ValueError, "SOURCE_CARD_SECTION_UNBOUND"):
            self.render("# Existing" + HEADING + "unbound content")

    def test_non_text_source_refuses(self):
        for value in (None, b"", {}, 7):
            with self.subTest(value=value), self.assertRaisesRegex(cards.CardReadHold, "^CARD_SOURCE_TEXT_INVALID$"):
                self.render(value)

    def test_legacy_unbound_compose_stays_held(self):
        original = "# Old generated card\n" + cards._footer("dataset", REPO, NOW)
        with self.assertRaisesRegex(ValueError, "SOURCE_CARD_SECTION_UNBOUND"):
            self.render(original)


if __name__ == "__main__":
    unittest.main()
