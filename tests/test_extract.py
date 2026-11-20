from jobfit.extract import (Extractor, detect_education, detect_required_education, detect_required_years,
                            detect_resume_years)

KEYS = ["python", "sql", "microsoft excel", "go", "r", "machine learning", "project management", "tableau",
        "communication", "react", "customer service", "data analysis", "c++"]
TYPES = ["hard"] * len(KEYS)
TYPES[KEYS.index("communication")] = "soft"
ALIASES = {"excel": "microsoft excel", "golang": "go", "ml": "machine learning", "reactjs": "react"}


def ex():
    return Extractor(KEYS, TYPES, [100] * len(KEYS), ALIASES, min_df=1)


def names(hits):
    return {KEYS[h.sid] for h in hits}


def test_basic_phrases_and_aliases():
    hits = ex().extract("Built ML pipelines in Python and SQL; dashboards in Tableau. Golang services.")
    assert {"python", "sql", "tableau", "machine learning", "go"} <= names(hits)


def test_ambiguous_words_need_capitals():
    found = names(ex().extract("I excel at teamwork and react quickly to change. Ready to go to market."))
    assert "microsoft excel" not in found and "react" not in found and "go" not in found
    found = names(ex().extract("Advanced Excel modelling, React front-ends, R and C++."))
    assert {"microsoft excel", "react", "r", "c++"} <= found


def test_generic_words_only_in_explicit_lists():
    assert "communication" not in names(ex().extract("We value open communication across the team in every project we run."))
    assert "communication" in names(ex().extract("Skills: Python, SQL, Communication, Project Management"))


def test_jd_required_vs_preferred():
    jd = "Requirements:\n- Python and SQL\n\nNice to have:\n- Tableau\n- Machine learning\n"
    hits = {KEYS[h.sid]: h for h in ex().extract(jd, mode="jd")}
    assert not hits["python"].preferred_only and not hits["sql"].preferred_only
    assert hits["tableau"].preferred_only and hits["machine learning"].preferred_only


def test_titles_only_in_skill_lists():
    e = Extractor(KEYS + ["software engineer"], TYPES + ["hard"], [100] * (len(KEYS) + 1), ALIASES, min_df=1,
                  role_keys={"software engineer"})
    assert "software engineer" not in {e.keys[h.sid] for h in e.extract("Acme - Senior Software Engineer, 2019 - 2022")}
    assert "software engineer" in {e.keys[h.sid] for h in e.extract("Skills: Python, Software Engineer, SQL")}


def test_jd_bullets_allow_soft_skills():
    jd = "Requirements:\n- Excellent communication skills\n- Python\n"
    assert "communication" in names(ex().extract(jd, mode="jd"))
    assert "communication" not in names(ex().extract("We value open communication across the whole team here.", mode="jd"))


def test_snippets_point_at_evidence():
    h = ex().extract("Experienced analyst. Strong SQL background.")[0]
    assert "SQL" in h.snippet


def test_education_detection():
    assert detect_education("B.S. in Computer Science, 2019")[0] == 3
    assert detect_education("MBA, Wharton")[0] == 4
    assert detect_education("Ph.D. Physics")[0] == 5
    assert detect_education("Proficient in MS Office")[0] == 0
    assert detect_required_education("Bachelor's degree required; Master's preferred")[0] == 3


def test_years():
    assert detect_resume_years("Over 7 years of experience in data analysis")["estimate"] == 7
    r = detect_resume_years("Analyst, Jan 2016 - Dec 2018\nSenior Analyst, 2019 - 2021")
    assert r["from_dates"] == 5 and r["n_date_ranges"] == 2
    assert detect_required_years("3+ years of experience with SQL; 5+ years preferred") == 3
