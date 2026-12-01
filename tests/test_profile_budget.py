"""No-network synthetic tests for source-owned profile summary rendering."""
import unittest

from weaver.gen_profile_section import render


def fixture():
    return {
        "generated_at": "2026-11-20T03:48:04Z",
        "gh": {"total": 182},
        "hf_models": {"total": 413},
        "hf_datasets": {"total": 173},
        "hf_spaces": {"total": 2},
        "mesh": {"files": ["a", "b"]},
        "space_runtime": {"stages": {"one": "RUNNING", "two": "PAUSED"}},
    }


class ProfileRenderingTests(unittest.TestCase):
    def test_short_index_has_marker_and_not_false_full_fleet_claim(self):
        index, detail = render(fixture())
        self.assertLessEqual(len(index.split()), 35)
        self.assertIn("szl:estate-cards:v1 generated", index)
        self.assertIn("<!-- /szl:estate-cards:v1 -->", index)
        self.assertIn("ESTATE_AT_A_GLANCE.md", index)
        self.assertNotIn("all models operational", index.lower())
        self.assertIn("1/2 Spaces labeled RUNNING", detail)
        self.assertIn("182", detail)
        self.assertIn("413", detail)
        self.assertIn("not training completions", detail)

    def test_missing_runtime_is_unverified_not_zero(self):
        data = fixture()
        data.pop("space_runtime")
        self.assertIn("unavailable", render(data)[1])

    def test_partial_runtime_does_not_claim_fleet_stage(self):
        data = fixture()
        data["space_runtime"]["stages"].pop("two")
        self.assertIn("coverage incomplete", render(data)[1])

    def test_rejects_untrusted_counts_and_dates(self):
        for path, value in (
            (("gh", "total"), True),
            (("hf_models", "total"), -1),
            (("hf_datasets", "total"), "173"),
            (("hf_spaces", "total"), 1_000_001),
            (("generated_at",), "tomorrow"),
        ):
            data = fixture()
            if len(path) == 1:
                data[path[0]] = value
            else:
                data[path[0]][path[1]] = value
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    render(data)

    def test_rejects_missing_receipt_list(self):
        data = fixture()
        data["mesh"] = {}
        with self.assertRaises(ValueError):
            render(data)


def row(name, **values):
    return dict({"name": name, "isPrivate": False, "primaryLanguage": {"name": "Python"},
                 "stargazerCount": 0}, **values)


def catalog(*items, **values):
    audit = fixture()
    audit["gh"].update({"label": "MEASURED", "fetched_at": "2026-11-20T03:48:09Z",
                        "items": list(items), **values})
    return render(audit)[1].split("## GitHub repository evidence\n", 1)[1]


class RepositoryCatalogTests(unittest.TestCase):
    def test_source_navigation_accessible_chart_and_real_zero(self):
        page = catalog(row("beta"), row("alpha", primaryLanguage={"name": "C++"}, stargazerCount=12))
        self.assertIn("captured 2026-11-20T03:48:09Z", page)
        self.assertIn("accTitle:", page)
        self.assertIn('"C++" : 1', page)
        self.assertIn("| C++ | 1 |", page)
        self.assertIn("| Python | 0 | [beta Actions](https://github.com/szl-holdings/beta/actions)", page)
        self.assertLess(page.index("[alpha]"), page.index("[beta]"))
        self.assertEqual(page, catalog(row("alpha", primaryLanguage={"name": "C++"}, stargazerCount=12), row("beta")))

    def test_ambiguous_and_restricted_repositories_are_absent(self):
        page = catalog(row("yes"), row("restricted", isPrivate=True), row("internal", visibility="INTERNAL"),
                       row("shadow"), row("DUP"), row("dup", isPrivate=True), row("unknown", isPrivate=None),
                       row("bad](https://example.com)"), row(".."), private=["SHADOW"])
        self.assertIn("1 repository marked public at capture from 9 observed rows", page)
        for marker in ("restricted", "internal", "shadow", "DUP", "/dup", "/unknown", "example.com", "/.."):
            self.assertNotIn(marker, page)

    def test_missing_metrics_stay_unknown_and_labels_are_safe(self):
        page = catalog(row("example", stargazerCount=True, primaryLanguage={"name": 'x" : 100'}))
        self.assertIn("| Unknown | Unknown |", page)
        self.assertIn('"Unknown" : 1', page)
        self.assertNotIn('x"', page)

    def test_unmeasured_empty_or_unverified_sections_do_not_invent_charts(self):
        for page in (catalog(label="UNKNOWN"), catalog(fetched_at="yesterday"), catalog(private=None)):
            self.assertIn("unavailable", page)
            self.assertNotIn("mermaid", page)
        self.assertIn("0 repositories marked public at capture from 0 observed rows", catalog())
        self.assertNotIn("mermaid", catalog())


if __name__ == "__main__":
    unittest.main()
