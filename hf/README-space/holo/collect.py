#!/usr/bin/env python3
"""SZL Holo-Live data collector. Read-only.

Pulls live public metrics from Hugging Face (SZLHOLDINGS), Cloudflare GraphQL
Analytics (a-11-oy.com, a11oy.net), PyPI + pypistats (org szl-holdings) and the
a11oy health endpoint, then writes a sanitized data.json with public numbers only.

Tokens are read from env vars (HF_TOKEN optional, CLOUDFLARE_API_TOKEN for CF)
and are never written, logged or embedded. Private HF repos are excluded.
Any source that fails is recorded with status "error" and its numbers stay
null (rendered as UNKNOWN). Nothing is ever filled with sample values.

Usage: python3 collect.py [--out data.json] [--cf-snapshot cf_raw.json]
  --cf-snapshot: if the env token cannot read analytics, use a raw GraphQL
  response captured separately (labelled as a snapshot, never as live).
"""
import json, os, sys, time, datetime as dt, urllib.request, urllib.error, re
from concurrent.futures import ThreadPoolExecutor

UA = "szl-holo-collector/1.0 (+https://a-11-oy.com)"
HF = "https://huggingface.co/api"
ORG = "SZLHOLDINGS"
CF_ZONES = ["a-11-oy.com", "a11oy.net"]
PYPI_ORG = "szl-holdings"
HERE = os.path.dirname(os.path.abspath(__file__))

def now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

def get(url, headers=None, data=None, timeout=25):
    h = {"User-Agent": UA, "Accept": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h, data=data)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")

def jget(url, headers=None, data=None, timeout=25):
    return json.loads(get(url, headers, data, timeout)[1])

def err(e):
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    return type(e).__name__ + (": " + str(e)[:120] if str(e) else "")

def hf_headers():
    t = os.environ.get("HF_TOKEN")
    return {"Authorization": "Bearer " + t} if t else {}

# ---------------- Hugging Face ----------------
def hf_list(kind, expand):
    q = "&".join("expand[]=" + e for e in expand)
    url = f"{HF}/{kind}?author={ORG}&limit=1000" + ("&" + q if q else "")
    return jget(url, hf_headers())

def collect_hf():
    out = {"source": "https://huggingface.co/api (author=SZLHOLDINGS)", "fetched_at": now()}
    groups = {}
    specs = {
        "models": ("models", ["downloads", "downloadsAllTime", "likes", "lastModified", "trendingScore", "private", "pipeline_tag"]),
        "datasets": ("datasets", ["downloads", "downloadsAllTime", "likes", "lastModified", "trendingScore", "private"]),
        "spaces": ("spaces", ["likes", "lastModified", "trendingScore", "private", "runtime", "sdk"]),
        "kernels": ("kernels", []),
    }
    for name, (kind, expand) in specs.items():
        g = {"source": f"{HF}/{kind}?author={ORG}", "fetched_at": now()}
        try:
            try:
                rows = hf_list(kind, expand)
            except urllib.error.HTTPError:
                rows = hf_list(kind, [])
            items = []
            for r in rows:
                if r.get("private"):
                    continue
                rid = r.get("id") or r.get("modelId")
                rt = r.get("runtime") or {}
                items.append({
                    "id": rid,
                    "downloads_30d": r.get("downloads"),
                    "downloads_all_time": r.get("downloadsAllTime"),
                    "likes": r.get("likes"),
                    "trending": r.get("trendingScore"),
                    "last_modified": r.get("lastModified") or r.get("createdAt"),
                    "pipeline_tag": r.get("pipeline_tag"),
                    "sdk": r.get("sdk"),
                    "runtime_stage": rt.get("stage") if name == "spaces" else None,
                    "hardware": (rt.get("hardware") or {}).get("current") if name == "spaces" else None,
                })
            g.update(status="ok", scope="public", public_count=len(items), items=items)
        except Exception as e:
            g.update(status="error", scope="public", error=err(e), public_count=None, items=[])
        groups[name] = g
    # spaces whose runtime was not expanded: per-space runtime lookups
    sp = groups.get("spaces", {})
    missing = [i for i in sp.get("items", []) if i["runtime_stage"] is None]
    def rt(i):
        try:
            d = jget(f"{HF}/spaces/{i['id']}/runtime", hf_headers(), timeout=15)
            i["runtime_stage"] = d.get("stage"); i["hardware"] = (d.get("hardware") or {}).get("current")
        except Exception as e:
            i["runtime_stage"] = None; i["runtime_error"] = err(e)
    if missing:
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(rt, missing))
    out["groups"] = groups
    out["scope"] = "public repos only; private repos are neither counted nor named"
    out["status"] = "ok" if all(g["status"] == "ok" for g in groups.values()) else "partial"
    return out

