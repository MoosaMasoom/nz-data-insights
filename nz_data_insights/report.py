"""Markdown insights report, generated from live pipeline numbers."""
from __future__ import annotations

from .dashboard import money, num


def _md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def render_insights(data: dict, clean_stats: dict | None = None) -> str:
    s = data["summary"]
    by_region = data["by_region"]
    by_role = data["by_role"]
    trend = data["trend"]
    top_region = by_region[0] if by_region else None
    best_paid_region = max(by_region, key=lambda r: r["median_salary"] or 0, default=None)
    top_role = by_role[0] if by_role else None
    best_paid_role = max(by_role, key=lambda r: r["median_salary"] or 0, default=None)
    most_competitive = max(by_role, key=lambda r: r["avg_applicants"] or 0, default=None)
    best_response = max(by_role, key=lambda r: r["response_rate_pct"] or 0, default=None)
    peak_month = max(trend, key=lambda r: r["postings"], default=None)
    first, last = (trend[0], trend[-1]) if trend else (None, None)
    hybrid = next((w for w in data["work_mode"] if w["work_mode"] == "Hybrid"), None)
    remote = next((w for w in data["work_mode"] if w["work_mode"] == "Remote"), None)

    stats = clean_stats or {}
    if not stats and data.get("last_run"):
        run = data["last_run"]
        stats = {"raw_count": run["raw_count"], "cleaned_count": run["cleaned_count"],
                 "dropped_invalid": run["dropped_invalid"],
                 "duplicates_removed": run["duplicates_removed"]}

    findings = []
    if top_region:
        findings.append(
            f"- **Demand concentrates in {top_region['grp']}**: "
            f"{num(top_region['postings'])} postings "
            f"({num(top_region['share_pct'], '%')} of the sample), ahead of "
            f"{by_region[1]['grp']} ({num(by_region[1]['postings'])})."
            if len(by_region) > 1 else
            f"- **{top_region['grp']}** accounts for {num(top_region['postings'])} postings.")
    if best_paid_region:
        findings.append(
            f"- **Highest median salary by region: {best_paid_region['grp']}** at "
            f"{money(best_paid_region['median_salary'])} "
            f"(average {money(best_paid_region['avg_salary'])}).")
    if top_role and best_paid_role:
        findings.append(
            f"- **Most advertised role family: {top_role['grp']}** "
            f"({num(top_role['postings'])} postings, median "
            f"{money(top_role['median_salary'])}); the best-paid family is "
            f"**{best_paid_role['grp']}** (median {money(best_paid_role['median_salary'])}).")
    if most_competitive:
        findings.append(
            f"- **Most competitive applications: {most_competitive['grp']}**, averaging "
            f"{num(most_competitive['avg_applicants'])} applicants per posting.")
    if best_response:
        findings.append(
            f"- **Best employer response rate: {best_response['grp']}** at "
            f"{num(best_response['response_rate_pct'], '%')} of applicants receiving a "
            f"response, vs {num(s['response_rate_pct'], '%')} overall "
            f"({num(s['total_responses'])} responses to {num(s['total_applicants'])} "
            f"applications).")
    if peak_month and first and last:
        findings.append(
            f"- **Demand peaked in {peak_month['posted_month']}** with "
            f"{num(peak_month['postings'])} postings; the sample runs from "
            f"{num(first['postings'])} postings in {first['posted_month']} to "
            f"{num(last['postings'])} in {last['posted_month']}.")
    if hybrid:
        extra = (f", with a further {num(remote['share_pct'], '%')} fully remote"
                 if remote else "")
        findings.append(
            f"- **Hybrid is the default work mode** at {num(hybrid['share_pct'], '%')} "
            f"of postings{extra}.")

    region_rows = [[r["grp"], num(r["postings"]), num(r["share_pct"], "%"),
                    money(r["median_salary"]), money(r["avg_salary"]),
                    num(r["avg_applicants"]), num(r["response_rate_pct"], "%")]
                   for r in by_region]
    role_rows = [[r["grp"], num(r["postings"]), num(r["share_pct"], "%"),
                  money(r["median_salary"]), money(r["avg_salary"]),
                  num(r["avg_applicants"]), num(r["response_rate_pct"], "%")]
                 for r in by_role]
    trend_rows = [[r["posted_month"], num(r["postings"]),
                   "—" if r["mom_change"] is None else f"{r['mom_change']:+d}",
                   money(r["avg_salary"]), num(r["avg_applicants"]),
                   num(r["response_rate_pct"], "%")] for r in trend]
    band_rows = [[b["band"], num(b["postings"])] for b in data["salary_bands"]]

    cleaning_line = ""
    if stats:
        cleaning_line = (
            f"The pipeline read {num(stats.get('raw_count'))} raw rows, removed "
            f"{num(stats.get('duplicates_removed'))} duplicates and "
            f"{num(stats.get('dropped_invalid'))} invalid rows, and loaded "
            f"{num(stats.get('cleaned_count'))} cleaned postings. "
        )
        if stats.get("null_salary") is not None:
            cleaning_line += (
                f"{num(stats['null_salary'])} postings did not disclose a salary and "
                f"{num(stats.get('null_applicants'))} did not disclose applicant "
                f"counts; those postings count toward demand but are excluded from "
                f"salary/response analytics. ")

    return f"""# NZ Data Insights — insights report

> **Fictional sample data.** Every company, posting and number in this report
> was generated for demonstration (`data/sample_jobs.csv`, deterministic seed).
> Nothing here describes the real New Zealand job market; the point is the
> pipeline that produced it.

## Headline numbers

- **{num(s['postings'])} postings** from {num(s['companies'])} (fictional)
  companies across {num(s['regions'])} regions and {num(s['role_families'])}
  role families, {s['first_month']} to {s['last_month']}.
- **Average advertised salary {money(s['avg_salary'])}** across the
  {num(s['salaries_disclosed'])} postings that disclosed one.
- **{num(s['avg_applicants'])} applicants per posting** on average;
  employers responded to **{num(s['response_rate_pct'], '%')}** of applications.

## Key findings

{chr(10).join(findings)}

## By region

{_md_table(["Region", "Postings", "Share", "Median salary", "Avg salary",
            "Avg applicants", "Response rate"], region_rows)}

## By role family

{_md_table(["Role family", "Postings", "Share", "Median salary", "Avg salary",
            "Avg applicants", "Response rate"], role_rows)}

## Demand trend by month

{_md_table(["Month", "Postings", "MoM change", "Avg salary", "Avg applicants",
            "Response rate"], trend_rows)}

## Salary bands (disclosed salaries only)

{_md_table(["Band", "Postings"], band_rows)}

## Method

{cleaning_line}Salaries were parsed from mixed formats (`$85,000`, `NZ$95k`,
`$80k-$95k` ranges taken at midpoint, `$45/hr` annualised at 2,080 hours) and
regions/roles normalised from aliases (`AKL`, `Hamilton/Waikato`, `Help Desk`)
to canonical values before loading into SQLite. Medians are computed in SQL
with `ROW_NUMBER()`/`COUNT()` window functions (SQLite has no `MEDIAN`
aggregate); month-on-month change uses `LAG()`; response rate is total
employer responses divided by total applicants.

## Limitations

- The dataset is invented, small (~200 postings) and unweighted, so no
  finding generalises to the real market.
- Advertised salary is not paid salary; ranges are reduced to midpoints and
  hourly rates assume a 40-hour week.
- Applicant/response counts are taken at face value; a real source would
  need definitions (unique applicants? automated replies?) before the
  response rate meant anything.
- Region is the advertised location, not where the work is done; remote
  postings are grouped as "Remote - NZ".

*Generated by `python -m nz_data_insights run`. See `docs/dashboard.html` for
the chart view.*
"""
