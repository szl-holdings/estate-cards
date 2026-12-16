#!/usr/bin/env python3
"""Adds the 'github' block to holo/data.json from the public GitHub org szl-holdings.

Public repositories only; private repositories are neither counted nor named.
Reads the GitHub REST API. GITHUB_TOKEN is optional and only raises the rate limit;
it is never written to the output. Usage: python3 collect_github.py data.json
"""
import json, os, sys, time, urllib.request, urllib.error, concurrent.futures as cf
from datetime import datetime, timezone

ORG = "szl-holdings"
API = "https://api.github.com"
TOK = os.environ.get("GITHUB_TOKEN")
CORE = {"szl-verified-frontier", "frontier-unification"}
MATERIAL = {"acoustic-validation", "szl-muhu-frontier", "yarqa", "yarqa-argo-receipts"}
AUDIT_NAMES = {"eternal-auditor", "szl-evidence-mandate", "szl-crosscheck", "szl-org-health",
               "szl-infra-warden", "governed-receipt-verifier", "szl-ci-witness", "ci-witness-action"}
GROUP_ORDER = ["quartet-core", "rust", "lean-project", "material-science", "audit", "pypi-mirror"]
PYPI_STUB = "pypi package mirror"  # README-only repos that point at a PyPI project

def now(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def get(path, raw=False):
    h = {"User-Agent": "szl-holo-collector", "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json"}
    if TOK: h["Authorization"] = "Bearer " + TOK
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path, headers=h), timeout=60) as r:
                b = r.read(); return b if raw else json.loads(b)
        except urllib.error.HTTPError as e:
            # 403/429 from GitHub's secondary rate limit: honour Retry-After, else back off.
            if attempt == 5 or e.code not in (403, 429, 500, 502, 503, 504): raise
            ra = e.headers.get("Retry-After") if e.headers else None
            time.sleep(min(int(ra), 120) if ra and ra.isdigit() else 5 * 2 ** attempt)
        except Exception:
            if attempt == 5: raise
            time.sleep(3 * (attempt + 1))

def classify(r):
    n = r["name"]; out = {"cargo": 0, "rs": 0, "lake": 0, "lean": 0, "coffee": 0, "mathlib": False, "audit_dir": False}
    try:
        t = get(f"/repos/{ORG}/{n}/git/trees/{r['default_branch']}?recursive=1")
        paths = [e["path"] for e in t.get("tree", []) if e["type"] == "blob"]
    except Exception as e:
        return dict(out, tree_error=type(e).__name__)
    base = lambda p: p.rsplit("/", 1)[-1]
    out["cargo"] = sum(base(p) == "Cargo.toml" for p in paths)
    out["rs"] = sum(p.endswith(".rs") for p in paths)
    out["lake"] = sum(base(p) in ("lakefile.lean", "lakefile.toml") for p in paths)
    out["lean"] = sum(p.endswith(".lean") for p in paths)
    out["coffee"] = sum(p.endswith(".coffee") or p.startswith("coffee/") for p in paths)
    out["py"] = sum(p.endswith(".py") for p in paths)
    out["audit_dir"] = any(p.startswith("audit/") for p in paths)
    if out["lake"]:
        for p in paths:
            if base(p) == "lake-manifest.json":
                try:
                    if b"mathlib" in get(f"/repos/{ORG}/{n}/contents/{p}", raw=True): out["mathlib"] = True
                except Exception: pass
    return out

def quartet_audit():
    """Reads the committed 10-pass audit receipts of szl-verified-frontier (public)."""
    src = "https://github.com/szl-holdings/szl-verified-frontier/tree/main/audit/receipts/szl-verified-frontier"
    try:
        t = get(f"/repos/{ORG}/szl-verified-frontier/git/trees/main?recursive=1")
        ps = sorted(e["path"] for e in t["tree"] if e["path"].startswith("audit/receipts/szl-verified-frontier/pass") and e["path"].endswith(".json"))
        ok = 0
        for p in ps:
            if json.loads(get(f"/repos/{ORG}/szl-verified-frontier/contents/{p}", raw=True)).get("all_ok") is True: ok += 1
        return {"source": src, "fetched_at": now(), "status": "ok", "passes_expected": 10, "receipts_found": len(ps), "receipts_all_ok": ok,
                "note": "all_ok means every required check of that pass exited 0 when the receipt was written; not a certification"}
    except Exception as e:
        return {"source": src, "fetched_at": now(), "status": "unavailable", "error": type(e).__name__}

