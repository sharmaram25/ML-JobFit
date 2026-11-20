"""Command line entry point.

    python -m jobfit build --data job_skills.csv     # build the index (one-off, a few minutes)
    streamlit run app.py                             # run the app
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ARTIFACTS = ROOT / "artifacts"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="jobfit", description="JobFit - explainable career intelligence")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="build the index from a postings CSV")
    b.add_argument("--data", default=str(ROOT / "job_skills.csv"), help="CSV with job titles/links and skills")
    b.add_argument("--out", default=str(DEFAULT_ARTIFACTS), help="output directory for the index")
    b.add_argument("--rows", type=int, default=None, help="only use the first N rows (default: all)")
    b.add_argument("--title-col", default=None, help="column holding the job title")
    b.add_argument("--link-col", default=None, help="column holding the job URL (titles are parsed from it)")
    b.add_argument("--skills-col", default=None, help="column holding the comma-separated skills")
    b.add_argument("--company-col", default=None, help="column holding the employer name")
    b.add_argument("--evidence", type=int, default=60000, help="number of example postings kept for evidence")

    args = p.parse_args(argv)
    from .build import build
    data = Path(args.data)
    if not data.exists():
        print(f"Dataset not found: {data}\nDownload it from Kaggle (see README) or pass --data.", file=sys.stderr)
        return 2
    overrides = {"title": args.title_col, "link": args.link_col, "skills": args.skills_col,
                 "company": args.company_col}
    build(data, Path(args.out), max_rows=args.rows, overrides=overrides, evidence_n=args.evidence)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
