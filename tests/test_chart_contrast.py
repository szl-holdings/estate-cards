"""Generated charts keep ink on an explicit paper rect.

A dark GitHub or Hugging Face page shows through a chart with no background.
Near-black labels then disappear. These checks fail closed on that pattern and
on any text that would still be unreadable against the surface it is painted on.
"""
import json
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

from weaver import cards, charts, org_graphs

DARK_PAGE = "#0d1117"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "charts"
READABLE_HBAR = FIXTURES / "hbar-readable.svg"


class UnreadableChart(AssertionError):
    pass


def _channel(value):
    value = value / 255.0
    if value <= 0.04045:
        return value / 12.92
    return ((value + 0.055) / 1.055) ** 2.4


def _luminance(color):
    body = color[1:]
    if len(body) == 3:
        body = "".join(ch * 2 for ch in body)
    red, green, blue = (int(body[i:i + 2], 16) for i in (0, 2, 4))
    r, g, b = (_channel(channel) for channel in (red, green, blue))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(foreground, background):
    lighter = max(_luminance(foreground), _luminance(background))
    darker = min(_luminance(foreground), _luminance(background))
    return (lighter + 0.05) / (darker + 0.05)


def _hex(value):
    if not isinstance(value, str) or not value.startswith("#"):
        return None
    body = value[1:]
    if len(body) == 3:
        body = "".join(ch * 2 for ch in body)
    if len(body) != 6 or any(ch not in "0123456789abcdefABCDEF" for ch in body):
        return None
    return "#" + body.lower()


def paper_fill(root):
    view_box = (root.get("viewBox") or "").split()
    if len(view_box) != 4:
        return None
    width, height = float(view_box[2]), float(view_box[3])
    for rect in root.findall("{*}rect"):
        if rect.get("fill-opacity") not in (None, "1", "1.0"):
            continue
        fill = _hex(rect.get("fill"))
        if fill is None or float(rect.get("x") or 0) != 0 or float(rect.get("y") or 0) != 0:
            continue
        raw_w, raw_h = rect.get("width"), rect.get("height")
        percent = raw_w == "100%" and raw_h == "100%"
        try:
            sized = abs(float(raw_w) - width) < 0.1 and abs(float(raw_h) - height) < 0.1
        except (TypeError, ValueError):
            sized = False
        if percent or sized:
            return fill
    return None


def assert_readable(svg):
    """Raise UnreadableChart when ink would disappear on a dark page or on its own paper."""
    if not isinstance(svg, str) or "<svg" not in svg:
        raise UnreadableChart("not a chart")
    root = ET.fromstring(svg)
    paper = paper_fill(root)
    surface = paper or DARK_PAGE
    for node in root.findall(".//{*}text"):
        fill = _hex(node.get("fill")) or "#000000"
        size = float(node.get("font-size") or 16)
        weight = int(float(node.get("font-weight") or 400))
        minimum = 3.0 if size >= 18 or (size >= 14 and weight >= 700) else 4.5
        ratio = _contrast(fill, surface)
        if ratio + 1e-9 < minimum:
            where = "no background" if paper is None else surface
            raise UnreadableChart(
                "unreadable text on a dark page (%s): %s fill %s contrast %.2f < %.1f"
                % (where, node.text, fill, ratio, minimum))
        if paper is None and _luminance(fill) < 0.2:
            raise UnreadableChart("dark text and no background: %s" % node.text)
    if paper is None:
        marks = root.findall(".//{*}polyline") + root.findall(".//{*}line")
        marks += root.findall(".//{*}path") + root.findall(".//{*}circle")
        for node in marks:
            paint = _hex(node.get("stroke")) or _hex(node.get("fill"))
            if paint is None or paint == _hex(DARK_PAGE):
                continue
            if _contrast(paint, DARK_PAGE) < 3.0:
                raise UnreadableChart("mark %s unreadable on a dark page and no background" % paint)
    return paper


def assert_generated(svg):
    paper = assert_readable(svg)
    if paper != charts.PAPER.lower():
        raise UnreadableChart("generated chart has no explicit paper background")
    return paper


def _sample_hbar():
    return charts.hbar(
        [("alpha", 2), ("beta & co", 1)],
        title="Sample counts",
        source="synthetic fixture",
        captured_at="2026-12-16T00:00:00Z",
        width=480,
    )


