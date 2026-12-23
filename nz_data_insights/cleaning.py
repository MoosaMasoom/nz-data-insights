"""Cleaning and normalisation for raw job-market rows.

Raw CSVs in the wild are messy: salaries arrive as ``$85,000``, ``NZ$95k``,
``$80k-$95k`` or ``$45/hr``; regions arrive as ``AKL``, ``Hamilton/Waikato``
or ``Wellington City``. This module turns those into one canonical shape and
reports exactly what it dropped and why, so no row disappears silently.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Canonical NZ regions and the aliases seen in raw data. Keys are lower-cased
# with punctuation/extra whitespace removed before lookup.
REGION_ALIASES: dict[str, str] = {
    "auckland": "Auckland",
    "akl": "Auckland",
    "auckland city": "Auckland",
    "wellington": "Wellington",
    "wellington city": "Wellington",
    "wlg": "Wellington",
    "waikato": "Waikato",
    "hamilton": "Waikato",
    "hamilton waikato": "Waikato",
    "canterbury": "Canterbury",
    "christchurch": "Canterbury",
    "chch": "Canterbury",
    "bay of plenty": "Bay of Plenty",
    "tauranga": "Bay of Plenty",
    "bop": "Bay of Plenty",
    "otago": "Otago",
    "dunedin": "Otago",
    "manawatu whanganui": "Manawatū-Whanganui",
    "palmerston north": "Manawatū-Whanganui",
    "remote": "Remote - NZ",
    "remote nz": "Remote - NZ",
    "remote new zealand": "Remote - NZ",
    "nz remote": "Remote - NZ",
}

ROLE_ALIASES: dict[str, str] = {
    "it support": "IT Support",
    "help desk": "IT Support",
    "helpdesk": "IT Support",
    "service desk": "IT Support",
    "cloud": "Cloud Engineering",
    "cloud engineering": "Cloud Engineering",
    "cloud engineer": "Cloud Engineering",
    "data": "Data & Analytics",
    "data analytics": "Data & Analytics",
    "data analyst": "Data & Analytics",
    "data and analytics": "Data & Analytics",
    "software": "Software Engineering",
    "software engineering": "Software Engineering",
    "software developer": "Software Engineering",
    "cyber security": "Cyber Security",
    "cybersecurity": "Cyber Security",
    "security": "Cyber Security",
    "project delivery": "Project Delivery",
    "project management": "Project Delivery",
    "delivery": "Project Delivery",
}

_NULL_TOKENS = {"", "n/a", "na", "null", "none", "-", "unknown", "not disclosed"}
_MONTH_RE = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
_NUMBER_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(k)?", re.IGNORECASE)
_HOURS_PER_YEAR = 2080  # 40 h/week * 52 weeks, for hourly -> annual conversion


def _key(value: str) -> str:
    """Lower-case, strip punctuation, collapse whitespace for alias lookup."""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", value.lower())).strip()


def normalise_region(value: str | None) -> str | None:
    if value is None or _key(value) in _NULL_TOKENS:
        return None
    return REGION_ALIASES.get(_key(value))


def normalise_role(value: str | None) -> str | None:
    if value is None or _key(value) in _NULL_TOKENS:
        return None
    return ROLE_ALIASES.get(_key(value))


def parse_salary(value: str | None) -> int | None:
    """Parse a messy salary cell into annual NZD, or ``None`` if undisclosed.

    Handles ``85000``, ``$85,000``, ``NZ$95k``, ranges (``$80k-$95k`` ->
    midpoint), and hourly rates (``$45/hr`` -> annualised at 2,080 hours).
    Implausible results (outside NZ$20k-NZ$500k) are treated as undisclosed
    rather than allowed to skew medians.
    """
    if value is None:
        return None
    text = value.strip().lower()
    if text in _NULL_TOKENS:
        return None
    hourly = bool(re.search(r"(/hr|per hour|hourly|/hour)\b", text))
    amounts: list[float] = []
    for number, k_suffix in _NUMBER_RE.findall(text):
        amount = float(number.replace(",", ""))
        if k_suffix:
            amount *= 1000
        amounts.append(amount)
    if not amounts:
        return None
    # A range contributes its midpoint; a single value stands alone. Extra
    # numbers (e.g. a year) are ignored beyond the first two.
    salary = sum(amounts[:2]) / len(amounts[:2])
    if hourly:
        salary *= _HOURS_PER_YEAR
    salary = round(salary)
    if not 20_000 <= salary <= 500_000:
        return None
    return salary


def parse_count(value: str | None) -> int | None:
    """Parse a non-negative integer count; blank/garbage/negative -> None."""
    if value is None or value.strip().lower() in _NULL_TOKENS:
        return None
    try:
        count = int(float(value.replace(",", "").strip()))
    except ValueError:
        return None
    return count if count >= 0 else None


def valid_month(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    return text if _MONTH_RE.match(text) else None


@dataclass
class CleanResult:
    rows: list[dict] = field(default_factory=list)
    raw_count: int = 0
    dropped_invalid: int = 0
    duplicates_removed: int = 0
    null_salary: int = 0
    null_applicants: int = 0
    invalid_reasons: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "raw_count": self.raw_count,
            "cleaned_count": len(self.rows),
            "dropped_invalid": self.dropped_invalid,
            "duplicates_removed": self.duplicates_removed,
            "null_salary": self.null_salary,
            "null_applicants": self.null_applicants,
            "invalid_reasons": dict(self.invalid_reasons),
        }


def clean_rows(raw_rows: list[dict]) -> CleanResult:
    """Validate, normalise and de-duplicate raw CSV rows.

    A row is dropped as invalid when a required field (job_id, title,
    company, region, role family, posted month) is missing or unrecognisable.
    Salary/applicant nulls are kept as ``None`` - the posting still counts
    for demand, it just cannot contribute to salary/response analytics.
    Duplicates are detected both by job_id and by identical content under a
    different id (a common re-post artefact).
    """
    result = CleanResult(raw_count=len(raw_rows))
    seen_ids: set[str] = set()
    seen_content: set[tuple] = set()

    def drop(reason: str) -> None:
        result.dropped_invalid += 1
        result.invalid_reasons[reason] = result.invalid_reasons.get(reason, 0) + 1

    for raw in raw_rows:
        job_id = (raw.get("job_id") or "").strip()
        title = re.sub(r"\s+", " ", (raw.get("title") or "")).strip()
        company = re.sub(r"\s+", " ", (raw.get("company") or "")).strip()
        region = normalise_region(raw.get("region"))
        role = normalise_role(raw.get("role_family"))
        month = valid_month(raw.get("posted_month"))

        if not job_id:
            drop("missing job_id")
            continue
        if not title:
            drop("missing title")
            continue
        if not company:
            drop("missing company")
            continue
        if region is None:
            drop("missing/unknown region")
            continue
        if role is None:
            drop("missing/unknown role_family")
            continue
        if month is None:
            drop("invalid posted_month")
            continue

        salary = parse_salary(raw.get("salary"))
        applicants = parse_count(raw.get("applicants"))
        responses = parse_count(raw.get("employer_responses"))
        if responses is not None and applicants is not None and responses > applicants:
            responses = None  # impossible value; keep posting, drop the metric

        content_key = (title.lower(), company.lower(), region, role, month, salary)
        if job_id in seen_ids or content_key in seen_content:
            result.duplicates_removed += 1
            continue
        seen_ids.add(job_id)
        seen_content.add(content_key)

        if salary is None:
            result.null_salary += 1
        if applicants is None:
            result.null_applicants += 1
        result.rows.append(
            {
                "job_id": job_id,
                "title": title,
                "company": company,
                "region": region,
                "role_family": role,
                "salary_nzd": salary,
                "posted_month": month,
                "applicants": applicants,
                "employer_responses": responses,
                "work_mode": (raw.get("work_mode") or "").strip() or None,
                "employment_type": (raw.get("employment_type") or "").strip() or None,
            }
        )
    return result
