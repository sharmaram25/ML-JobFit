"""Deterministic synthetic postings for tests and a quick demo.

    python -m jobfit.synthetic sample_job_skills.csv     # writes a small demo dataset

The data is invented (no real postings) but shaped like the Kaggle file: a LinkedIn-style
job_link (title + company + id) and a comma-separated job_skills column.
"""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

ROLES = {
    "data analyst": {
        "core": ["SQL", "Excel", "Tableau", "Data Analysis", "Data Visualization", "Power BI"],
        "extra": ["Python", "Statistics", "R", "Reporting", "Dashboards", "A/B Testing"],
        "edu": "Bachelor's degree", "companies": ["Northwind", "Contoso", "Fabrikam", "Globex"],
    },
    "software engineer": {
        "core": ["Python", "Java", "Git", "Software Development", "Agile", "REST APIs"],
        "extra": ["JavaScript", "React", "AWS", "Docker", "Kubernetes", "CI/CD", "SQL"],
        "edu": "Bachelor's degree in Computer Science", "companies": ["Initech", "Hooli", "Globex", "Umbrella"],
    },
    "registered nurse": {
        "core": ["Patient Care", "Nursing", "BLS", "Medication Administration", "Electronic Health Records"],
        "extra": ["ACLS", "Wound Care", "Patient Education", "Triage", "IV Therapy"],
        "edu": "BSN", "companies": ["Mercy General", "St. Elsewhere", "County Hospital", "Hope Clinic"],
    },
    "line cook": {
        "core": ["Food Preparation", "Food Safety", "Cooking", "Sanitation", "Kitchen Equipment"],
        "extra": ["Grill", "Knife Skills", "Inventory", "ServSafe", "Menu Preparation"],
        "edu": "High school diploma", "companies": ["Bob's Diner", "The Grill House", "Pasta Place", "Taco Town"],
    },
    "accountant": {
        "core": ["Accounting", "GAAP", "General Ledger", "Reconciliation", "QuickBooks"],
        "extra": ["Accounts Payable", "Accounts Receivable", "Tax Preparation", "Excel", "Financial Reporting"],
        "edu": "Bachelor's degree in Accounting", "companies": ["Ledger & Co", "Numbers LLP", "Contoso", "Fabrikam"],
    },
    "electrician": {
        "core": ["Electrical Systems", "Wiring", "Troubleshooting", "National Electrical Code", "Blueprint Reading"],
        "extra": ["Conduit Bending", "OSHA", "Power Tools", "Motor Controls", "PLC Programming"],
        "edu": "High school diploma", "companies": ["Sparky Electric", "Volt Bros", "Ampere Inc", "Bright Wire"],
    },
    "marketing manager": {
        "core": ["Digital Marketing", "SEO", "Content Strategy", "Social Media Marketing", "Google Analytics"],
        "extra": ["Email Marketing", "Branding", "Budgeting", "Market Research", "Copywriting"],
        "edu": "Bachelor's degree in Marketing", "companies": ["Brandify", "Hooli", "Adsmith", "Globex"],
    },
    "data scientist": {
        "core": ["Python", "Machine Learning", "Statistics", "SQL", "Data Science"],
        "extra": ["TensorFlow", "PyTorch", "NLP", "Spark", "R", "Deep Learning"],
        "edu": "Master's degree", "companies": ["Initech", "Hooli", "Northwind", "Umbrella"],
    },
}
SOFT = ["Communication", "Teamwork", "Problem Solving", "Attention to detail", "Time management", "Leadership"]
BENEFITS = ["Health insurance", "401(k)", "Paid time off", "Dental insurance"]
LEVELS = ["", "", "senior-", "junior-", "lead-", ""]


def generate(n_per_role: int = 40, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    rows, job_id = [], 3_700_000_000
    for role, spec in ROLES.items():
        for _ in range(n_per_role):
            job_id += rng.randint(1, 999)
            skills = [s for s in spec["core"] if rng.random() < 0.85]
            skills += [s for s in spec["extra"] if rng.random() < 0.35]
            skills += [s for s in SOFT if rng.random() < 0.4]
            skills += [s for s in BENEFITS if rng.random() < 0.2]
            if rng.random() < 0.5:
                skills.append(spec["edu"])
            if rng.random() < 0.3:
                skills.append(f"{rng.choice([1, 2, 3, 5])}+ years of experience")
            rng.shuffle(skills)
            company = rng.choice(spec["companies"])
            title = (rng.choice(LEVELS) + role.replace(" ", "-")).strip("-")
            slug = f"{title}-at-{company.lower().replace(' ', '-').replace('.', '').replace('&', 'and').replace(chr(39), '')}-{job_id}"
            rows.append({"job_link": f"https://jobs.example.com/view/{slug}", "job_skills": ", ".join(skills)})
    rng.shuffle(rows)
    return rows


def write_csv(path: Path, n_per_role: int = 40, seed: int = 7) -> Path:
    rows = generate(n_per_role, seed)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["job_link", "job_skills"])
        w.writeheader()
        w.writerows(rows)
    return path


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "sample_job_skills.csv")
    write_csv(out)
    print(f"wrote {out}")
