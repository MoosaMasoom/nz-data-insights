"""Deterministic generator for the fictional sample dataset.

Every company, posting and number here is invented for demonstration. The
generator deliberately emits the mess a real export would contain - region
and role aliases, several salary formats, undisclosed salaries, duplicate
re-posts and a few invalid rows - so the cleaning stage has real work to do
and its statistics are meaningful. No scraping, no personal data.
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

SEED = 20251223

COMPANIES = [
    "Aotearoa Example Cloud Ltd",
    "Kauri Example Systems Ltd",
    "Tui Example Digital Ltd",
    "Harbour Example Tech Ltd",
    "Summit Example IT Ltd",
    "Fern Example Software Ltd",
    "Pacific Example Data Ltd",
    "Alpine Example Networks Ltd",
    "Kowhai Example Solutions Ltd",
    "Metro Example Services Ltd",
    "Southern Example Labs Ltd",
    "Northern Example Group Ltd",
    "River Example Consulting Ltd",
    "Coastal Example Platforms Ltd",
    "Highland Example Security Ltd",
    "Urban Example Analytics Ltd",
]

# (canonical region, raw aliases, weight, salary multiplier)
REGIONS = [
    ("Auckland", ["Auckland", "AKL", "Auckland City", " auckland "], 34, 1.08),
    ("Wellington", ["Wellington", "Wellington City", "WLG"], 20, 1.05),
    ("Waikato", ["Waikato", "Hamilton", "Hamilton/Waikato"], 12, 0.94),
    ("Canterbury", ["Canterbury", "Christchurch", "CHCH"], 13, 0.96),
    ("Bay of Plenty", ["Bay of Plenty", "Tauranga", "BOP"], 7, 0.92),
    ("Otago", ["Otago", "Dunedin"], 5, 0.90),
    ("Manawatū-Whanganui", ["Manawatu-Whanganui", "Palmerston North"], 4, 0.90),
    ("Remote - NZ", ["Remote (NZ)", "Remote - NZ", "NZ Remote"], 9, 1.02),
]

# role family -> (raw aliases, titles, base salary NZD, popularity weight)
ROLES = {
    "IT Support": (
        ["IT Support", "Help Desk", "Service Desk", "it support"],
        ["IT Support Analyst", "Service Desk Analyst", "Desktop Support Engineer",
         "IT Support Technician", "Senior Service Desk Analyst"],
        68_000, 26,
    ),
    "Cloud Engineering": (
        ["Cloud Engineering", "Cloud", "cloud engineer"],
        ["Cloud Engineer", "Azure Cloud Engineer", "Cloud Platform Engineer",
         "Senior Cloud Engineer", "Cloud Support Engineer"],
        118_000, 20,
    ),
    "Data & Analytics": (
        ["Data & Analytics", "Data Analyst", "Data"],
        ["Data Analyst", "BI Analyst", "Analytics Engineer",
         "Senior Data Analyst", "Reporting Analyst"],
        96_000, 18,
    ),
    "Software Engineering": (
        ["Software Engineering", "Software Developer", "Software"],
        ["Software Engineer", "Full Stack Developer", "Backend Developer",
         "Senior Software Engineer", "Frontend Developer"],
        112_000, 20,
    ),
    "Cyber Security": (
        ["Cyber Security", "Cybersecurity", "Security"],
        ["Security Analyst", "SOC Analyst", "Cyber Security Engineer",
         "Information Security Analyst"],
        108_000, 9,
    ),
    "Project Delivery": (
        ["Project Delivery", "Project Management", "Delivery"],
        ["Project Coordinator", "Delivery Lead", "IT Project Manager",
         "Business Analyst"],
        104_000, 11,
    ),
}

MONTHS = [f"2025-{m:02d}" for m in range(1, 13)]
# Demand grows through the year with a mid-year bump.
MONTH_WEIGHTS = [6, 7, 8, 8, 9, 10, 9, 9, 10, 10, 8, 6]
WORK_MODES = ["Hybrid", "Hybrid", "Hybrid", "Remote", "On-site", "On-site"]
EMPLOYMENT = ["Full-time"] * 8 + ["Contract", "Part-time"]

FIELDS = ["job_id", "title", "company", "region", "role_family", "salary",
          "posted_month", "applicants", "employer_responses", "work_mode",
          "employment_type"]


def _format_salary(rng: random.Random, salary: int) -> str:
    """Render one salary in a randomly chosen messy format (or undisclosed)."""
    roll = rng.random()
    if roll < 0.08:
        return rng.choice(["", "N/A", "Not disclosed"])
    if roll < 0.38:
        return f"${salary:,}"
    if roll < 0.55:
        return str(salary)
    if roll < 0.72:
        return f"NZ${round(salary / 1000)}k"
    if roll < 0.87:  # advertised range; parser takes the midpoint
        low = round(salary * 0.94 / 1000)
        high = round(salary * 1.06 / 1000)
        return f"${low}k-${high}k"
    return f"${round(salary / 2080)}/hr"


def generate_rows(base_count: int = 204, seed: int = SEED) -> list[dict]:
    rng = random.Random(seed)
    region_pool = [r for r in REGIONS for _ in range(r[2])]
    role_pool = [name for name, spec in ROLES.items() for _ in range(spec[3])]
    rows: list[dict] = []

    for i in range(1, base_count + 1):
        _, aliases, _, multiplier = rng.choice(region_pool)
        role_name = rng.choice(role_pool)
        role_aliases, titles, base_salary, _ = ROLES[role_name]
        title = rng.choice(titles)
        seniority = 1.18 if title.startswith("Senior") else 1.0
        salary = int(base_salary * multiplier * seniority * rng.uniform(0.88, 1.14))
        salary = round(salary / 1000) * 1000
        month = rng.choices(MONTHS, weights=MONTH_WEIGHTS)[0]
        # Lower-paid, popular roles attract more applicants.
        applicants = max(2, int(rng.gauss(46_000 / max(salary, 1) * 55, 14)))
        if rng.random() < 0.05:
            applicants_cell = ""
            responses_cell = ""
        else:
            applicants_cell = str(applicants)
            responses_cell = str(max(0, round(applicants * rng.uniform(0.06, 0.28))))
        rows.append({
            "job_id": f"JOB-{i:04d}",
            "title": title,
            "company": rng.choice(COMPANIES),
            "region": rng.choice(aliases),
            "role_family": rng.choice(role_aliases),
            "salary": _format_salary(rng, salary),
            "posted_month": month,
            "applicants": applicants_cell,
            "employer_responses": responses_cell,
            "work_mode": rng.choice(WORK_MODES),
            "employment_type": rng.choice(EMPLOYMENT),
        })

    # --- deliberate dirt so cleaning statistics are demonstrable ---
    duplicates = [dict(rows[i % base_count]) for i in (3, 40, 87, 150)]  # same job_id
    reposts = []
    for j, i in enumerate((12, 99)):                                 # new id, same content
        i %= base_count
        copy = dict(rows[i])
        copy["job_id"] = f"JOB-9{j:03d}"
        reposts.append(copy)
    invalid = [
        {**rows[0], "job_id": "JOB-9101", "region": ""},
        {**rows[1], "job_id": "JOB-9102", "posted_month": "2025-13"},
        {**rows[2], "job_id": "JOB-9103", "title": ""},
        {**rows[4], "job_id": "JOB-9104", "role_family": "Wizardry"},
    ]
    all_rows = rows + duplicates + reposts + invalid
    rng.shuffle(all_rows)
    return all_rows


def write_sample_csv(path: str | Path, base_count: int = 204) -> int:
    rows = generate_rows(base_count=base_count)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)