def main(path):
    t0 = time.time(); fetched = now()
    repos, page = [], 1
    while True:
        b = get(f"/orgs/{ORG}/repos?type=public&per_page=100&page={page}")
        if not b: break
        repos += [r for r in b if not r.get("private")]; page += 1
    with cf.ThreadPoolExecutor(4) as ex: sig = list(ex.map(classify, repos))
    # Second, sequential pass for trees that hit GitHub's secondary rate limit.
    for k, (r, s) in enumerate(zip(repos, sig)):
        if s.get("tree_error"):
            time.sleep(5); sig[k] = classify(r)
    items = []
    for r, s in zip(repos, sig):
        n = r["name"]; lang = r.get("language"); text = (n + " " + (r.get("description") or "") + " " + " ".join(r.get("topics") or [])).lower()
        tags = []
        if n in CORE: tags.append("quartet-core")
        if s.get("cargo") or s.get("rs"): tags.append("rust")
        if s.get("coffee"): tags.append("coffee")
        if s.get("lake") or s.get("lean"): tags.append("lean")
        if s.get("lake") or lang == "Lean": tags.append("lean-project")
        if s.get("mathlib"): tags.append("mathlib")
        if n in CORE or n in MATERIAL: tags.append("material-science")
        if n in AUDIT_NAMES or "audit" in text or "crosscheck" in text or s.get("audit_dir"): tags.append("audit")
        if s.get("py") or lang == "Python": tags.append("python")
        if (r.get("description") or "").lower().startswith(PYPI_STUB): tags.append("pypi-mirror")
        g = next((o for o in GROUP_ORDER if o in tags), None) or ("python" if lang == "Python" else ("other" if lang else "uncovered"))
        items.append({"id": n, "url": r["html_url"], "archived": r["archived"], "fork": r["fork"], "primary_language": lang,
                      "group": g, "tags": tags, "stars": r.get("stargazers_count"), "open_issues": r.get("open_issues_count"),
                      "description": (r.get("description") or "")[:200], "last_modified": r.get("pushed_at"),
                      "classify_error": s.get("tree_error")})
    active = [i for i in items if not i["archived"]]
    count = lambda pred: sum(1 for i in active if pred(i))
    block = {
        "source": f"{API}/orgs/{ORG}/repos?type=public + git trees (file-signature classification)",
        "fetched_at": fetched, "status": "ok" if not any(i["classify_error"] for i in items) else "partial",
        "scope": "public repos only; private repos are neither counted nor named",
        "public_count": len(items), "public_active": len(active), "public_archived": len(items) - len(active),
        "classification_rule": "group = first of quartet-core, rust (Cargo.toml or .rs), lean-project (lakefile or Lean primary), material-science (named list), audit (name/description/topic or audit/ dir), pypi-mirror (README-only PyPI stub); else primary language. Tags are multi-label.",
        "domains": {
            "python": count(lambda i: "python" in i["tags"]),
            "rust": count(lambda i: "rust" in i["tags"]),
            "coffee": count(lambda i: "coffee" in i["tags"]),
            "material_science": count(lambda i: "material-science" in i["tags"]),
            "lean": count(lambda i: "lean-project" in i["tags"]),
            "mathlib": count(lambda i: "mathlib" in i["tags"]),
            "audit": count(lambda i: "audit" in i["tags"]),
            "pypi_mirror": count(lambda i: "pypi-mirror" in i["tags"]),
            "uncovered": count(lambda i: i["group"] == "uncovered"),
        },
        "items": sorted(items, key=lambda i: i["id"].lower()),
        "collector_seconds": round(time.time() - t0, 1),
    }
    block["quartet_audit"] = quartet_audit()
    d = json.load(open(path))
    d["github"] = block
    json.dump(d, open(path, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in block.items() if k != "items"}, indent=1))

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data.json")
