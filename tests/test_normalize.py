import pytest

from jobfit.normalize import (company_name, detect_level, education_level, experience_years, prettify, skill_category,
                              skill_key, skill_type, split_job_link, title_key)


@pytest.mark.parametrize("raw,key", [
    ("Excellent communication skills", "communication"),
    ("Communication Skills", "communication"),
    ("Problemsolving", "problem solving"),
    ("Problem-solving skills", "problem solving"),
    ("Detailoriented", "attention to detail"),
    ("SelfMotivation", "self motivation"),
    ("Proficiency in Python", "python"),
    ("Python Programming", "python"),
    ("MS Excel", "microsoft excel"),
    ("Structured Query Language (SQL)", "sql"),
    ("Cardiopulmonary Resuscitation (CPR)", "cpr"),
    ("K8s", "kubernetes"),
    ("ReactJS", "react"),
    ("401(k) matching", "401(k)"),
    ("High School Diploma or GED", "high school diploma"),
    ("   ", ""),
    ("12345", ""),
])
def test_skill_key(raw, key):
    assert skill_key(raw) == key


@pytest.mark.parametrize("key,stype", [
    ("python", "hard"),
    ("communication", "soft"),
    ("teamwork", "soft"),
    ("health insurance", "benefit"),
    ("paid time off", "benefit"),
    ("equal opportunity employer", "benefit"),
    ("insurance sales", "hard"),
    ("bachelor's degree", "education"),
    ("5+ years of experience", "experience"),
    ("rn license", "credential"),
    ("cpr", "credential"),
    ("lifting 50 lbs", "requirement"),
    ("reaching above shoulder", "requirement"),
    ("reach truck operation", "hard"),
])
def test_skill_type(key, stype):
    assert skill_type(key) == stype


def test_categories():
    assert skill_category("python") == "Software Engineering"
    assert skill_category("tableau") == "Data & AI"
    assert skill_category("patient care") == "Healthcare & Clinical"
    assert skill_category("communication") == "Soft Skills"
    assert skill_category("health insurance") == "Benefits"


def test_education_and_experience():
    assert education_level("bachelor's degree in computer science") == 3
    assert education_level("master's degree") == 4
    assert education_level("phd in physics") == 5
    assert education_level("high school diploma") == 1
    assert experience_years("5+ years of experience") == 5
    assert experience_years("3-5 years experience in sales") == 3
    assert experience_years("python") is None


def test_split_job_link():
    t, c = split_job_link("https://www.linkedin.com/jobs/view/housekeeper-i-pt-at-jacksonville-state-university-3802280436")
    assert t == "housekeeper i pt"
    assert c == "jacksonville state university"
    assert split_job_link("Data Analyst") == ("Data Analyst", "")


@pytest.mark.parametrize("title,key,level", [
    ("housekeeper i pt", "housekeeper", "Entry"),
    ("travel rn er trauma", "registered nurse er trauma", "Mid"),
    ("sr software engineer", "software engineer", "Senior"),
    ("lead sales associate ft", "lead sales associate", "Lead"),
    ("licensed marriage and family therapist lmft", "licensed marriage and family therapist", "Mid"),
    ("customer service representative hybrid", "customer service representative", "Mid"),
    ("director of nursing", "director of nursing", "Director+"),
    ("software engineering intern summer 2024", "software engineering intern", "Internship"),
    ("host hostess", "host", "Mid"),
])
def test_title_key(title, key, level):
    assert title_key(title) == (key, level)


def test_detect_level_precedence():
    assert detect_level("senior manager") == "Manager"
    assert detect_level("vp of engineering") == "Director+"


def test_display_helpers():
    assert prettify("registered nurse icu") == "Registered Nurse ICU"
    assert prettify("guest advocate or front of store attendant") == "Guest Advocate or Front of Store Attendant"
    assert company_name("maxim healthcare services at health ecareers") == "Maxim Healthcare Services"
