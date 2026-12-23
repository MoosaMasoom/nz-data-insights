import csv
import tempfile
import unittest
from pathlib import Path

from nz_data_insights import analytics
from nz_data_insights.etl import connect, run_etl
from nz_data_insights.sample_data import FIELDS

FIXTURE = [
    # Auckland / IT Support: salaries 60k, 70k, 80k -> median 70k
    ["J1", "Support A", "Example A Ltd", "AKL", "Help Desk", "$60,000",
     "2025-01", "40", "4", "Hybrid", "Full-time"],
    ["J2", "Support B", "Example A Ltd", "Auckland", "IT Support", "$70k",
     "2025-02", "30", "6", "Hybrid", "Full-time"],
    ["J3", "Support C", "Example B Ltd", "Auckland City", "Service Desk",
     "$80k", "2025-02", "20", "2", "On-site", "Full-time"],
    # Wellington / Cloud: salaries 100k, 120k -> median 110k (even count)
    ["J4", "Cloud A", "Example B Ltd", "Wellington", "Cloud", "$100,000",
     "2025-02", "10", "5", "Remote", "Full-time"],
    ["J5", "Cloud B", "Example C Ltd", "WLG", "Cloud Engineering", "NZ$120k",
     "2025-03", "10", "1", "Remote", "Contract"],
    # undisclosed salary still counts for demand
    ["J6", "Cloud C", "Example C Ltd", "Wellington", "Cloud", "N/A",
     "2025-03", "", "", "Hybrid", "Full-time"],
]


def write_fixture(directory: Path) -> Path:
    path = directory / "jobs.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(FIELDS)
        writer.writerows(FIXTURE)
    return path


class EtlAnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.csv_path = write_fixture(self.dir)
        self.db_path = self.dir / "jobs.db"

    def tearDown(self):
        self.tmp.cleanup()

    def collect(self):
        conn = connect(self.db_path)
        try:
            return analytics.collect(conn)
        finally:
            conn.close()

    def test_etl_loads_and_is_idempotent(self):
        first = run_etl(self.csv_path, self.db_path)
        second = run_etl(self.csv_path, self.db_path)  # rerun replaces, not appends
        self.assertEqual(len(first.rows), 6)
        self.assertEqual(len(second.rows), 6)
        data = self.collect()
        self.assertEqual(data["summary"]["postings"], 6)
        self.assertEqual(data["summary"]["salaries_disclosed"], 5)
        self.assertEqual(data["last_run"]["cleaned_count"], 6)

    def test_median_salary_sql_odd_and_even(self):
        run_etl(self.csv_path, self.db_path)
        data = self.collect()
        by_region = {r["grp"]: r for r in data["by_region"]}
        self.assertEqual(by_region["Auckland"]["median_salary"], 70000)
        self.assertEqual(by_region["Wellington"]["median_salary"], 110000)
        by_role = {r["grp"]: r for r in data["by_role"]}
        self.assertEqual(by_role["IT Support"]["median_salary"], 70000)
        self.assertEqual(by_role["Cloud Engineering"]["median_salary"], 110000)
        self.assertEqual(by_role["Cloud Engineering"]["postings"], 3)

    def test_response_rate_and_trend(self):
        run_etl(self.csv_path, self.db_path)
        data = self.collect()
        # (4+6+2+5+1) responses / (40+30+20+10+10) applicants
        self.assertAlmostEqual(data["summary"]["response_rate_pct"], 16.4)
        trend = data["trend"]
        self.assertEqual([t["postings"] for t in trend], [1, 3, 2])
        self.assertIsNone(trend[0]["mom_change"])
        self.assertEqual(trend[1]["mom_change"], 2)
        self.assertEqual(trend[2]["mom_change"], -1)

    def test_salary_bands_and_work_mode(self):
        run_etl(self.csv_path, self.db_path)
        data = self.collect()
        bands = {b["band"]: b["postings"] for b in data["salary_bands"]}
        self.assertEqual(bands["Under $70k"], 1)
        self.assertEqual(bands["$110k-$130k"], 1)
        modes = {w["work_mode"]: w["postings"] for w in data["work_mode"]}
        self.assertEqual(modes, {"Hybrid": 3, "On-site": 1, "Remote": 2})

    def test_group_column_allowlist(self):
        run_etl(self.csv_path, self.db_path)
        conn = connect(self.db_path)
        try:
            with self.assertRaises(ValueError):
                analytics._grouped(conn, "salary_nzd; DROP TABLE jobs")
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
