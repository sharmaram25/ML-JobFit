import io
import json
import zipfile

import pytest

from jobfit.documents import DocumentError, read_document


def ids(engine, names):
    r = engine.resolve_many(names)
    assert not r["unknown"], r["unknown"]
    return [x["id"] for x in r["resolved"]]


def test_index_card(index_dir, engine):
    card = json.loads((index_dir / "model_card.json").read_text())
    assert card["n_postings"] == 8 * 40
    assert card["n_roles"] >= 8
    assert card["evaluation"]["n_test"] >= 1
    assert set(card["evaluation"]["by_alpha"]) == {"0.0", "0.25", "0.5", "0.75", "1.0"}
    assert engine.calib[0] <= engine.calib[50] <= engine.calib[-1]


def test_resolve_aliases_and_fuzzy(engine):
    r = engine.resolve_many(["python", "ms excel", "Machine Lerning", "zzzz qqq"])
    got = {x["name"].lower(): x["match"] for x in r["resolved"]}
    assert got["python"] == "exact"
    assert "excel" in " ".join(got)
    assert any(k.startswith("machine learning") for k in got)
    assert r["unknown"][0]["input"] == "zzzz qqq"


@pytest.mark.parametrize("skills,expected", [
    (["SQL", "Tableau", "Power BI", "Data Visualization", "Excel"], "Data Analyst"),
    (["Patient Care", "Nursing", "BLS", "Medication Administration"], "Registered Nurse"),
    (["Food Preparation", "Cooking", "Sanitation", "Food Safety"], "Line Cook"),
    (["Machine Learning", "Python", "Statistics", "TensorFlow"], "Data Scientist"),
])
def test_recommend_top_role(engine, skills, expected):
    res = engine.recommend(ids(engine, skills), education=3, years=3)
    top = res["results"][0]
    # "Lead Data Analyst" etc. are separate, legitimately similar roles
    assert top["name"].endswith(expected)
    assert 0 <= top["match"] <= 100 and 0 <= top["coverage"] <= 1
    assert top["coverage_after_3"] >= top["coverage"]
    assert top["drivers"] and abs(sum(d["share"] for d in top["drivers"]) - 1) < 0.35


def test_scores_are_monotonic_in_skills(engine):
    base = ids(engine, ["SQL", "Tableau"])
    more = ids(engine, ["SQL", "Tableau", "Power BI", "Data Visualization"])
    da = engine.rkey2id["data analyst"]
    r1 = {r["id"]: r for r in engine.recommend(base, limit=20)["results"]}
    r2 = {r["id"]: r for r in engine.recommend(more, limit=20)["results"]}
    assert r2[da]["coverage"] > r1[da]["coverage"]


def test_non_matching_items_are_ignored(engine):
    sids = ids(engine, ["SQL", "Health insurance"])
    res = engine.recommend(sids)
    assert [s["name"].lower() for s in res["ignored_skills"]] == ["health insurance"]


def test_role_profile_and_plan(engine):
    rid = engine.rkey2id["data analyst"]
    sids = ids(engine, ["SQL", "Excel"])
    prof = engine.role_profile(rid, sids, education=3, years=2)
    names = [s["name"] for s in prof["groups"]["skills"]]
    assert "SQL" in names and "Tableau" in names
    assert any(s["have"] for s in prof["groups"]["skills"])
    assert prof["fit"] is not None and prof["related_roles"]
    assert prof["groups"]["benefit"], "benefits are reported separately"

    plan = engine.plan(rid, sids)
    cov = [t["coverage"] for t in plan["trajectory"]]
    assert cov == sorted(cov), "coverage never decreases along the plan"
    learned = {it["id"] for ph in plan["phases"] for it in ph["items"]}
    assert not learned & set(sids)


def test_skill_profile_and_compare(engine):
    sid = ids(engine, ["Python"])[0]
    sp = engine.skill_profile(sid)
    assert sp["postings"] > 0 and sp["related"] and sp["top_roles_by_volume"]
    a, b = engine.rkey2id["data analyst"], engine.rkey2id["data scientist"]
    cmp = engine.compare([a, b], ids(engine, ["SQL"]))
    assert len(cmp["roles"]) == 2 and cmp["skills"] and len(cmp["similarity"]) == 2
    assert cmp["similarity"][0][0] == pytest.approx(1.0, abs=1e-4)


def test_parse_text_and_jd(engine):
    resume = "Data analyst with 4 years of experience. B.S. Statistics.\nSkills: SQL, Tableau, Power BI, Excel"
    out = engine.parse_text(resume)
    found = {s["name"] for s in out["skills"]}
    assert {"SQL", "Tableau", "Power BI"} <= found
    assert out["education"]["level"] == 3 and out["experience"]["estimate"] == 4

    jd = "Requirements:\n- SQL and Tableau\n- Bachelor's degree\n- 2+ years of experience\nNice to have:\n- Python"
    r = engine.jd_match(jd, ids(engine, ["SQL"]), resume_text="I know SQL")
    req = {x["name"] for x in r["required"]}
    assert {"SQL", "Tableau"} <= req
    assert {x["name"] for x in r["preferred"]} == {"Python"}
    assert r["requirements"]["years"] == 2 and r["requirements"]["education"]["level"] == 3
    assert 0 < r["score"] < 1
    assert r["inferred_roles"][0]["name"].endswith("Data Analyst")


def test_documents():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>Python &amp; SQL</w:t></w:r></w:p>"
                                        "<w:p><w:r><w:t>Tableau</w:t></w:r></w:p></w:body></w:document>")
    text = read_document("cv.docx", buf.getvalue())
    assert "Python & SQL" in text and "Tableau" in text
    assert read_document("cv.txt", b"hello world") == "hello world"
    with pytest.raises(DocumentError):
        read_document("cv.doc", b"xx")
    with pytest.raises(DocumentError):
        read_document("cv.pdf", b"%PDF-1.4 not really a pdf")