# ---------------- Cloudflare ----------------
CF_Q = """query($zone:String!,$d0:Date!,$t0:Time!){viewer{zones(filter:{zoneTag:$zone}){
 d:httpRequests1dGroups(limit:10,filter:{date_geq:$d0},orderBy:[date_ASC]){dimensions{date} sum{requests cachedRequests threats pageViews bytes cachedBytes} uniq{uniques}}
 h:httpRequests1hGroups(limit:30,filter:{datetime_geq:$t0},orderBy:[datetime_ASC]){dimensions{datetime} sum{requests cachedRequests threats pageViews} uniq{uniques}}
}}}"""

def cf_parse(zz):
    daily = [{"date": x["dimensions"]["date"], "requests": x["sum"]["requests"], "cached": x["sum"]["cachedRequests"],
              "threats": x["sum"]["threats"], "uniques": x["uniq"]["uniques"], "page_views": x["sum"]["pageViews"]} for x in zz["d"]][-7:]
    hourly = [{"t": x["dimensions"]["datetime"], "requests": x["sum"]["requests"], "cached": x["sum"]["cachedRequests"],
               "threats": x["sum"]["threats"], "uniques": x["uniq"]["uniques"]} for x in zz["h"]][-24:]
    def agg(rows):
        req = sum(r["requests"] for r in rows); c = sum(r["cached"] for r in rows)
        return {"requests": req, "threats": sum(r["threats"] for r in rows),
                "cache_ratio": round(c / req, 4) if req else None,
                "uniques_sum_of_buckets": sum(r["uniques"] for r in rows)}
    return {"status": "ok", "last_24h": agg(hourly), "last_7d": agg(daily), "daily": daily, "hourly": hourly,
            "window_note": "24h = last 24 hourly buckets; 7d = last 7 UTC days incl. today (partial)",
            "note": "visitors = sum of per-bucket unique IPs (Cloudflare uniq.uniques); not de-duplicated across buckets; cache ratio = cachedRequests/requests"}

def collect_cf_snapshot(path, env_error):
    raw = json.load(open(path))
    out = {"source": "Cloudflare GraphQL Analytics via the Cloudflare MCP connector (one-off read for this preview; not repeatable by collect.py)",
           "fetched_at": raw.get("fetched_at", "").replace(".000Z", "Z").split(".")[0] + "Z", "zones": {}, "env_token_error": env_error}
    ok = True
    for zn in CF_ZONES:
        r = raw.get("out", {}).get(zn, {})
        try:
            if r.get("errors") or "error" in r:
                raise RuntimeError(str(r.get("errors") or r.get("error"))[:160])
            out["zones"][zn] = dict(cf_parse(r["data"]["viewer"]["zones"][0]), fetched_at=out["fetched_at"])
        except Exception as e:
            out["zones"][zn] = {"status": "error", "error": err(e)}; ok = False
    out["status"] = "snapshot" if ok else "partial"
    return out

