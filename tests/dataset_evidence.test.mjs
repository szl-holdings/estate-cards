// SPDX-License-Identifier: Apache-2.0
// Contract tests for the dataset evidence page: graph validation, freshness, layout,
// the table equivalent, and the page's fail-closed and accessibility markers.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import {
  SCHEMA, SCOPE, validateGraph, freshness, layers, layout, tableRows, neighbours, tone,
} from "../hf/README-space/dataset-evidence/evidence-graph.mjs";

const DIR = new URL("../hf/README-space/dataset-evidence/", import.meta.url);
const T = "2026-12-29T11:00:00Z";
const node = (id, kind, state, detail = {}) => ({ id, kind, label: id, state, observed_at: T, detail });
const graph = () => ({
  schema: SCHEMA, scope: SCOPE, domain: "dataset", observed_at: T, max_age_s: 86400,
  withheld: { withheld_private_revisions: 2 },
  nodes: [
    node("dataset:SZLHOLDINGS/x", "dataset", "REPORTED"),
    node("rev", "revision", "MEASURED", { rows: 52, files: 2 }),
    node("split:train", "split", "VERIFIED", { role: "train", rows: 40 }),
    node("rights", "rights", "MISSING"),
    { ...node("metric:profile", "metric", "UNAVAILABLE"), observed_at: null },
    node("admission", "admission", "HOLD", { next_action_code: "RIGHTS_MISSING" }),
  ],
  edges: [
    { source: "dataset:SZLHOLDINGS/x", target: "rev", kind: "HAS_REVISION" },
    { source: "rev", target: "split:train", kind: "HAS_SPLIT" },
    { source: "rev", target: "rights", kind: "GOVERNED_BY" },
    { source: "rev", target: "metric:profile", kind: "MEASURED_AS" },
    { source: "rev", target: "admission", kind: "ASSESSED_AS" },
  ],
});

test("a well-formed graph validates and layers follow the edges", () => {
  const g = validateGraph(graph());
  const layer = layers(g);
  assert.equal(layer.get("dataset:SZLHOLDINGS/x"), 0);
  assert.equal(layer.get("rev"), 1);
  assert.equal(layer.get("admission"), 2);
  for (const edge of g.edges) assert.ok(layer.get(edge.source) < layer.get(edge.target));
});

test("malformed, foreign or oversized graphs are refused", () => {
  const cases = [
    [(g) => { g.schema = "szl.evidence-graph/v2"; }, "GRAPH_SCHEMA"],
    [(g) => { g.scope = "ALL_ROWS"; }, "GRAPH_SCOPE"],
    [(g) => { g.extra = 1; }, "GRAPH_SHAPE"],
    [(g) => { g.observed_at = "yesterday"; }, "GRAPH_TIME"],
    [(g) => { g.max_age_s = 0; }, "GRAPH_MAX_AGE"],
    [(g) => { g.withheld = { rows: -1 }; }, "GRAPH_WITHHELD"],
    [(g) => { g.nodes.push(g.nodes[0]); }, "NODE_ID"],
    [(g) => { g.nodes[1].sample_row = "x"; }, "NODE_SHAPE"],
    [(g) => { g.nodes[1].state = "probably fine"; }, "NODE_FIELDS"],
    [(g) => { g.nodes[1].detail = { rows: 1.5 }; }, "NODE_DETAIL"],
    [(g) => { g.nodes[1].detail = { rows: ["a"] }; }, "NODE_DETAIL"],
    [(g) => { g.edges[0].target = "missing"; }, "EDGE_ENDS"],
    [(g) => { g.edges.push(g.edges[0]); }, "EDGE_DUPLICATE"],
    [(g) => { g.edges.push({ source: "admission", target: "rev", kind: "LOOPS" }); }, "GRAPH_CYCLE"],
  ];
  for (const [mutate, code] of cases) {
    const g = graph();
    mutate(g);
    assert.throws(() => validateGraph(g), { message: code }, code);
  }
  assert.throws(() => validateGraph(null), { message: "GRAPH_SHAPE" });
});

