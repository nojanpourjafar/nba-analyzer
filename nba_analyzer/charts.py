"""Small SVG line charts with a hover readout, shared by the live site's pages.

line_chart() returns a self-contained block (the SVG, its data and a tooltip); include CHART_JS
once per page to make every such block interactive. Colours come from the page's CSS variables.
"""

from __future__ import annotations

import json
from html import escape

CHART_JS = """
document.querySelectorAll("[data-chart]").forEach((wrap) => {
  const data = JSON.parse(wrap.querySelector("script").textContent);
  const svg = wrap.querySelector("svg"), tip = wrap.querySelector(".tip"), line = wrap.querySelector(".cross");
  if (!data.x.length) return;
  svg.addEventListener("pointermove", (evt) => {
    const box = svg.getBoundingClientRect();
    const sx = (evt.clientX - box.left) * (data.width / box.width);
    let i = 0;
    data.x.forEach((x, j) => { if (Math.abs(x - sx) < Math.abs(data.x[i] - sx)) i = j; });
    line.setAttribute("x1", data.x[i]); line.setAttribute("x2", data.x[i]); line.style.display = "";
    tip.replaceChildren();
    const head = document.createElement("div"); head.textContent = data.label[i]; tip.append(head);
    data.series.forEach((sr) => {
      const row = document.createElement("div");
      const key = document.createElement("span"); key.className = "key"; key.style.background = sr.color;
      const v = document.createElement("b"); v.textContent = sr.text[i];
      row.append(key, v, document.createTextNode(" " + sr.name)); tip.append(row);
    });
    tip.style.display = "block";
    tip.style.left = Math.min(data.x[i] * box.width / data.width + 12, box.width - tip.offsetWidth) + "px";
    tip.style.top = "8px";
  });
  svg.addEventListener("pointerleave", () => { tip.style.display = "none"; line.style.display = "none"; });
});
"""


def line_chart(series: list[dict], labels: list[str], lo: float, hi: float, ticks: list[float], tick_text,
                ref: tuple[float, str] | None, aria: str, width: int = 760, height: int = 240) -> str:  # fmt: skip
    """An SVG line chart (one or more series: name, values, color, text) with a hover readout.

    Returns the chart wrapped with its data, for CHART_JS. ref draws a labelled reference line.
    """
    left, right, top, bottom = 48, 20, 12, 28
    n = len(labels)
    xs = [left + i / max(n - 1, 1) * (width - left - right) for i in range(n)]

    def sy(v):
        return top + (1 - (v - lo) / (hi - lo)) * (height - top - bottom)

    parts = [
        f'<line x1="{left}" x2="{width - right}" y1="{sy(t):.1f}" y2="{sy(t):.1f}" stroke="var(--grid)"/>'
        f'<text x="{left - 8}" y="{sy(t) + 4:.1f}" text-anchor="end">{tick_text(t)}</text>'
        for t in ticks
    ]
    if ref is not None:
        parts.append(
            f'<line x1="{left}" x2="{width - right}" y1="{sy(ref[0]):.1f}" y2="{sy(ref[0]):.1f}" stroke="var(--axis)"/>'
            f'<text x="{left + 6}" y="{sy(ref[0]) - 6:.1f}">{escape(ref[1])}</text>'
        )
    for sr in series:
        pts = " ".join(f"{x:.1f},{sy(v):.1f}" for x, v in zip(xs, sr["values"], strict=True))
        parts.append(
            f'<polyline points="{pts}" fill="none" stroke="{sr["color"]}" stroke-width="2" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
            f'<circle cx="{xs[-1]:.1f}" cy="{sy(sr["values"][-1]):.1f}" r="4" fill="{sr["color"]}" '
            'stroke="var(--surface-1)" stroke-width="2"/>'
        )
    parts.append(
        f'<text x="{left}" y="{height - 6}">{escape(labels[0].split(":")[0])}</text>'
        f'<text x="{width - right}" y="{height - 6}" text-anchor="end">{escape(labels[-1].split(":")[0])}</text>'
        f'<line class="cross" x1="0" x2="0" y1="{top}" y2="{height - bottom}" stroke="var(--axis)" style="display:none"/>'
    )
    data = {
        "width": width,
        "x": [round(x, 1) for x in xs],
        "label": labels,
        "series": [{"name": sr["name"], "color": sr["color"], "text": sr["text"]} for sr in series],
    }
    payload = json.dumps(data).replace("<", "\\u003c")
    head = "".join(f"<th class='num'>{escape(sr['name'])}</th>" for sr in series)
    rows = "".join(
        f"<tr><td>{escape(label)}</td>"
        + "".join(f"<td class='num'>{escape(sr['text'][i])}</td>" for sr in series)
        + "</tr>"
        for i, label in enumerate(labels)
    )
    table = (
        "<details><summary>Show the chart as a table</summary><div class='scroll'><table>"
        f"<tr><th></th>{head}</tr>{rows}</table></div></details>"
    )
    return (
        f'<div class="chart" data-chart><svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(aria)}">'
        f'{"".join(parts)}</svg><div class="tip"></div><script type="application/json">{payload}</script></div>'
        + table
    )
