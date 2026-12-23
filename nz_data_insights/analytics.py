"""SQL analytics over the cleaned jobs table.

SQLite has no MEDIAN aggregate, so medians are computed properly in SQL with
window functions: rank salaries within each group, then average the middle
one (odd count) or two (even count) values. Month-on-month change uses
LAG(). Response rate is total employer responses / total applicants.
"""
from __future__ import annotations

import sqlite3

SUMMARY_SQL = """
SELECT
    COUNT(*)                                   AS postings,
    COUNT(DISTINCT company)                    AS companies,
    COUNT(DISTINCT region)                     AS regions,
    COUNT(DISTINCT role_family)                AS role_families,
    MIN(posted_month)                          AS first_month,
    MAX(posted_month)                          AS last_month,
    ROUND(AVG(salary_nzd))                     AS avg_salary,
    COUNT(salary_nzd)                          AS salaries_disclosed,
    ROUND(AVG(applicants), 1)                  AS avg_applicants,
    SUM(applicants)                            AS total_applicants,
    SUM(employer_responses)                    AS total_responses,
    ROUND(100.0 * SUM(employer_responses) / NULLIF(SUM(applicants), 0), 1)
                                               AS response_rate_pct
FROM jobs
"""

# Median + aggregates grouped by an allow-listed column ({group} is never
# user input; see _grouped()).
_GROUPED_SQL = """
WITH ranked AS (
    SELECT {group} AS grp, salary_nzd,
           ROW_NUMBER() OVER (PARTITION BY {group} ORDER BY salary_nzd) AS rn,
           COUNT(*)     OVER (PARTITION BY {group})                     AS n
    FROM jobs
    WHERE salary_nzd IS NOT NULL
),
medians AS (
    SELECT grp, AVG(salary_nzd) AS median_salary
    FROM ranked
    WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
    GROUP BY grp
)
SELECT
    j.{group}                                            AS grp,
    COUNT(*)                                             AS postings,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM jobs), 1) AS share_pct,
    ROUND(m.median_salary)                               AS median_salary,
    ROUND(AVG(j.salary_nzd))                             AS avg_salary,
    MIN(j.salary_nzd)                                    AS min_salary,
    MAX(j.salary_nzd)                                    AS max_salary,
    ROUND(AVG(j.applicants), 1)                          AS avg_applicants,
    ROUND(100.0 * SUM(j.employer_responses)
          / NULLIF(SUM(j.applicants), 0), 1)             AS response_rate_pct
FROM jobs j
LEFT JOIN medians m ON m.grp = j.{group}
GROUP BY j.{group}
ORDER BY postings DESC
"""

TREND_SQL = """
WITH monthly AS (
    SELECT posted_month,
           COUNT(*)              AS postings,
           ROUND(AVG(salary_nzd)) AS avg_salary,
           ROUND(AVG(applicants), 1) AS avg_applicants,
           ROUND(100.0 * SUM(employer_responses)
                 / NULLIF(SUM(applicants), 0), 1) AS response_rate_pct
    FROM jobs
    GROUP BY posted_month
)
SELECT *,
       postings - LAG(postings) OVER (ORDER BY posted_month) AS mom_change,
       ROUND(100.0 * (postings - LAG(postings) OVER (ORDER BY posted_month))
             / NULLIF(LAG(postings) OVER (ORDER BY posted_month), 0), 1)
           AS mom_change_pct
FROM monthly
ORDER BY posted_month
"""

REGION_ROLE_SQL = """
SELECT region, role_family, COUNT(*) AS postings,
       ROUND(AVG(salary_nzd)) AS avg_salary
FROM jobs
GROUP BY region, role_family
ORDER BY region, postings DESC
"""

SALARY_BANDS_SQL = """
SELECT CASE
           WHEN salary_nzd < 70000  THEN 'Under $70k'
           WHEN salary_nzd < 90000  THEN '$70k-$90k'
           WHEN salary_nzd < 110000 THEN '$90k-$110k'
           WHEN salary_nzd < 130000 THEN '$110k-$130k'
           ELSE '$130k+'
       END AS band,
       MIN(salary_nzd) AS band_floor,
       COUNT(*) AS postings
FROM jobs
WHERE salary_nzd IS NOT NULL
GROUP BY band
ORDER BY band_floor
"""

WORK_MODE_SQL = """
SELECT COALESCE(work_mode, 'Not stated') AS work_mode,
       COUNT(*) AS postings,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM jobs), 1) AS share_pct,
       ROUND(AVG(applicants), 1) AS avg_applicants
FROM jobs
GROUP BY work_mode
ORDER BY postings DESC
"""

TOP_COMPANIES_SQL = """
SELECT company, COUNT(*) AS postings,
       COUNT(DISTINCT region) AS regions,
       ROUND(AVG(salary_nzd)) AS avg_salary
FROM jobs
GROUP BY company
ORDER BY postings DESC, company
LIMIT 10
"""

_ALLOWED_GROUPS = {"region", "role_family"}


def _rows(conn: sqlite3.Connection, sql: str) -> list[dict]:
    return [dict(row) for row in conn.execute(sql)]


def _grouped(conn: sqlite3.Connection, group: str) -> list[dict]:
    if group not in _ALLOWED_GROUPS:
        raise ValueError(f"unsupported group column: {group!r}")
    return _rows(conn, _GROUPED_SQL.format(group=group))


def collect(conn: sqlite3.Connection) -> dict:
    """Run every analytics query and return plain dicts/lists for rendering."""
    summary = dict(conn.execute(SUMMARY_SQL).fetchone())
    last_run = conn.execute(
        "SELECT * FROM pipeline_runs ORDER BY run_id DESC LIMIT 1"
    ).fetchone()
    return {
        "summary": summary,
        "by_region": _grouped(conn, "region"),
        "by_role": _grouped(conn, "role_family"),
        "trend": _rows(conn, TREND_SQL),
        "region_role": _rows(conn, REGION_ROLE_SQL),
        "salary_bands": _rows(conn, SALARY_BANDS_SQL),
        "work_mode": _rows(conn, WORK_MODE_SQL),
        "top_companies": _rows(conn, TOP_COMPANIES_SQL),
        "last_run": dict(last_run) if last_run else None,
    }
