"""Self-contained HTML dashboard with inline SVG charts (no external assets)."""
from __future__ import annotations

import html

_ACCENT = "#0f766e"
_ACCENT2 = "#2563eb"


def money(value) -> str:
    return "—" if value is None else f"${value:,.0f}"


def num(value, suffix: str = "") -> str:
    return "—" if value is None else f"{value:,}{suffix}"


def bar_chart(rows: list[dict], label_key: str, value_key: str,
              colour: str = _ACCENT, money_values: bool = False,
              width: int = 720, row_h: int = 30) -> str:
    """Horizontal SVG bar chart; labels/values are HTML-escaped."""
    rows = [r for r in rows if r.get(value_key) is not None]
    if not rows:
        return "<p>No data.</p>"
    label_w, value_w = 170, 90
    plot_w = width - label_w - value_w
    peak = max(r[value_key] for r in rows) or 1
    height = row_h * len(rows) + 8
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
             f'aria-label="Bar chart of {html.escape(value_key)} by '
             f'{html.escape(label_key)}">']
    for i, row in enumerate(rows):
        y = i * row_h + 4
        bar_w = max(2, plot_w * row[value_key] / peak)
        label = html.escape(str(row[label_key]))
        value = money(row[value_key]) if money_values else num(row[value_key])
        parts.append(
            f'<text x="{label_w - 8}" y="{y + 16}" text-anchor="end" '
            f'class="lbl">{label}</text>'
            f'<rect x="{label_w}" y="{y + 3}" width="{bar_w:.1f}" '
            f'height="{row_h - 10}" rx="3" fill="{colour}"/>'
            f'<text x="{label_w + bar_w + 8:.1f}" y="{y + 16}" '
            f'class="val">{value}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def column_chart(rows: list[dict], label_key: str, value_key: str,
                 colour: str = _ACCENT2, width: int = 720,
                 height: int = 240) -> str:
    """Vertical SVG column chart for the monthly demand trend."""
    if not rows:
        return "<p>No data.</p>"
    pad_l, pad_b, pad_t = 36, 34, 22
    plot_w, plot_h = width - pad_l - 10, height - pad_b - pad_t
    peak = max(r[value_key] for r in rows) or 1
    slot = plot_w / len(rows)
    bar_w = min(44, slot * 0.62)
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img" '
             f'aria-label="Column chart of {html.escape(value_key)} by '
             f'{html.escape(label_key)}">',
             f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{width - 10}" '
             f'y2="{pad_t + plot_h}" stroke="#cbd5e1"/>']
    for i, row in enumerate(rows):
        value = row[value_key]
        bar_h = plot_h * value / peak
        x = pad_l + i * slot + (slot - bar_w) / 2
        y = pad_t + plot_h - bar_h
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" '
            f'height="{bar_h:.1f}" rx="3" fill="{colour}"/>'
            f'<text x="{x + bar_w / 2:.1f}" y="{y - 5:.1f}" '
            f'text-anchor="middle" class="val">{value}</text>'
            f'<text x="{x + bar_w / 2:.1f}" y="{height - 12}" '
            f'text-anchor="middle" class="lbl">'
            f'{html.escape(str(row[label_key])[2:])}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    body = "\n".join(
        "<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render_dashboard(data: dict) -> str:
    s = data["summary"]
    run = data.get("last_run") or {}
    by_region_sorted = sorted(data["by_region"],
                              key=lambda r: r["median_salary"] or 0, reverse=True)
    kpis = [
        ("Postings analysed", num(s["postings"])),
        ("Regions / role families", f"{s['regions']} / {s['role_families']}"),
        ("Average salary", money(s["avg_salary"])),
        ("Avg applicants / posting", num(s["avg_applicants"])),
        ("Employer response rate", num(s["response_rate_pct"], "%")),
        ("Period", f"{s['first_month']} → {s['last_month']}"),
    ]
    kpi_html = "\n".join(
        f'<div class="kpi"><div class="kpi-label">{html.escape(k)}</div>'
        f'<div class="kpi-value">{html.escape(str(v))}</div></div>'
        for k, v in kpis
    )
    region_rows = [[
        html.escape(r["grp"]), num(r["postings"]), num(r["share_pct"], "%"),
        money(r["median_salary"]), money(r["avg_salary"]),
        num(r["avg_applicants"]), num(r["response_rate_pct"], "%"),
    ] for r in data["by_region"]]
    role_rows = [[
        html.escape(r["grp"]), num(r["postings"]), num(r["share_pct"], "%"),
        money(r["median_salary"]), money(r["avg_salary"]),
        num(r["avg_applicants"]), num(r["response_rate_pct"], "%"),
    ] for r in data["by_role"]]
    trend_rows = [[
        html.escape(r["posted_month"]), num(r["postings"]),
        ("—" if r["mom_change"] is None else f"{r['mom_change']:+d}"),
        money(r["avg_salary"]), num(r["avg_applicants"]),
        num(r["response_rate_pct"], "%"),
    ] for r in data["trend"]]

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NZ Data Insights — fictional job-market dashboard</title>
<style>
  body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
         margin: 0; background: #f8fafc; color: #0f172a; }}
  main {{ max-width: 860px; margin: 0 auto; padding: 28px 20px 48px; }}
  h1 {{ font-size: 1.7rem; margin: 0 0 4px; }}
  h2 {{ font-size: 1.15rem; margin: 34px 0 10px; }}
  .sub {{ color: #475569; margin: 0 0 18px; }}
  .notice {{ background: #fef9c3; border: 1px solid #facc15; border-radius: 8px;
             padding: 10px 14px; font-size: .92rem; }}
  .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
           gap: 12px; margin: 20px 0 6px; }}
  .kpi {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px;
          padding: 14px; }}
  .kpi-label {{ font-size: .78rem; text-transform: uppercase;
                letter-spacing: .04em; color: #64748b; }}
  .kpi-value {{ font-size: 1.35rem; font-weight: 650; margin-top: 4px; }}
  .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px;
           padding: 16px; overflow-x: auto; }}
  table {{ border-collapse: collapse; width: 100%; font-size: .93rem; }}
  th, td {{ text-align: right; padding: 7px 10px;
            border-bottom: 1px solid #e2e8f0; white-space: nowrap; }}
  th:first-child, td:first-child {{ text-align: left; }}
  th {{ color: #475569; font-weight: 600; }}
  svg text.lbl {{ font-size: 13px; fill: #334155; }}
  svg text.val {{ font-size: 13px; font-weight: 600; fill: #0f172a; }}
  footer {{ color: #64748b; font-size: .85rem; margin-top: 36px; }}
</style>
</head>
<body>
<main>
  <h1>NZ Data Insights</h1>
  <p class="sub">Job-market ETL + SQL analytics demo — Python stdlib &amp; SQLite.</p>
  <p class="notice"><strong>Fictional sample data.</strong> Every company,
  posting and number on this page was generated for demonstration; it does not
  describe the real New Zealand job market.</p>

  <div class="kpis">{kpi_html}</div>

  <h2>Median salary by region (NZD)</h2>
  <div class="card">{bar_chart(by_region_sorted, "grp", "median_salary", money_values=True)}</div>

  <h2>Postings by role family</h2>
  <div class="card">{bar_chart(data["by_role"], "grp", "postings", colour=_ACCENT2)}</div>

  <h2>Demand trend — postings per month</h2>
  <div class="card">{column_chart(data["trend"], "posted_month", "postings")}</div>

  <h2>Salary bands (disclosed salaries)</h2>
  <div class="card">{bar_chart(data["salary_bands"], "band", "postings")}</div>

  <h2>By region</h2>
  <div class="card">{_table(
      ["Region", "Postings", "Share", "Median salary", "Avg salary",
       "Avg applicants", "Response rate"], region_rows)}</div>

  <h2>By role family</h2>
  <div class="card">{_table(
      ["Role family", "Postings", "Share", "Median salary", "Avg salary",
       "Avg applicants", "Response rate"], role_rows)}</div>

  <h2>Monthly trend</h2>
  <div class="card">{_table(
      ["Month", "Postings", "MoM change", "Avg salary", "Avg applicants",
       "Response rate"], trend_rows)}</div>

  <footer>Generated by <code>python -m nz_data_insights run</code> from
  {num(run.get("cleaned_count"))} cleaned postings
  ({num(run.get("raw_count"))} raw rows; {num(run.get("duplicates_removed"))}
  duplicates and {num(run.get("dropped_invalid"))} invalid rows removed).
  Medians computed in SQL with window functions.</footer>
</main>
</body>
</html>
"""