test("freshness is stated, never assumed", () => {
  const g = graph();
  const observed = Date.parse(T);
  assert.equal(freshness(g, observed + 1000), "FRESH");
  assert.equal(freshness(g, observed + 86400 * 1000 + 1), "STALE");
  assert.equal(freshness(g, observed - 3600 * 1000), "CLOCK_MISMATCH");
  assert.equal(freshness(g, Number.NaN), "CLOCK_MISMATCH");
});

test("layout is deterministic and stays inside the unit box", () => {
  const a = layout(graph());
  const shuffled = graph();
  shuffled.nodes.reverse();
  shuffled.edges.reverse();
  const b = layout(shuffled);
  assert.deepEqual([...a.entries()].sort(), [...b.entries()].sort());
  const seen = new Set();
  for (const p of a.values()) {
    for (const axis of ["x", "y", "z"]) assert.ok(p[axis] >= 0 && p[axis] <= 1);
    seen.add(p.x + ":" + p.y);
  }
  assert.equal(seen.size, a.size, "no two nodes share a 2D position");
});

test("the table lists every node with its state and details", () => {
  const rows = tableRows(graph());
  assert.equal(rows.length, 6);
  assert.equal(rows[0].kind, "dataset");
  const profile = rows.find((row) => row.id === "metric:profile");
  assert.equal(profile.observed_at, "not observed");
  assert.equal(profile.tone, "hold");
  assert.equal(rows.find((row) => row.id === "rev").detail, "files: 2; rows: 52");
  assert.deepEqual(neighbours(graph(), "rev").from, [{ id: "dataset:SZLHOLDINGS/x", kind: "HAS_REVISION" }]);
  assert.equal(neighbours(graph(), "rev").to.length, 4);
});

test("an unknown state is never shown as good", () => {
  assert.equal(tone("MEASURED"), "good");
  assert.equal(tone("HOLD"), "hold");
  assert.equal(tone("MISMATCH"), "bad");
  assert.equal(tone("PRODUCTION_READY"), "unclassified");
});

test("the page fails closed, stays same-origin and keeps a non-visual equivalent", () => {
  const app = readFileSync(new URL("app.mjs", DIR), "utf8");
  const html = readFileSync(new URL("index.html", DIR), "utf8");
  const css = readFileSync(new URL("style.css", DIR), "utf8");
  assert.ok(app.includes('const FEED = "./graph.json"'));
  assert.ok(app.includes('credentials: "same-origin"') && app.includes('cache: "no-store"'));
  for (const marker of ["NO_GRAPH_PUBLISHED", "FEED_UNREACHABLE", "validateGraph(", "prefers-reduced-motion", "webglAvailable()"]) {
    assert.ok(app.includes(marker), marker);
  }
  for (const banned of ["innerHTML", "localStorage", "sessionStorage", "document.cookie", "eval(", "new Function",
    "Math.random", "setInterval", "requestAnimationFrame", "WebSocket", "sendBeacon"]) {
    assert.ok(!app.includes(banned), "app.mjs must not use " + banned);
  }
  assert.equal((app.match(/https:\/\//g) || []).length, 0, "app.mjs names no remote origin");
  assert.deepEqual(app.match(/http:\/\/[^"]+/g), ["http://www.w3.org/2000/svg"], "only the SVG namespace");
  assert.equal((html.match(/https:\/\//g) || []).length, 1, "only the pinned three.js import is remote");
  assert.ok(html.includes("three@0.170.0"));
  for (const marker of ['role="status"', 'aria-live="polite"', "<table>", 'scope="col"', 'id="flat"', "<noscript>", 'lang="en"']) {
    assert.ok(html.includes(marker), marker);
  }
  assert.ok(css.includes("forced-colors") && css.includes("focus-visible") && css.includes("44px"));
  assert.ok(!css.includes("@import") && !css.includes("url("));
});
