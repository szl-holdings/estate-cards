# SPDX-License-Identifier: MIT
"""Unknown repository kinds fail before any card rendering."""
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from weaver import cards


class KindAdmissionTest(unittest.TestCase):
    def test_invalid_kind_refused_before_rendering(self):
        class SpaceKind(str):
            pass

        invalid_kinds = (
            "kernel", "spaces", "dataset ", "MODEL", "unknown", "",
            None, True, 1, [], {}, SpaceKind("space"),
        )
        with ExitStack() as stack:
            guards = [
                stack.enter_context(patch.object(cards, name, side_effect=AssertionError("render attempted")))
                for name in ("now", "model_card", "dataset_card", "space_card", "_footer", "evidence_charts")
            ]
            for kind in invalid_kinds:
                with self.subTest(kind_type=type(kind).__name__):
                    with self.assertRaisesRegex(cards.CardReadHold, "^CARD_REPOSITORY_KIND_INVALID$"):
                        cards.build_card(kind, "DEMO-ORG/card-fixture-kind", {}, "")
            for guard in guards:
                guard.assert_not_called()


if __name__ == "__main__":
    unittest.main()
