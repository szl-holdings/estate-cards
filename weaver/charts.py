"""SZL estate card-weaver: SVG chart primitives (stdlib only).

Palette: KANCHAY v1.1.1 + logo palette (space navy, coral, silver linework).
Every chart is deterministic: same data in, same bytes out (hash-receiptable).
"""
import html
import math

INK = "#030F29"
CORAL = "#DF735F"
SILVER_HI = "#E9EEF6"
SILVER_MID = "#9AA7BD"
SILVER_LO = "#5C6B86"
GRID = "#9AA7BD"
YAWAR = "#c0392b"
YUYAY = "#168f89"
HATUN = "#cda64a"
PAPER = "#ffffff"
SERIES = [CORAL, YUYAY, HATUN, SILVER_LO, YAWAR]
FONT = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"


def _esc(s):
    return html.escape(str(s), quote=True)


def _txt(x, y, s, size=11, fill=SILVER_LO, anchor="start", weight=400):
    return ('<text x="%s" y="%s" font-family="%s" font-size="%s" fill="%s" '
            'text-anchor="%s" font-weight="%s">%s</text>' %
            (round(x, 1), round(y, 1), FONT, size, fill, anchor, weight, _esc(s)))


def _num(v):
    try:
        if v is None:
            return "-"
        f = float(v)
        if f == int(f) and abs(f) < 1e6:
            return "{:,}".format(int(f))
        return ("%.4f" % f).rstrip("0").rstrip(".")
    except Exception:
        return str(v)


def _capture_line(source, captured_at):
    """A source and capture time the caller already holds. Never invents a status label."""
    parts = []
    if isinstance(source, str) and source:
        parts.append(source)
    if isinstance(captured_at, str) and captured_at:
        parts.append("captured " + captured_at)
    return " · ".join(parts)


def _svg_start(w, h, title, desc, fallback):
    """Open an SVG whose ink sits on an explicit paper rect, so a dark page cannot hide it."""
    name = _esc(title or fallback)
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
            'role="img" aria-label="%s"><title>%s</title><desc>%s</desc>'
            '<rect x="0" y="0" width="%d" height="%d" fill="%s"/>' %
            (w, h, w, h, name, name, _esc(desc), w, h, PAPER))


def _empty(w, h, title, note=""):
    note = note or ""
    svg_h = h + (22 if note else 0)
    out = [_svg_start(w, svg_h, title, "No admissible data.", "Chart")]
    if title:
        out.append(_txt(10, 18, title, 13, INK, "start", 600))
    out.append(_txt(w / 2, h / 2, "no admissible data - UNKNOWN", 11, INK, "middle"))
    if note:
        out.append(_txt(10, svg_h - 8, note, 11, INK))
    out.append("</svg>")
    return "".join(out)


