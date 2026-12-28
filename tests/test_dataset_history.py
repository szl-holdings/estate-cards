# SPDX-License-Identifier: Apache-2.0
import json
import unittest

from weaver.dataset_history import inspect


class DatasetHistoryTests(unittest.TestCase):
    def setUp(self):
        self.repo = "SZLHOLDINGS/example"
        self.head = "a" * 40
        self.prior = "b" * 40
        self.row = dict(id=self.repo, sha=self.head, private=False)
        self.old = b"---\nlicense: mit\n---\n# Original\n"
        self.now = b"---\ntags:\n  - szl-kind:evidence\n---\n\n" + self.old
        self.log = [dict(id=self.head, title="tag: szl-kind:evidence"),
                    dict(id=self.prior, title="original")]

    def fetch(self, path):
        if path == f"api/datasets/{self.repo}/commits/{self.head}":
            return json.dumps(self.log).encode()
        if path == f"datasets/{self.repo}/raw/{self.head}/README.md":
            return self.now
        if path == f"datasets/{self.repo}/raw/{self.prior}/README.md":
            return self.old
        self.fail("unbound source read")

    def test_record_has_immutable_identity_and_no_card_contents(self):
        record = inspect(self.row, self.fetch)
        self.assertEqual(record["status"], "REVIEW_ONLY")
        self.assertEqual(record["before"], self.prior)
        self.assertFalse(record["publication_authorized"])
        self.assertNotIn("# Original", json.dumps(record))

    def test_refuse_missing_predecessor_or_wrong_head(self):
        self.log.pop()
        self.assertEqual(inspect(self.row, self.fetch)["reason"], "HISTORY_REVIEW")
        self.log[0]["id"] = self.prior
        self.assertEqual(inspect(self.row, self.fetch)["status"], "HOLD")

    def test_changed_content_and_network_error_are_holds(self):
        self.now += b"unrelated"
        self.assertEqual(inspect(self.row, self.fetch)["status"], "HOLD")

        def unavailable(path):
            raise TimeoutError("untrusted response text")

        record = inspect(self.row, unavailable)
        self.assertEqual(record["reason"], "TimeoutError")
        self.assertNotIn("untrusted", json.dumps(record))

    def test_unknown_public_status_and_non_org_names_stop_before_io(self):
        for extra in ({"private": None}, {"private": True},
                      {"id": "other/example"}, {"sha": "../main"}):
            with self.assertRaises(ValueError):
                inspect({**self.row, **extra}, lambda path: self.fail(path))

    def test_unrecognized_and_already_classified_are_separate(self):
        self.now = self.old
        self.assertEqual(inspect(self.row, self.fetch)["reason"], "NO_RECOGNIZED_PREPEND")
        self.row["tags"] = ["license:mit"]
        self.assertEqual(inspect(self.row, self.fetch)["status"], "LICENSE_TAG_PRESENT")
