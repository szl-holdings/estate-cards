#!/usr/bin/env python3
"""Rewrites the GitHub domain counts in the org card (index.html) and the Space README.md
from holo/data.json, so the card never carries hand-typed counts.

Usage (from the Space root): python3 holo/render_counts.py [--check]
--check exits 1 if either file would change (for CI), and writes nothing.
"""
import json, re, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GH = "https://github.com/szl-holdings/"
NOTE = {"yarqa": " (CFD)", "yarqa-argo-receipts": " (ocean profiles)"}
PY_START = ["szl-forge", "szl-khipu", "hatun-mcp"]
ORDER = ["szl-verified-frontier", "frontier-unification", "lutar-lean", "a11oy"]  # lead repos first

def et(iso):
    t = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    # America/New_York: EST (UTC-5) Nov-Mar, EDT (UTC-4) otherwise; DST edges are close enough for a caption
    off = 4 if 3 < t.month < 11 else 5
    l = t - timedelta(hours=off)
    return l.strftime("%b %-d, %Y, %-I:%M %p") + (" EDT" if off == 4 else " ET")

def main():
    check = "--check" in sys.argv
    g = json.loads((ROOT / "holo" / "data.json").read_text(encoding="utf-8"))["github"]
    if g.get("status") != "ok":
        sys.exit(f"github block status is {g.get('status')}; refusing to render partial counts")
    act = [i for i in g["items"] if not i["archived"]]
    D = g["domains"]
    tag = lambda t: sorted((i["id"] for i in act if t in i["tags"]), key=lambda n: (ORDER.index(n) if n in ORDER else 99, n.lower()))
    no_py = [i["id"] for i in act if "python" not in i["tags"] and "pypi-mirror" not in i["tags"]]
    py_note = (f"{D['python']} of {g['public_active']} active public repos contain Python files; the other "
               f"{D['pypi_mirror']} are README-only PyPI mirror stubs" + (f", plus {', '.join(no_py)}" if no_py else ""))
    when = et(g["fetched_at"])
    rows = {
        "All public, active": (g["public_active"], None),
        "Python": (D["python"], py_note),
        "Rust": (D["rust"], tag("rust")),
        "COFFEE": (D["coffee"], tag("coffee")),
        "Material and physical science": (D["material_science"], tag("material-science")),
        "LEAN": (D["lean"], tag("lean-project")),
        "Audit and verification": (D["audit"], None),
        "PyPI mirror stubs": (D["pypi_mirror"], None),
    }
    lean_label = f"Lean 4 ({D['lean']}) · with mathlib ({D['mathlib']})"
    changed = []

    # ---------- index.html ----------
    p = ROOT / "index.html"; s0 = s = p.read_text(encoding="utf-8")
    td = r'(<td style="[^"]*">)'
    def html_links(names, style):
        return " · ".join(f'<a href="{GH}{n}" style="{style}">{n}</a>{NOTE.get(n, "")}' for n in names)
    m = re.search(r'<a href="https://github.com/szl-holdings/[^"]+" style="([^"]*)"', s); lstyle = m.group(1)
    for label, (num, extra) in rows.items():
        lab = r"Lean 4 \(\d+\) · with mathlib \(\d+\)" if label == "LEAN" else re.escape(label)
        rx = re.compile(td + "(" + lab + r")</td>" + td + r"(\d+)</td>" + td + r"(.*?)</td></tr>")
        mm = rx.search(s)
        if not mm:
            if label == "PyPI mirror stubs":
                audit = re.compile(td + r"Audit and verification</td>.*?</tr>").search(s)
                c1, c2, c3 = re.findall(r'<td style="[^"]*">', audit.group(0))[:3]
                new = (f'\n<tr>{c1}PyPI mirror stubs</td>{c2}{num}</td>{c3}README-only repos that point at a PyPI project; the package itself lives at '
                       f'<a href="https://pypi.org/org/szl-holdings/" style="{lstyle}">pypi.org/org/szl-holdings</a></td></tr>')
                s = s[:audit.end()] + new + s[audit.end():]
                continue
            sys.exit(f"index.html: row {label} not found")
        cell3 = mm.group(6)
        if label == "Python": cell3 = py_note + ". Start: " + html_links(PY_START, lstyle)
        elif isinstance(extra, list): cell3 = html_links(extra, lstyle)
        lbl = lean_label if label == "LEAN" else mm.group(2)
        s = s[:mm.start()] + mm.group(1) + lbl + "</td>" + mm.group(3) + str(num) + "</td>" + mm.group(5) + cell3 + "</td></tr>" + s[mm.end():]
    s = re.sub(r"\((\d+) more archived\)", f"({g['public_archived']} more archived)", s)
    s = re.sub(r"Counts from the GitHub API, [^.]*?(?:AM|PM) E[SD]?T\.", f"Counts from the GitHub API, {when}.", s)
    if s != s0: changed.append("index.html")
    if not check: p.write_text(s, encoding="utf-8")

    # ---------- README.md (keeps its line endings) ----------
    p = ROOT / "README.md"; raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.split(nl); out = []
    md_links = lambda names: " · ".join(f"[{n}]({GH}{n}){NOTE.get(n, '')}" for n in names)
    for ln in lines:
        mm = re.match(r"\| (.+?) \| (\d+) \| (.*) \|$", ln)
        if mm:
            label = mm.group(1); cell3 = mm.group(3); key = "LEAN" if label.startswith("Lean 4 (") else label
            if key in rows:
                num, extra = rows[key]
                if key == "Python": cell3 = py_note + ". Start: " + md_links(PY_START)
                elif isinstance(extra, list): cell3 = md_links(extra)
                label = lean_label.replace(" · ", ", ") if key == "LEAN" else label
                ln = f"| {label} | {num} | {cell3} |"
                out.append(ln)
                if key == "Audit and verification" and not any(l.startswith("| PyPI mirror stubs |") for l in lines):
                    out.append(f"| PyPI mirror stubs | {D['pypi_mirror']} | README-only repos that point at a PyPI project; packages at [pypi.org/org/szl-holdings](https://pypi.org/org/szl-holdings/) |")
                continue
        out.append(ln)
    s = nl.join(out)
    s = re.sub(r"\((\d+) more archived\)", f"({g['public_archived']} more archived)", s)
    s = re.sub(r"Counts from the GitHub API, [^.]*?(?:AM|PM) E[SD]?T\.", f"Counts from the GitHub API, {when}.", s)
    if s != raw: changed.append("README.md")
    if not check: p.write_bytes(s.encode("utf-8"))
    print("changed:" if changed else "unchanged", " ".join(changed))
    if check and changed: sys.exit(1)

if __name__ == "__main__":
    main()