def collect_cf():
    out = {"source": "https://api.cloudflare.com/client/v4/graphql (httpRequests1dGroups, httpRequests1hGroups)", "fetched_at": now(), "zones": {}}
    tok = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not tok:
        out.update(status="error", error="CLOUDFLARE_API_TOKEN MISSING")
        return out
    H = {"Authorization": "Bearer " + tok, "Content-Type": "application/json"}
    try:
        zl = jget("https://api.cloudflare.com/client/v4/zones?per_page=50", H)
        ids = {z["name"]: z["id"] for z in zl.get("result", [])}
    except Exception as e:
        out.update(status="error", error="zone list: " + err(e)); return out
    t = dt.datetime.now(dt.timezone.utc)
    d0 = (t - dt.timedelta(days=6)).date().isoformat()
    t0 = (t - dt.timedelta(hours=24)).replace(minute=0, second=0, microsecond=0).isoformat().replace("+00:00", "Z")
    errs = []
    for zn in CF_ZONES:
        if zn not in ids:
            out["zones"][zn] = {"status": "error", "error": "zone not visible to token"}; errs.append(zn); continue
        try:
            body = json.dumps({"query": CF_Q, "variables": {"zone": ids[zn], "d0": d0, "t0": t0}}).encode()
            r = jget("https://api.cloudflare.com/client/v4/graphql", H, body)
            if r.get("errors"):
                msg = "; ".join(e.get("message", "") for e in r["errors"])
                raise RuntimeError(re.sub(r"token\.[0-9a-f]+", "token.<id>", msg)[:200])
            out["zones"][zn] = dict(cf_parse(r["data"]["viewer"]["zones"][0]), fetched_at=now())
        except Exception as e:
            out["zones"][zn] = {"status": "error", "error": err(e)}; errs.append(zn)
    out["status"] = "ok" if not errs else ("error" if len(errs) == len(CF_ZONES) else "partial")
    if errs:
        out["error"] = out["zones"][errs[0]].get("error")
    return out

# ---------------- PyPI ----------------
def pypi_names():
    try:
        s, html = get(f"https://pypi.org/org/{PYPI_ORG}/", {"Accept": "text/html"})
        names = sorted(set(re.findall(r'href="/project/([^/"]+)/"', html)))
        if names:
            return names, f"https://pypi.org/org/{PYPI_ORG}/ (live)"
    except Exception:
        pass
    seed = json.load(open(os.path.join(HERE, "pypi_org_seed.json")))
    return seed["names"], f"pypi_org_seed.json (org page captured {seed['fetched_at']}; pypi.org serves a JS challenge to scripts) - each name re-verified via JSON API ownership"

def collect_pypi():
    out = {"source": "https://pypi.org/pypi/<name>/json + https://pypistats.org/api", "fetched_at": now()}
    names, how = pypi_names()
    out["name_source"] = how
    def one(n):
        p = {"name": n, "url": f"https://pypi.org/project/{n}/"}
        try:
            d = jget(f"https://pypi.org/pypi/{n}/json")
            info = d["info"]; own = (d.get("ownership") or {}).get("organization")
            ups = [u["upload_time_iso_8601"] for u in d.get("urls", [])]
            p.update(version=info.get("version"), summary=(info.get("summary") or "")[:160], org=own,
                     verified_org=(own == PYPI_ORG), last_release=max(ups) if ups else None,
                     releases=len(d.get("releases", {})))
        except Exception as e:
            p.update(pypi_error=err(e), verified_org=False)
        time.sleep(0.3)
        def stats(url):
            # pypistats.org rate-limits bursts (HTTP 429); back off and retry before giving up.
            for wait in (0, 10, 30):
                time.sleep(wait)
                try:
                    return jget(url)["data"]
                except Exception as e:
                    if "429" not in err(e) or wait == 30: raise
        try:
            r = stats(f"https://pypistats.org/api/packages/{n}/recent")
            p.update(dl_last_day=r.get("last_day"), dl_last_week=r.get("last_week"), dl_last_month=r.get("last_month"))
            o = stats(f"https://pypistats.org/api/packages/{n}/overall?mirrors=false")
            series = {}
            for row in o:
                if row.get("category") == "without_mirrors":
                    series[row["date"]] = row["downloads"]
            p["daily"] = [[k, series[k]] for k in sorted(series)][-30:]
        except Exception as e:
            p.update(stats_error=err(e), dl_last_day=None, dl_last_week=None, dl_last_month=None, daily=[])
        return p
    pk = []
    for n in names:
        pk.append(one(n)); time.sleep(0.4)
    out["packages"] = [x for x in pk if x.get("verified_org")]
    out["rejected_not_in_org"] = [x["name"] for x in pk if not x.get("verified_org")]
    out["status"] = "ok" if out["packages"] and not any("stats_error" in x for x in out["packages"]) else "partial"
    return out