def line_chart(series, width=720, height=280, x_labels=None, y_fmt=None,
               title=None, legend=None, fill_area=False, source=None, captured_at=None):
    """series: list of dicts {name, points:[(x,y), ...]} on a shared numeric x scale."""
    w, h = width, height
    ml, mr, mt, mb = 58, 16, 30, 34
    note = _capture_line(source, captured_at)
    pts_all = [p for s_ in series for p in s_.get("points", [])]
    if not pts_all:
        return _empty(w, h, title, note)
    xs = [p[0] for p in pts_all]
    ys = [p[1] for p in pts_all]
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    if ymax == ymin:
        ymax = ymin + 1.0
    def X(x): return ml + (x - xmin) / ((xmax - xmin) or 1.0) * (w - ml - mr)
    def Y(y): return mt + (1 - (y - ymin) / (ymax - ymin)) * (h - mt - mb)
    desc = "; ".join(
        "%s (%d points)" % (s_.get("name") or "series", len(s_.get("points") or [])) for s_ in series)
    svg_h = h + (18 if note else 0)
    parts = [_svg_start(w, svg_h, title, desc or "Line chart", "Line chart")]
    if title:
        parts.append(_txt(ml, 16, title, 13, INK, "start", 600))
    for i in range(5):
        yv = ymin + (ymax - ymin) * i / 4.0
        yy = Y(yv)
        parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s" stroke-width="1" stroke-opacity="0.45" stroke-dasharray="2 3"/>' % (ml, yy, w - mr, yy, GRID))
        parts.append(_txt(ml - 6, yy + 3.5, (y_fmt or _num)(yv), 10, SILVER_LO, "end"))
    for i, s_ in enumerate(series):
        col = SERIES[i % len(SERIES)]
        pts = s_["points"]
        if fill_area:
            base = Y(ymin)
            parts.append('<polygon points="%s %.1f,%.1f %.1f,%.1f %.1f" fill="%s" fill-opacity="0.08"/>' %
                         (" ".join("%.1f,%.1f" % (X(p[0]), Y(p[1])) for p in pts),
                          X(pts[-1][0]), base, X(pts[0][0]), base, col))
        parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2.25" stroke-linejoin="round" stroke-linecap="round"/>' %
                     (" ".join("%.1f,%.1f" % (X(p[0]), Y(p[1])) for p in pts), col))
        parts.append('<circle cx="%.1f" cy="%.1f" r="3" fill="%s"/>' % (X(pts[0][0]), Y(pts[0][1]), col))
        parts.append('<circle cx="%.1f" cy="%.1f" r="3" fill="%s"/>' % (X(pts[-1][0]), Y(pts[-1][1]), col))
    if legend:
        lx = ml
        for i, name in enumerate(legend):
            col = SERIES[i % len(SERIES)]
            parts.append('<rect x="%.1f" y="%.1f" width="10" height="10" rx="2" fill="%s"/>' % (lx, h - 12, col))
            parts.append(_txt(lx + 14, h - 3.5, name, 10, SILVER_LO))
            lx += 30 + 7.0 * len(str(name))
    if x_labels:
        for xv, lab in x_labels:
            parts.append(_txt(X(xv), h - mb + 14, lab, 10, SILVER_LO, "middle"))
    if note:
        parts.append(_txt(ml, svg_h - 6, note, 11, INK))
    parts.append("</svg>")
    return "".join(parts)


def donut(parts_, size=170, hole=0.62, title=None, legend=True, source=None, captured_at=None):
    """parts_: [(label, value, color?)]"""
    note = _capture_line(source, captured_at)
    w = size + (250 if legend else 0)
    h = max(size, 26 + 22 * len(parts_))
    if not parts_:
        return _empty(w, h, title, note)
    if any(not math.isfinite(v) or v < 0 for _, v, *_ in parts_):
        raise ValueError("donut values must be finite and nonnegative")
    total = sum(v for _, v, *_ in parts_)
    single_sector = sum(v > 0 for _, v, *_ in parts_) == 1
    cx, cy, r = size / 2, h / 2, min(size, h) / 2 - 8
    svg_h = h + (20 if note else 0)
    desc = "; ".join("%s: %s" % (item[0], _num(item[1])) for item in parts_)
    out = [_svg_start(w, svg_h, title, desc or "Donut chart", "Donut chart")]
    if title:
        out.append(_txt(10, 16, title, 13, INK, "start", 600))
        cy = cy + 8
    a0 = -90.0
    inner = r * hole
    for i, item in enumerate(parts_):
        label, value = item[0], item[1]
        col = item[2] if len(item) > 2 and item[2] else SERIES[i % len(SERIES)]
        if value == 0:
            continue
        if single_sector:
            # An SVG arc whose endpoints coincide does not draw a full circle.
            out.append('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="none" '
                       'stroke="%s" stroke-width="%.2f"/>' %
                       (cx, cy, (r + inner) / 2, col, r - inner))
            continue
        frac = value / total
        a1 = a0 + frac * 360.0
        large = 1 if (a1 - a0) > 180 else 0
        x0, y0 = cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0))
        x1, y1 = cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1))
        xi0, yi0 = cx + inner * math.cos(math.radians(a0)), cy + inner * math.sin(math.radians(a0))
        xi1, yi1 = cx + inner * math.cos(math.radians(a1)), cy + inner * math.sin(math.radians(a1))
        out.append('<path d="M %.2f %.2f A %.2f %.2f 0 %d 1 %.2f %.2f L %.2f %.2f A %.2f %.2f 0 %d 0 %.2f %.2f Z" fill="%s" stroke="%s" stroke-width="2"/>' %
                   (x0, y0, r, r, large, x1, y1, xi1, yi1, inner, inner, 0, xi0, yi0, col, PAPER))
        a0 = a1
    out.append(_txt(cx, cy + 5, _num(total), 20, INK, "middle", 700))
    if legend:
        for i, item in enumerate(parts_):
            col = item[2] if len(item) > 2 and item[2] else SERIES[i % len(SERIES)]
            ly = 26 + i * 22
            out.append('<rect x="%d" y="%d" width="11" height="11" rx="2" fill="%s"/>' % (size + 12, ly - 11, col))
            out.append(_txt(size + 30, ly, "%s: %s" % (item[0], _num(item[1])), 11, SILVER_LO))
    if note:
        out.append(_txt(10, svg_h - 6, note, 11, INK))
    out.append("</svg>")
    return "".join(out)


