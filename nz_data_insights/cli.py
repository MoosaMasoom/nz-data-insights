"""Command-line interface: ``python -m nz_data_insights run|report``."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import analytics
from .dashboard import money, num, render_dashboard
from .etl import connect, run_etl
from .report import render_insights

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--db", default=str(PROJECT_ROOT / "data" / "jobs.db"),
                        help="SQLite database path (default: data/jobs.db)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nz_data_insights",
        description="ETL + SQL analytics over a fictional NZ job-market sample.")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="ingest CSV, load SQLite, write dashboard + insights")
    run.add_argument("--input", default=str(PROJECT_ROOT / "data" / "sample_jobs.csv"),
                     help="input CSV (default: data/sample_jobs.csv)")
    run.add_argument("--dashboard",
                     default=str(PROJECT_ROOT / "docs" / "dashboard.html"),
                     help="dashboard HTML output (default: docs/dashboard.html)")
    run.add_argument("--insights",
                     default=str(PROJECT_ROOT / "docs" / "insights.md"),
                     help="insights Markdown output (default: docs/insights.md)")
    _add_common(run)

    report = sub.add_parser("report", help="print analytics summary from the database")
    _add_common(report)
    return parser


def _load_data(db_path: str) -> dict | None:
    if not Path(db_path).exists():
        print(f"No database at {db_path}. Run `python -m nz_data_insights run` first.",
              file=sys.stderr)
        return None
    conn = connect(db_path)
    try:
        return analytics.collect(conn)
    finally:
        conn.close()


def cmd_run(args: argparse.Namespace) -> int:
    if not Path(args.input).exists():
        print(f"Input CSV not found: {args.input}", file=sys.stderr)
        return 2
    result = run_etl(args.input, args.db)
    data = _load_data(args.db)
    if data is None:  # pragma: no cover - db was just written
        return 2
    for path, content in (
        (args.dashboard, render_dashboard(data)),
        (args.insights, render_insights(data, result.as_dict())),
    ):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(content, encoding="utf-8")
    s = data["summary"]
    print(f"Raw rows:            {result.raw_count}")
    print(f"Duplicates removed:  {result.duplicates_removed}")
    print(f"Invalid dropped:     {result.dropped_invalid} {result.invalid_reasons}")
    print(f"Cleaned postings:    {len(result.rows)} "
          f"(null salary: {result.null_salary}, "
          f"null applicants: {result.null_applicants})")
    print(f"Average salary:      {money(s['avg_salary'])} | "
          f"response rate: {num(s['response_rate_pct'], '%')}")
    print(f"Database:  {args.db}")
    print(f"Dashboard: {args.dashboard}")
    print(f"Insights:  {args.insights}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    data = _load_data(args.db)
    if data is None:
        return 2
    s = data["summary"]
    print(f"Postings: {s['postings']} | companies: {s['companies']} | "
          f"regions: {s['regions']} | role families: {s['role_families']} | "
          f"{s['first_month']} to {s['last_month']}")
    print(f"Average salary: {money(s['avg_salary'])} | "
          f"avg applicants/posting: {num(s['avg_applicants'])} | "
          f"response rate: {num(s['response_rate_pct'], '%')}")
    print("\nMedian salary by region:")
    for r in sorted(data["by_region"],
                    key=lambda r: r["median_salary"] or 0, reverse=True):
        print(f"  {r['grp']:<24} {money(r['median_salary']):>9}  "
              f"({r['postings']} postings)")
    print("\nMedian salary by role family:")
    for r in sorted(data["by_role"],
                    key=lambda r: r["median_salary"] or 0, reverse=True):
        print(f"  {r['grp']:<24} {money(r['median_salary']):>9}  "
              f"({r['postings']} postings, "
              f"{num(r['avg_applicants'])} avg applicants, "
              f"{num(r['response_rate_pct'], '%')} response rate)")
    print("\nDemand trend (postings/month):")
    print("  " + "  ".join(f"{r['posted_month']}={r['postings']}"
                            for r in data["trend"]))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return cmd_run(args) if args.command == "run" else cmd_report(args)


if __name__ == "__main__":
    raise SystemExit(main())