# ---------------- Flags ----------------
def collect_flags():
    out = {"fetched_at": now(), "definition": "SZL 'flags' = (1) live readiness/honesty flags reported by the a11oy health endpoint, (2) honesty claims declared by the HF front door, (3) the governance flag SZL_APPLY_MEASURED_LABELS, (4) platform feature-flag seed defaults (repo szl-holdings/platform). Read-only."}
    try:
        d = jget("https://a-11-oy.com/api/a11oy/healthz", {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/130 szl-holo-collector"})
        o = d.get("operational_readiness", {}); f = o.get("frontier", {})
        out["readiness"] = {"source": "https://a-11-oy.com/api/a11oy/healthz", "status": "ok", "fetched_at": now(),
            "service_status": d.get("status"), "operational_readiness": o.get("status"), "ready": o.get("ready"),
            "service_blockers": o.get("service_blockers"), "ready_tiles": f.get("ready_tiles"),
            "blocked_tiles": [{"name": t.get("name"), "reasons": t.get("reasons")} for t in f.get("blocked_tiles", [])],
            "doctrine": d.get("doctrine") if isinstance(d.get("doctrine"), (str, int, float)) else (d.get("doctrine") or {}).get("version") if isinstance(d.get("doctrine"), dict) else None,
            "version": d.get("version")}
    except Exception as e:
        out["readiness"] = {"source": "https://a-11-oy.com/api/a11oy/healthz", "status": "error", "error": err(e)}
    try:
        d = jget("https://huggingface.co/spaces/SZLHOLDINGS/README/raw/main/deployment.json")
        out["front_door_claims"] = {"source": "https://huggingface.co/spaces/SZLHOLDINGS/README/blob/main/deployment.json", "status": "ok", "fetched_at": now(), "claims": d.get("claims")}
    except Exception as e:
        out["front_door_claims"] = {"status": "error", "error": err(e)}
    out["governance"] = [{"key": "SZL_APPLY_MEASURED_LABELS", "value": "OFF", "basis": "owner policy: MEASURED labels need Stephen's separate named yes; runtime env value not read by this collector"},
                         {"key": "khipu_promotion", "value": "HOLD", "basis": "restricted-abstention condition unresolved (2/6)"}]
    try:
        s, sql = get("https://raw.githubusercontent.com/szl-holdings/platform/main/lib/db/drizzle/0006_platform_feature_flags_seed.sql", {"Accept": "text/plain"})
        rows = re.findall(r"\(\s*'([a-z0-9_]+)',\s*'([^']*)',\s*'(?:[^']|'')*',\s*(true|false),\s*(\d+)", sql)
        out["platform_feature_flags"] = {"source": "https://github.com/szl-holdings/platform/blob/main/lib/db/drizzle/0006_platform_feature_flags_seed.sql",
            "status": "ok", "fetched_at": now(), "note": "seed defaults only; live values live in the platform database and were NOT read",
            "flags": [{"key": k, "name": n, "seed_enabled": e == "true", "seed_rollout_pct": int(p)} for k, n, e, p in rows]}
    except Exception as e:
        out["platform_feature_flags"] = {"status": "error", "error": err(e)}
    return out

def main():
    outp = os.path.join(HERE, "data.json")
    if "--out" in sys.argv:
        outp = sys.argv[sys.argv.index("--out") + 1]
    t0 = time.time()
    with ThreadPoolExecutor(4) as ex:
        fh, fc, fp, ff = ex.submit(collect_hf), ex.submit(collect_cf), ex.submit(collect_pypi), ex.submit(collect_flags)
        data = {"schema": "szl.holo-live/v1", "generated_at": now(), "hf": fh.result(), "cloudflare": fc.result(), "pypi": fp.result(), "flags": ff.result()}
    snap = sys.argv[sys.argv.index("--cf-snapshot") + 1] if "--cf-snapshot" in sys.argv else None
    if data["cloudflare"]["status"] != "ok" and snap and os.path.exists(snap):
        data["cloudflare"] = collect_cf_snapshot(snap, data["cloudflare"].get("error"))
    data["collector_seconds"] = round(time.time() - t0, 1)
    data["generated_at_end"] = now()
    blob = json.dumps(data, indent=1)
    if re.search(r"hf_[A-Za-z0-9]{20,}|ghp_|github_pat_|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|eyJ[A-Za-z0-9_-]{20,}", blob):
        sys.exit("refusing to write: token-like string found in output")
    open(outp, "w").write(blob)
    print("wrote", outp, len(blob), "bytes in", data["collector_seconds"], "s")
    for k in ("hf", "cloudflare", "pypi"):
        print(k, data[k].get("status"), data[k].get("error", ""))

if __name__ == "__main__":
    main()
