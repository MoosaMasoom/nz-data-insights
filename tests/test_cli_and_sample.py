import csv
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from nz_data_insights.cli import main
from nz_data_insights.sample_data import generate_rows, write_sample_csv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class CliTests(unittest.TestCase):
    def test_run_then_report_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            csv_path = tmp / "sample.csv"
            raw_count = write_sample_csv(csv_path, base_count=60)
            db, dash, insights = tmp / "jobs.db", tmp / "dash.html", tmp / "ins.md"

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["run", "--input", str(csv_path), "--db", str(db),
                             "--dashboard", str(dash), "--insights", str(insights)])
            self.assertEqual(code, 0)
            self.assertIn(f"Raw rows:            {raw_count}", out.getvalue())
            self.assertTrue(db.exists())

            html = dash.read_text(encoding="utf-8")
            self.assertIn("<svg", html)
            self.assertIn("Fictional sample data", html)
            self.assertNotIn("http://", html)   # fully self-contained
            self.assertNotIn("https://", html)

            md = insights.read_text(encoding="utf-8")
            self.assertIn("Fictional sample data", md)
            self.assertIn("Key findings", md)
            self.assertIn("Median salary", md)

            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["report", "--db", str(db)])
            self.assertEqual(code, 0)
            self.assertIn("Median salary by region", out.getvalue())
            self.assertIn("Demand trend", out.getvalue())

    def test_report_without_database_errors_cleanly(self):
        err = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, redirect_stderr(err):
            code = main(["report", "--db", str(Path(tmp) / "missing.db")])
        self.assertEqual(code, 2)
        self.assertIn("run", err.getvalue())

    def test_run_with_missing_input_errors_cleanly(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = main(["run", "--input", "/nonexistent/jobs.csv"])
        self.assertEqual(code, 2)


class SampleDataTests(unittest.TestCase):
    def test_generator_is_deterministic_and_fictional(self):
        first, second = generate_rows(), generate_rows()
        self.assertEqual(first, second)
        self.assertTrue(all("Example" in r["company"] for r in first))

    def test_shipped_sample_csv_shape(self):
        path = PROJECT_ROOT / "data" / "sample_jobs.csv"
        with path.open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.assertGreaterEqual(len(rows), 200)
        self.assertLessEqual(len(rows), 230)
        self.assertTrue(all("Example" in r["company"] for r in rows
                            if r["company"]))
        months = {r["posted_month"] for r in rows}
        self.assertTrue(all(m.startswith("2025-") for m in months))


if __name__ == "__main__":
    unittest.main()
