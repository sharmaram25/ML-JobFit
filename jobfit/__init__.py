"""JobFit: a local-first, explainable job-market intelligence engine.

Modules
-------
normalize   title / skill canonicalisation, seniority, skill typing
build       offline pipeline: raw postings CSV -> compact index + evaluation
engine      loads the index and answers every analytical question
extract     finds skills, education and experience in free text (resumes, JDs)
documents   PDF / DOCX / TXT -> text
api         FastAPI application serving the API and the web UI
"""

__version__ = "2.0.0"
