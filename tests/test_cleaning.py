import unittest

from nz_data_insights.cleaning import (
    clean_rows, normalise_region, normalise_role, parse_count, parse_salary,
    valid_month,
)


def row(**overrides):
    base = {
        "job_id": "JOB-0001", "title": "IT Support Analyst",
        "company": "Example Ltd", "region": "Auckland",
        "role_family": "IT Support", "salary": "$70,000",
        "posted_month": "2025-06", "applicants": "30",
        "employer_responses": "5", "work_mode": "Hybrid",
        "employment_type": "Full-time",
    }
    base.update(overrides)
    return base


class SalaryParsingTests(unittest.TestCase):
    def test_formats(self):
        cases = {
            "85000": 85000,
            "$85,000": 85000,
            "NZ$95k": 95000,
            "$80k-$95k": 87500,          # range midpoint
            "$45/hr": 45 * 2080,          # annualised
            "110000 NZD": 110000,
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(parse_salary(raw), expected)

    def test_undisclosed_and_implausible(self):
        for raw in ("", "N/A", "Not disclosed", None, "competitive",
                    "$5", "$9,999,999"):
            with self.subTest(raw=raw):
                self.assertIsNone(parse_salary(raw))


class NormalisationTests(unittest.TestCase):
    def test_region_aliases(self):
        self.assertEqual(normalise_region("AKL"), "Auckland")
        self.assertEqual(normalise_region("Hamilton/Waikato"), "Waikato")
        self.assertEqual(normalise_region("Christchurch"), "Canterbury")
        self.assertEqual(normalise_region("Remote (NZ)"), "Remote - NZ")
        self.assertEqual(normalise_region("  wellington city "), "Wellington")
        self.assertIsNone(normalise_region("Atlantis"))
        self.assertIsNone(normalise_region(""))

    def test_role_aliases(self):
        self.assertEqual(normalise_role("Help Desk"), "IT Support")
        self.assertEqual(normalise_role("cloud"), "Cloud Engineering")
        self.assertEqual(normalise_role("Data Analyst"), "Data & Analytics")
        self.assertIsNone(normalise_role("Wizardry"))

    def test_counts_and_months(self):
        self.assertEqual(parse_count("1,234"), 1234)
        self.assertIsNone(parse_count(""))
        self.assertIsNone(parse_count("-3"))
        self.assertIsNone(parse_count("lots"))
        self.assertEqual(valid_month("2025-12"), "2025-12")
        self.assertIsNone(valid_month("2025-13"))
        self.assertIsNone(valid_month("June 2025"))


class CleanRowsTests(unittest.TestCase):
    def test_dedupe_by_id_and_content(self):
        rows = [row(), row(), row(job_id="JOB-0002")]  # 2nd same id, 3rd same content
        result = clean_rows(rows)
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.duplicates_removed, 2)
        self.assertEqual(result.raw_count, 3)

    def test_invalid_rows_dropped_with_reasons(self):
        rows = [row(), row(job_id="JOB-0002", region=""),
                row(job_id="JOB-0003", posted_month="2025-13"),
                row(job_id="JOB-0004", title=""),
                row(job_id="JOB-0005", role_family="Wizardry")]
        result = clean_rows(rows)
        self.assertEqual(len(result.rows), 1)
        self.assertEqual(result.dropped_invalid, 4)
        self.assertEqual(sum(result.invalid_reasons.values()), 4)

    def test_null_salary_and_applicants_kept_as_none(self):
        result = clean_rows([row(salary="N/A", applicants="",
                                 employer_responses="")])
        self.assertEqual(len(result.rows), 1)
        self.assertIsNone(result.rows[0]["salary_nzd"])
        self.assertIsNone(result.rows[0]["applicants"])
        self.assertEqual(result.null_salary, 1)
        self.assertEqual(result.null_applicants, 1)

    def test_impossible_responses_nulled_not_dropped(self):
        result = clean_rows([row(applicants="10", employer_responses="99")])
        self.assertEqual(len(result.rows), 1)
        self.assertIsNone(result.rows[0]["employer_responses"])


if __name__ == "__main__":
    unittest.main()
