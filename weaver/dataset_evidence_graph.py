# SPDX-License-Identifier: Apache-2.0
"""Project dataset qualification records onto a typed evidence graph.

Output schema ``szl.evidence-graph/v1``: nodes ``{id, kind, label, state,
observed_at, detail}`` and edges ``{source, target, kind}``, the node and edge
shape the Estate Holo catalog graph already uses, plus a state and safe details.

Only public manifest rows are projected. Private rows leave a count. The graph
carries aggregates, digests and states: no row, cell value, class label, file
path of a private dataset or attestor name. Nothing here is simulated; a fact
that was not measured appears as an UNAVAILABLE node, not as a number.
"""
from __future__ import annotations

import json

from weaver import dataset_manifest as dm
from weaver import dataset_profile as dp
from weaver import recipe_binding as rb
from weaver import training_admission as ta

SCHEMA = "szl.evidence-graph/v1"
SCOPE = "PUBLIC_AGGREGATES_ONLY"
DOMAIN = "dataset"
MAX_NODES = 5_000
MAX_EDGES = 20_000
MAX_SAFE_INTEGER = 2**53 - 1
ASSESSMENT_STATES = ("HOLD", "ELIGIBLE_FOR_OWNER_REVIEW", "ADMITTED")
KNOWN_ACTIONS = dict(ta.NEXT_ACTIONS + (ta.READY_ACTION,))


class GraphError(ValueError):
    """The graph cannot be built from these records."""


def _node(nodes, identity, kind, label, state, observed_at, **detail):
    if identity in nodes:
        raise GraphError("duplicate node")
    for value in detail.values():
        if type(value) is int and not 0 <= value <= MAX_SAFE_INTEGER:
            raise GraphError("integer outside the range a browser can represent")
    nodes[identity] = {"id": identity, "kind": kind, "label": label, "state": state,
                       "observed_at": observed_at,
                       "detail": {k: v for k, v in sorted(detail.items()) if v is not None}}