class ChartContrastTest(unittest.TestCase):
    def test_dark_text_without_background_fails(self):
        with self.assertRaises(UnreadableChart) as caught:
            assert_readable((FIXTURES / "dark-text-no-background.svg").read_text(encoding="utf-8"))
        self.assertIn("no background", str(caught.exception))

    def test_low_contrast_text_on_paper_fails(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="40" viewBox="0 0 120 40">'
            '<rect x="0" y="0" width="120" height="40" fill="#ffffff"/>'
            '<text x="8" y="24" font-size="12" fill="#9AA7BD">faint</text></svg>'
        )
        with self.assertRaises(UnreadableChart) as caught:
            assert_readable(svg)
        self.assertIn("unreadable text", str(caught.exception))

    def test_dark_mark_without_background_fails(self):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="20" viewBox="0 0 40 20">'
            '<polyline points="0,10 40,10" fill="none" stroke="#030F29" stroke-width="2"/></svg>'
        )
        with self.assertRaises(UnreadableChart) as caught:
            assert_readable(svg)
        self.assertIn("no background", str(caught.exception))

    def test_every_generated_chart_is_readable_on_paper(self):
        samples = {
            "hbar": _sample_hbar(),
            "line": charts.line_chart(
                [{"name": "loss", "points": [(0, 3), (1, 1)]}],
                x_labels=[(0, "start"), (1, "end")],
                legend=["loss"],
                title="Loss",
                source="synthetic series",
                captured_at="2026-12-16T00:00:00Z",
            ),
            "donut": charts.donut(
                [("models", 3), ("datasets", 2)],
                title="Inventory",
                source="synthetic census",
                captured_at="2026-12-16T00:00:00Z",
            ),
            "empty": charts.donut([], title="Inventory"),
            "spark": charts.sparkline([(0, 1), (1, 0.4)]),
            "spark-ink": charts.sparkline([(0, 1), (1, 0.4)], color=charts.INK),
        }
        for name, svg in samples.items():
            with self.subTest(chart=name):
                assert_generated(svg)
                self.assertNotIn("LIVE", svg)
                self.assertNotIn("publication_eligible", svg)
        hbar = samples["hbar"]
        self.assertNotIn("MEASURED", hbar)
        labels = [node.text for node in ET.fromstring(hbar).findall("{*}text")]
        self.assertIn("alpha", labels)
        self.assertIn("beta & co", labels)
        self.assertIn("0", labels)
        self.assertIn("2", labels)
        self.assertIn("synthetic fixture · captured 2026-12-16T00:00:00Z", labels)
        line_labels = [node.text for node in ET.fromstring(samples["line"]).findall("{*}text")]
        self.assertIn("loss", line_labels)
        self.assertIn("start", line_labels)
        self.assertIn("synthetic series · captured 2026-12-16T00:00:00Z", line_labels)
        donut_labels = [node.text for node in ET.fromstring(samples["donut"]).findall("{*}text")]
        self.assertIn("models: 3", donut_labels)
        self.assertIn("datasets: 2", donut_labels)

    def test_readable_hbar_fixture_matches_the_generator(self):
        generated = _sample_hbar()
        self.assertEqual(READABLE_HBAR.read_text(encoding="utf-8"), generated)
        assert_generated(generated)

    def test_card_and_profile_charts_use_the_same_rule(self):
        audit = {
            "generated_at": "2026-11-23T04:46:11Z",
            "hf_models": {"total": 3, "label": "MEASURED"},
            "hf_datasets": {"total": 4, "label": "MEASURED"},
            "hf_spaces": {"total": 5, "label": "MEASURED"},
            "gh": {"label": "MEASURED", "total": 2},
            "gh_commits": {
                "label": "PARTIAL", "fetched_at": "2026-11-23T04:46:11Z",
                "detail": {"repo": 9}, "repos_unavailable": ["missing"],
            },
            "space_runtime": {
                "label": "MEASURED", "fetched_at": "2026-11-23T04:46:11Z",
                "stages": {"SZLHOLDINGS/example": "RUNNING"},
            },
            "mesh": {
                "label": "MEASURED", "fetched_at": "2026-11-23T04:46:11Z",
                "source": "hf khipu-scholar-runs tree mesh/",
                "files": ["mesh/kimi-frontier-op-20261120.json"],
            },
        }
        _, model_assets = cards.model_card("SZLHOLDINGS/szl-khipu", audit)
        self.assertNotIn("mesh-receipts.svg", model_assets)
        _, dataset_assets = cards.dataset_card("SZLHOLDINGS/khipu-scholar-runs", audit)
        self.assertIn("mesh-receipts.svg", dataset_assets)
        graphs = org_graphs.render(audit)
        for name, svg in {**model_assets, **dataset_assets, **graphs}.items():
            with self.subTest(asset=name):
                assert_generated(svg)
        self.assertIn("captured 2026-11-23T04:46:11Z", graphs["org-mesh.svg"])
        self.assertIn("hf khipu-scholar-runs tree mesh/", graphs["org-mesh.svg"])

    def test_hf_home_does_not_ship_an_unrelated_mesh_chart(self):
        # The mesh chart is one measured dataset listing. The org card and the
        # second-brain holo dataset are not that listing, so they must not
        # carry the old unreadable copy or embed it.
        root = Path(__file__).resolve().parents[1] / "hf"
        banned = (
            root / "README-space" / "assets" / "szl-card" / "mesh-receipts.svg",
            root / "datasets" / "szl-second-brain-holo-card" / "assets" / "szl-card" / "mesh-receipts.svg",
        )
        for path in banned:
            self.assertFalse(path.is_file(), path)
        embed = 'src="assets/szl-card/mesh-receipts.svg"'
        for pattern in ("*.md", "*.html"):
            for page in root.rglob(pattern):
                self.assertNotIn(embed, page.read_text(encoding="utf-8"), page)
        for page in root.rglob("README.md"):
            relative = page.relative_to(root).as_posix()
            if relative.startswith("datasets/khipu-scholar-runs/"):
                continue
            self.assertNotIn("mesh-receipts.svg", page.read_text(encoding="utf-8"), page)
        for path in root.rglob("mesh-receipts.svg"):
            relative = path.relative_to(root).as_posix()
            self.assertIn("datasets/khipu-scholar-runs/", relative)
            assert_generated(path.read_text(encoding="utf-8"))

    def test_checked_in_org_context_matches_current_audit(self):
        root = Path(__file__).resolve().parents[1]
        audit = json.loads((root / "data" / "audit-latest.json").read_text(encoding="utf-8"))
        for rel, repo, kind in (
            ("hf/README-space/assets/szl-card/org-context.svg", "SZLHOLDINGS/README", "space"),
            (
                "hf/datasets/szl-second-brain-holo-card/assets/szl-card/org-context.svg",
                "SZLHOLDINGS/szl-second-brain-holo-card",
                "dataset",
            ),
        ):
            with self.subTest(asset=rel):
                expected = cards.evidence_charts(audit, repo, kind)["org-context.svg"]
                actual = (root / rel).read_text(encoding="utf-8")
                self.assertEqual(actual, expected)
                assert_generated(actual)

    def test_signed_manifests_do_not_reference_removed_mesh_chart(self):
        root = Path(__file__).resolve().parents[1]
        for rel in (
            "hf/README-space/holo/holo-manifest-v1-1.json",
            "hf/datasets/szl-second-brain-holo-card/holo/holo-manifest-v1-1.json",
        ):
            with self.subTest(manifest=rel):
                manifest = json.loads((root / rel).read_text(encoding="utf-8"))
                self.assertNotIn("assets/szl-card/mesh-receipts.svg", manifest["artifacts"])
        dataset = json.loads(
            (root / "hf/datasets/szl-second-brain-holo-card/holo/holo-manifest-v1-1.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(dataset["repo"], "SZLHOLDINGS/szl-second-brain-holo-card")
        self.assertIn("holo/receipt-chain-3d-v1-1.svg", dataset["artifacts"])
        self.assertIn("assets/szl-card/org-context.svg", dataset["artifacts"])
        for old_frontier_file in (
            "frontier-handles.public.jsonl",
            "frontier-state.v1.json",
            "publication.json",
        ):
            self.assertNotIn(old_frontier_file, dataset["artifacts"])


if __name__ == "__main__":
    unittest.main()
