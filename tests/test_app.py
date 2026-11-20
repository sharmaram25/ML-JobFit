"""Render the Streamlit app headlessly (AppTest) against a synthetic index and fail on any exception."""

import pytest

from conftest import ROOT

PAGES = ["home", "profile", "matches", "plan", "jd", "roles", "skills", "compare", "insights", "method", "report"]


def _page_script(page: str):
    import importlib

    from jobfit.ui.theme import inject

    inject()
    importlib.import_module(f"jobfit.ui.views.{page}").render()


@pytest.fixture(scope="module")
def app_env(index_dir, engine):
    mp = pytest.MonkeyPatch()
    mp.setenv("JOBFIT_INDEX_DIR", str(index_dir))
    import jobfit.ui.state as S
    mp.setattr(S, "INDEX_DIR", index_dir)
    S.get_engine.clear()
    yield engine
    S.get_engine.clear()
    mp.undo()


def _profile(engine, names, **kw):
    ids = [x["id"] for x in engine.resolve_many(names)["resolved"]]
    p = {"skills": ids, "education": 3, "years": 3.0, "resume_text": "I know SQL and Tableau", "resume_name": "cv.txt",
         "target": None, "saved": [], "recent": [], "parsed": None, "compare": []}
    p.update(kw)
    return p


def _render(page: str, profile=None, extra=None):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_function(_page_script, args=(page,), default_timeout=60)
    if profile is not None:
        at.session_state["profile"] = profile
    for k, v in (extra or {}).items():
        at.session_state[k] = v
    return at.run()


def _errors(at):
    return [x.message for x in at.exception]


def test_app_shell(app_env):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception, _errors(at)
    assert any("Know exactly where you" in m.value for m in at.markdown), "overview hero should render"


@pytest.mark.parametrize("page", PAGES)
def test_pages_without_profile(app_env, page):
    at = _render(page)
    assert not at.exception, _errors(at)


@pytest.mark.parametrize("page", PAGES)
def test_pages_with_profile(app_env, page):
    e = app_env
    da = e.rkey2id["data analyst"]
    prof = _profile(e, ["SQL", "Tableau", "Power BI", "Excel", "Python"], target=da, saved=[da],
                    compare=[da, e.rkey2id["data scientist"]])
    at = _render(page, prof, {"role_id": da, "skill_id": prof["skills"][0], "plan_role": da})
    assert not at.exception, _errors(at)


@pytest.mark.parametrize("method", ["hybrid", "knn", "similarity", "blend", "coverage"])
def test_match_methods(app_env, method):
    e = app_env
    at = _render("matches", _profile(e, ["SQL", "Tableau", "Power BI"]), {"method": method})
    assert not at.exception, _errors(at)


def test_jd_analysis_flow(app_env):
    from jobfit.ui.views.jd import EXAMPLE

    at = _render("jd", _profile(app_env, ["SQL", "Tableau"]), {"jd_text": EXAMPLE})
    [b for b in at.button if b.label == "Analyze match"][0].click().run()
    assert not at.exception, _errors(at)
    assert at.session_state["jd_result"]["n_skills_found"] > 0


def test_plan_i_have_this(app_env):
    e = app_env
    prof = _profile(e, ["SQL"])
    at = _render("plan", prof, {"plan_role": e.rkey2id["data analyst"]})
    learn = [b for b in at.button if b.label.startswith("✓ I have this")]
    assert learn, "plan should offer steps"
    before = len(at.session_state["profile"]["skills"])
    learn[0].click().run()
    assert not at.exception, _errors(at)
    assert len(at.session_state["profile"]["skills"]) == before + 1
