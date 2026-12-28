# SPDX-License-Identifier: Apache-2.0
"""Synthetic input files only. No Hub or operator access."""
import hashlib
import unittest

from weaver.dataset_repair import MAX_BYTES, candidate


REPO = "SZLHOLDINGS/example"
PREFIX = b"---\ntags:\n  - szl-kind:corpus\n---\n\n"
ORIGINAL = b"---\nlicense: mit\ntags:\n- example\n---\n# Body\n"


class DatasetRepairTests(unittest.TestCase):
    def review(self, old=ORIGINAL, tagged=None, now=None):
        tagged = PREFIX + old if tagged is None else tagged
        return candidate(REPO, old, tagged, tagged if now is None else now)

    def test_later_body_edits_and_hashes_are_preserved(self):
        body = "# New title\r\nπ and 🪶\n---\nfooter".encode()
        now = PREFIX + ORIGINAL.split(b"# Body")[0] + body
        new, report = self.review(now=now)
        self.assertEqual(new, b"---\nlicense: mit\ntags:\n- szl-kind:corpus\n- example\n---\n" + body)
        self.assertFalse(report["publication_authorized"])
        self.assertEqual(report["status"], "REVIEW_ONLY")
        for field, source in (("body", body), ("before", ORIGINAL), ("tagged", PREFIX + ORIGINAL),
                              ("current", now), ("candidate", new)):
            self.assertEqual(report["sha256"][field], hashlib.sha256(source).hexdigest())
        with self.assertRaises(ValueError):
            self.review(now=new)

    def test_crlf_header_keeps_current_body_bytes(self):
        old = ORIGINAL.replace(b"\n", b"\r\n")
        result, _ = self.review(old=old, now=PREFIX + old + b"Later\n")
        self.assertEqual(result, old.replace(b"- example", b"- szl-kind:corpus\r\n- example") + b"Later\n")
        with self.assertRaises(ValueError):
            self.review(old=old, now=PREFIX + ORIGINAL)
        with self.assertRaises(ValueError):
            self.review(old=old.replace(b"mit\r\n", b"mit\n"))

    def test_tag_layouts(self):
        for source, expected in (
            (b"", b"tags:\n- szl-kind:corpus\nlicense: mit"),
            (b"tags:\n  - x\n", b"tags:\n  - szl-kind:corpus\n  - x"),
            (b"tags: [x, y]\n", b"tags: [szl-kind:corpus, x, y]"),
        ):
            with self.subTest(source=source):
                old = b"---\nlicense: mit\n" + source + b"---\nbody"
                new, _ = self.review(old=old)
                self.assertIn(expected, new)
                self.assertTrue(new.endswith(b"\n---\nbody"))

    def test_hold_non_prepend_and_intervening_prose(self):
        for tagged in (ORIGINAL, PREFIX + b"# Heading\n" + ORIGINAL,
                       PREFIX + ORIGINAL + b"changed", PREFIX + PREFIX + ORIGINAL,
                       PREFIX.replace(b"tags:", b"license: other\ntags:") + ORIGINAL):
            with self.subTest(tagged=tagged), self.assertRaises(ValueError):
                self.review(tagged=tagged)

    def test_hold_later_license_or_classification_edits(self):
        for new in ((PREFIX + ORIGINAL).replace(b"mit", b"apache-2.0"),
                    PREFIX.replace(b"corpus", b"evidence") + ORIGINAL):
            with self.assertRaises(ValueError):
                self.review(now=new)

    def test_hold_ambiguous_keys_and_unsupported_tags(self):
        for extra in (b"tags: [a]\n", b"license: apache-2.0\n", b"'license': mit\n",
                      b"tags: []\n", b"---\n---\n", b"\tinvalid\n"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.review(old=ORIGINAL.replace(b"license:", extra + b"license:"))
        for old in (ORIGINAL.replace(b"- example", b"- szl-kind:evidence"),
                    ORIGINAL.replace(b"tags:\n- example", b"tags: scalar"),
                    ORIGINAL.replace(b"license: mit\n", b""), b"---\nlicense: mit\n"):
            with self.assertRaises(ValueError):
                self.review(old=old)

    def test_hold_oversize_non_utf8_and_invalid_repo(self):
        for raw in (b"", b"\xff", b"\0", b"a" * (MAX_BYTES + 1)):
            with self.assertRaises(ValueError):
                self.review(now=raw)
        for repo in ("other/example", "SZLHOLDINGS/../bad", "SZLHOLDINGS/"):
            with self.assertRaises(ValueError):
                candidate(repo, ORIGINAL, PREFIX + ORIGINAL, PREFIX + ORIGINAL)