def build(manifest, *, observed_at, profiles=None, assessments=(), bindings=(),
          max_age_s=86_400):
    """Return the evidence graph for the public rows of ``manifest``.

    ``profiles`` maps ``dataset id@revision`` to a profile report.
    """
    public, withheld = dm.export_public(manifest)
    observed_at = dm._stamp(observed_at, "observed_at")
    if type(max_age_s) is not int or not 60 <= max_age_s <= 31 * 86_400:
        raise GraphError("invalid max_age_s")
    profiles = dict(profiles or {})
    nodes, edges = {}, []

    def edge(source, target, kind):
        edges.append({"source": source, "target": target, "kind": kind})

    visible = {dm.revision_id(row) for row in public["datasets"]}
    for row in public["datasets"]:
        rid = dm.revision_id(row)
        if row["id"] not in nodes:
            _node(nodes, row["id"], "dataset", row["id"].split("/", 1)[1], "REPORTED",
                  row["provider"]["observed_at"], provider_license_tag=row["provider"]["license_tag"])
        measured = row["measured"]
        _node(nodes, rid, "revision", row["revision"][:12], measured["status"],
              measured["observed_at"], revision=row["revision"], files=len(measured["files"]),
              bytes=sum(f["bytes"] for f in measured["files"]) if measured["files"] else None,
              rows=measured["row_count"], profile_sha256=measured["profile_sha256"],
              limitations=len(row["limitations"]))
        edge(row["id"], rid, "HAS_REVISION")

        _node(nodes, "schema:" + rid, "schema", f"{len(row['schema']['fields'])} fields"
              if row["schema"]["fields"] else "schema not measured", row["schema"]["status"],
              measured["observed_at"], fields=len(row["schema"]["fields"]),
              nullable_fields=sum(f["nullable"] for f in row["schema"]["fields"]))
        edge(rid, "schema:" + rid, "HAS_SCHEMA")

        rights = row["rights"]
        _node(nodes, "rights:" + rid, "rights", "rights " + rights["status"].lower(),
              rights["status"], rights["attested_at"], license=rights["license"],
              permitted_uses=", ".join(rights["permitted_uses"]) or None,
              evidence_sha256=rights["evidence_sha256"])
        edge(rid, "rights:" + rid, "GOVERNED_BY")

        if not row["splits"]["definitions"]:
            _node(nodes, "split:" + rid, "split", "no splits declared",
                  row["splits"]["status"], None)
            edge(rid, "split:" + rid, "HAS_SPLIT")
        for split in row["splits"]["definitions"]:
            sid = "split:" + rid + "#" + split["name"]
            _node(nodes, sid, "split", split["name"], row["splits"]["status"],
                  measured["observed_at"], role=split["role"], rows=split["row_count"],
                  commitment_sha256=split["commitment_sha256"])
            edge(rid, sid, "HAS_SPLIT")

        for index, step in enumerate(row["lineage"]):
            tid = f"transformation:{rid}#{index}"
            _node(nodes, tid, "transformation", step["activity"], "REPORTED", step["at"],
                  inputs=len(step["inputs"]))
            edge(tid, rid, "GENERATED")
            for source in step["inputs"]:  # export_public kept only public rows of this manifest
                edge(source, tid, "USED_BY")

        for check in row["quality"]:
            mid = f"metric:{rid}#quality.{check['check']}"
            _node(nodes, mid, "metric", check["check"], check["status"], check["observed_at"],
                  value=check["value"])
            edge(rid, mid, "MEASURED_AS")

        report = profiles.pop(rid, None)
        if report is None:
            _node(nodes, f"metric:{rid}#profile", "metric", "profile not replayed",
                  "UNAVAILABLE", None)
            edge(rid, f"metric:{rid}#profile", "MEASURED_AS")
        else:
            if report.get("schema") != dp.SCHEMA:
                raise GraphError("invalid profile")
            matches = dp.profile_sha256(report) == measured["profile_sha256"]
            state = "MEASURED" if matches else "MISMATCH"
            totals = {
                "duplicate_rows": sum(s["duplicate_rows"] for s in report["splits"].values()),
                "null_cells": sum(f["nulls"] for s in report["splits"].values()
                                  for f in s["fields"]),
                "rows_shared_between_splits": sum(p["shared_rows"] for p in report["overlap"]),
                "split_pairs_with_schema_drift": len(report["schema_drift"]),
            }
            for name, value in totals.items():
                mid = f"metric:{rid}#{name}"
                _node(nodes, mid, "metric", name.replace("_", " "), state,
                      measured["observed_at"], value=value)
                edge(rid, mid, "MEASURED_AS")
            for split_name, split in sorted(report["splits"].items()):
                balance = split.get("label_balance")
                if balance:
                    mid = f"metric:{rid}#class_balance.{split_name}"
                    _node(nodes, mid, "metric", "class balance: " + split_name, state,
                          measured["observed_at"], classes=balance["classes"],
                          largest_class_rows=balance["largest_class_rows"],
                          smallest_class_rows=balance["smallest_class_rows"],
                          rows_without_label=balance["rows_without_label"])
                    edge(f"split:{rid}#{split_name}", mid, "MEASURED_AS")

    for record in assessments:
        try:
            action = (record["next_action"]["code"], record["next_action"]["text"])
            ok = (record["schema"] == ta.SCHEMA and record["state"] in ASSESSMENT_STATES
                  and record["purpose"] in ta.PURPOSES
                  and isinstance(record["reasons"], list)
                  and all(code in ta.REASONS for code in record["reasons"])
                  and (KNOWN_ACTIONS.get(action[0]) == action[1] or action == ta.ADMITTED_ACTION)
                  and isinstance(record["dataset"], str) and isinstance(record["revision"], str))
            dm._stamp(record["assessed_at"], "assessed_at")
        except (KeyError, TypeError, dm.ManifestError):
            ok = False
        if not ok:
            raise GraphError("invalid admission record")
        rid = record["dataset"] + "@" + record["revision"]
        if rid not in visible:
            withheld["withheld_admission_records"] = withheld.get("withheld_admission_records", 0) + 1
            continue
        aid = f"admission:{rid}#{record['purpose']}"
        _node(nodes, aid, "admission", record["purpose"] + " admission", record["state"],
              record["assessed_at"], reasons=", ".join(record["reasons"]) or None,
              next_action_code=record["next_action"]["code"],
              next_action=record["next_action"]["text"],
              assessment_sha256=ta.record_sha256(record))
        edge(rid, aid, "ASSESSED_AS")

    for binding in bindings:
        try:
            ok = (binding["schema"] == rb.SCHEMA and binding["launch_authorized"] is False
                  and isinstance(binding["recipe_id"], str)
                  and bool(rb.RECIPE_ID.fullmatch(binding["recipe_id"]))
                  and binding["binding_sha256"] == rb._digest(binding))
            refs = binding["training"] + binding["heldout"]
            ok = ok and all(isinstance(ref[k], str) for ref in refs
                            for k in ("dataset", "revision", "split"))
        except (KeyError, TypeError):
            ok = False
        if not ok:
            raise GraphError("invalid recipe binding")
        if any(ref["dataset"] + "@" + ref["revision"] not in visible for ref in refs):
            withheld["withheld_recipe_bindings"] = withheld.get("withheld_recipe_bindings", 0) + 1
            continue
        bid = "recipe:" + binding["recipe_id"]
        _node(nodes, bid, "recipe", binding["recipe_id"], "BOUND", None,
              binding_sha256=binding["binding_sha256"], launch_authorized="no")
        for ref in binding["training"]:
            edge(f"split:{ref['dataset']}@{ref['revision']}#{ref['split']}", bid, "TRAINS")
        for ref in binding["heldout"]:
            edge(f"split:{ref['dataset']}@{ref['revision']}#{ref['split']}", bid, "HELD_OUT_FROM")

    withheld["unmatched_profiles"] = len(profiles)
    if len(nodes) > MAX_NODES or len(edges) > MAX_EDGES:
        raise GraphError("graph too large for one view")
    keys = {(item["source"], item["target"], item["kind"]) for item in edges}
    if len(keys) != len(edges):
        raise GraphError("duplicate edge")
    incoming = dict.fromkeys(nodes, 0)
    outgoing = {key: [] for key in nodes}
    for item in edges:
        if item["source"] not in nodes or item["target"] not in nodes:
            raise GraphError("edge names a missing node")
        incoming[item["target"]] += 1
        outgoing[item["source"]].append(item["target"])
    ready = sorted(key for key, count in incoming.items() if count == 0)
    reached = 0
    while ready:
        reached += 1
        for target in outgoing[ready.pop()]:
            incoming[target] -= 1
            if incoming[target] == 0:
                ready.append(target)
    if reached != len(nodes):
        raise GraphError("lineage contains a cycle")
    return {"schema": SCHEMA, "scope": SCOPE, "domain": DOMAIN, "observed_at": observed_at,
            "max_age_s": max_age_s, "withheld": dict(sorted(withheld.items())),
            "nodes": [nodes[key] for key in sorted(nodes)],
            "edges": sorted(edges, key=lambda e: (e["source"], e["target"], e["kind"]))}


def canonical_bytes(graph):
    return (json.dumps(graph, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf-8")