def hbar(items, width=720, row_h=30, title=None, source=None, captured_at=None):
    """Render nonnegative quantities on a common zero-based scale.

    Category names are the direct labels. A zero baseline and end tick are the axis.
    Color is only a series swatch, so there is no second legend. source and
    captured_at are printed only when the caller supplies them.
    """
    note = _capture_line(source, captured_at)
    if not items:
        return _empty(width, 72, title or "Horizontal bar chart", note)
    if any(isinstance(value, bool) or not math.isfinite(value) or value < 0 for _, value, *_ in items):
        raise ValueError("bar values must be finite and nonnegative")
    label_length = max(len(str(item[0])) for item in items)
    lab_w = min(max(210, 16 + 7 * label_length), width * 0.46)
    plot_w = max(0, width - lab_w - min(110, width * 0.16))
    vmax = max(value for _, value, *_ in items)
    axis_y = 30 + row_h * len(items) + 4
    h = axis_y + (36 if note else 18)
    description = "; ".join("%s: %s" % (label, _num(value)) for label, value, *_ in items)
    if note:
        description = description + ". " + note
    out = [_svg_start(width, h, title, description, "Horizontal bar chart")]
    if title:
        out.append(_txt(12, 18, title, 13, INK, "start", 600))
    out.append('<line x1="%.1f" y1="28" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>' %
               (lab_w, lab_w, axis_y, SILVER_LO))
    for i, item in enumerate(items):
        label, value = item[:2]
        color = item[2] if len(item) > 2 and item[2] else SERIES[i % len(SERIES)]
        y = 30 + i * row_h
        bar_width = value / vmax * plot_w if vmax else 0
        out.append(_txt(8, y + row_h / 2 + 4, label, 11.5, INK, "start", 500))
        out.append('<rect x="%.1f" y="%.1f" width="%.12g" height="%.1f" rx="4" fill="%s" '
                   'fill-opacity="0.88"/>' %
                   (lab_w, y + 6, bar_width, row_h - 14, _esc(color)))
        out.append(_txt(lab_w + bar_width + 8, y + row_h / 2 + 4, _num(value), 10.5, INK))
    out.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>' %
               (lab_w, axis_y, lab_w + plot_w, axis_y, SILVER_LO))
    out.append(_txt(lab_w, axis_y + 12, "0", 10, INK, "start"))
    out.append(_txt(lab_w + plot_w, axis_y + 12, _num(vmax), 10, INK, "end"))
    if note:
        out.append(_txt(12, h - 8, note, 11, INK))
    out.append("</svg>")
    return "".join(out)


def sparkline(points, width=160, height=36, color=CORAL):
    if not points:
        return ''
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    if ymax == ymin:
        ymax = ymin + 1
    def X(x): return 2 + (x - xmin) / ((xmax - xmin) or 1) * (width - 4)
    def Y(y): return 3 + (1 - (y - ymin) / (ymax - ymin)) * (height - 6)
    poly = " ".join("%.1f,%.1f" % (X(p[0]), Y(p[1])) for p in points)
    return (_svg_start(width, height, None, "Sparkline", "Sparkline") +
            '<polyline points="%s" fill="none" stroke="%s" stroke-width="1.8" stroke-linecap="round"/></svg>'
            % (poly, color))
