# SPDX-License-Identifier: Apache-2.0
"""Build a review-only public dataset inventory. No credentials, no Hub writes."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import urllib.request

from weaver.dataset_repair import candidate, MAX_BYTES, PREFIX
from weaver.source_guard import REPO_ID, SHA40


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read(path, *, inventory=False):
    limit = 4_000_000 if inventory else MAX_BYTES
    req = urllib.request.Request("https://huggingface.co/" + path,
                                 headers={"User-Agent": "SZL-dataset-review/1"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=10) as response:
        if response.status != 200 or response.headers.get_content_type() == "text/html":
            raise ValueError("unexpected_response")
        if inventory and "next" in response.headers.get("Link", ""):
            raise ValueError("incomplete_inventory")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("oversize_response")
    return data


def inspect(row, fetch=read):
    repo, head = row["id"], row["sha"]
    if (not REPO_ID.fullmatch(repo) or not SHA40.fullmatch(head)
            or row.get("private") is not False):
        raise ValueError("invalid_public_inventory")
    record = {"repo": repo, "head": head, "status": "HOLD"}

    def snapshot(sha):
        if not SHA40.fullmatch(sha):
            raise ValueError("invalid_revision")
        return fetch(f"datasets/{repo}/raw/{sha}/README.md")

    try:
        current = snapshot(head)
        if not PREFIX.match(current):
            if any(tag.startswith("license:") for tag in row.get("tags", [])):
                record["status"] = "LICENSE_TAG_PRESENT"
            else:
                record["reason"] = "NO_RECOGNIZED_PREPEND"
            return record
        history = json.loads(fetch(f"api/datasets/{repo}/commits/{head}"))
        positions = [i for i, entry in enumerate(history)
                     if entry["title"].startswith("tag: szl-kind:")]
        if (not history or history[0]["id"] != head or len(positions) != 1
                or positions[0] + 1 >= len(history)):
            record["reason"] = "HISTORY_REVIEW"
            return record
        index = positions[0]
        parent = history[index + 1]["id"]
        tagged = history[index]["id"]
        before = snapshot(parent)
        after = current if tagged == head else snapshot(tagged)
        marker = PREFIX.match(after)
        if not marker:
            record["reason"] = "TAG_HEADER_DIFFERENT"
            return record
        tail = after[marker.end():]
        if tail != before:
            record["reason"] = "HISTORY_DIFF"
            if tail == before.lstrip(b"\r\n"):
                record["reason"] = "PREPEND_STRIPPED_BLANK_LINES"
            elif tail.rstrip(b"\r\n") == before.rstrip(b"\r\n"):
                record["reason"] = "PREPEND_CHANGED_FINAL_NEWLINE"
            elif tail == before.replace(b"\r\n", b"\n"):
                record["reason"] = "PREPEND_NORMALIZED_CRLF"
            elif tail.lstrip(b"\r\n") == before:
                record["reason"] = "PREPEND_ADDED_BLANK_LINES"
            elif tail == before.strip() + b"\n":
                record["reason"] = "PREPEND_STRIPPED_WHITESPACE"
            return record
        if not before.startswith(b"---\n"):
            record["reason"] = "ORIGINAL_HEADER_NOT_FIRST"
            return record
        try:
            _, evidence = candidate(repo, before, after, current)
        except ValueError as exc:
            codes = {"ambiguous or duplicate field": "AMBIGUOUS_FIELD",
                     "authored metadata changed": "METADATA_CHANGED",
                     "ambiguous header boundary": "BOUNDARY_REVIEW",
                     "original license requires review": "LICENSE_REVIEW",
                     "classification already present": "DUPLICATE_CLASSIFICATION",
                     "unsupported tag layout": "UNSUPPORTED_TAGS"}
            record["reason"] = codes.get(str(exc), "RECONSTRUCTION_HOLD")
            return record
        record.update(evidence, before=parent, tagged=tagged)
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, OSError) as exc:
        record["reason"] = type(exc).__name__
    return record


def main():
    inventory = json.loads(read("api/datasets?author=SZLHOLDINGS&full=true&limit=500",
                                inventory=True))
    if (not isinstance(inventory, list) or not 0 < len(inventory) <= 200
            or len({r["id"].lower() for r in inventory}) != len(inventory)):
        raise ValueError("invalid_inventory_size_or_duplicates")
    with ThreadPoolExecutor(max_workers=3) as executor:
        results = sorted(executor.map(inspect, inventory), key=lambda row: row["repo"])
    counts = Counter(r["status"] for r in results)
    reasons = Counter(r["reason"] for r in results if "reason" in r)
    report = {"schema": "dataset-review/v1", "publication_authorized": False,
              "observed_at": datetime.now(timezone.utc).isoformat(),
              "counts": counts, "holds": reasons, "datasets": results}
    with Path("dataset-review.json").open("x", encoding="utf-8") as output:
        json.dump(report, output, sort_keys=True, indent=2)
        output.write("\n")
    print(json.dumps({"counts": counts, "holds": reasons}, sort_keys=True))
    if any(reason != "NO_RECOGNIZED_PREPEND" for reason in reasons):
        raise SystemExit("Review incomplete. Inspect held rows before relying on counts.")


if __name__ == "__main__":
    main()
