import streamlit as st

from .. import components as C
from .. import state as S

NAMES = {"1.0": "Profile similarity", "0.75": "75% similarity / 25% coverage", "0.5": "Blend (50/50)",
         "0.25": "25% similarity / 75% coverage", "0.0": "Core coverage"}


def render():
    e = S.get_engine()
    c = e.card
    E = c["evaluation"]
    best = e.best_method
    rows = [(NAMES.get(a, a), r, {"1.0": "similarity", "0.5": "blend", "0.0": "coverage"}.get(a)) for a, r in E["by_alpha"].items()]
    if E.get("knn"):
        rows.insert(0, ("Nearest real postings (k-NN, k=150)", E["knn"], "knn"))
    if E.get("hybrid"):
        rows.insert(0, ("Fit + market evidence (hybrid)", E["hybrid"], "hybrid"))
    bs = E.get(best) if best in ("knn", "hybrid") and E.get(best) else E["best"]

    C.show(C.eyebrow("Trust", "shield") + '<div class="jf-title">Method &amp; accuracy</div>'
           '<p class="jf-t2" style="margin:6px 0 14px">How JobFit turns raw postings into scores, how well that works on data it has '
           'never seen, and where its limits are. Generated from the index you are running.</p>')
    cols = st.columns(4)
    tiles = [("Top-5 accuracy", C.pct(bs["all_skills"]["top5"]), f"exact role from a posting's skills ({E['n_test']:,} held out)", "target"),
             ("Top-5 with 6 skills", C.pct(bs["six_skills"]["top5"]), "what a person typically enters", "user"),
             ("vs. guessing popular roles", f"{bs['all_skills']['top5'] / max(1e-9, E['baseline_popularity']['top5']):.1f}×",
              f"baseline top-5: {C.pct(E['baseline_popularity']['top5'])}", "activity"),
             ("Roles to choose from", f"{c['n_roles_recommendable']:,}", "specific titles (broad / one-employer excluded)", "briefcase")]
    for col, t in zip(cols, tiles):
        with col:
            C.show(C.stat(*t))

    main, side = st.columns([1.65, 1], gap="medium")
    with main:
        body = "".join(
            f'<tr class="{"best" if key == best else ""}"><td>{C.esc(name)}{" " + C.badge("default", "accent") if key == best else ""}</td>'
            f'<td class="n">{C.pct(r["all_skills"]["top1"], 1)}</td><td class="n">{C.pct(r["all_skills"]["top5"], 1)}</td>'
            f'<td class="n">{C.pct(r["all_skills"]["top10"], 1)}</td><td class="n">{C.pct(r["six_skills"]["top1"], 1)}</td>'
            f'<td class="n">{C.pct(r["six_skills"]["top5"], 1)}</td></tr>' for name, r, key in rows)
        bp = E["baseline_popularity"]
        body += (f'<tr><td class="jf-muted">Baseline: most common roles</td><td class="n jf-muted">{C.pct(bp["top1"], 1)}</td>'
                 f'<td class="n jf-muted">{C.pct(bp["top5"], 1)}</td><td class="n jf-muted">{C.pct(bp["top10"], 1)}</td><td></td><td></td></tr>')
        C.show(C.card(
            C.h("Evaluation on held-out postings", "activity", f"train {C.compact(E['n_train'])} · test {E['n_test']:,}")
            + f'<p class="jf-t2" style="font-size:13.5px">Before the final index was built, {E["n_test"]:,} postings were held out. '
              f'Role profiles (and the k-NN neighbour pool) were learned from the rest; each held-out posting\'s skills were then used to '
              f'predict its role among all {c["n_roles_recommendable"]:,} candidates. Both the full skill list and a realistic <b>6 random '
              f'skills</b> are tested.</p><p class="jf-t2" style="font-size:13.5px"><b>Why the hybrid is the default:</b> pure k-NN is best at '
              f'guessing a posting\'s exact title because it leans toward high-volume roles, but for a person that can surface roles with weak '
              f'skill fit. The hybrid keeps your skill fit primary and uses the nearest real postings as supporting evidence.</p>'
            + '<div style="overflow:auto"><table class="jf-table"><thead><tr><th>Ranking method</th><th class="n">Top-1</th>'
              '<th class="n">Top-5</th><th class="n">Top-10</th><th class="n">Top-1 (6 skills)</th><th class="n">Top-5 (6 skills)</th>'
              f'</tr></thead><tbody>{body}</tbody></table></div>'
            + '<p class="jf-muted" style="font-size:12.5px;margin-top:10px">Exact-title accuracy is strict: many titles are near-synonyms '
              '(“Registered Nurse” vs “Registered Nurse ICU”), so a miss is often still a sensible answer.</p>'))
        C.show(C.card(C.h("How scores are computed", "cpu") + "".join(
            f'<p style="font-size:13.5px;margin:0 0 10px"><b>{t}.</b> <span class="jf-t2">{d}</span></p>' for t, d in [
                ("Role profile", "For every role, the share of its postings that list each skill (prevalence) multiplied by the skill's "
                                 "specificity (inverse document frequency). Generic skills count, but less than distinctive ones."),
                ("Ranking", "Hybrid (default): similarity × (0.5 + 0.5 × share of votes from the 150 most similar real postings). "
                            "k-NN: the vote alone. Similarity: cosine between your specificity-weighted skills and each role profile. "
                            "Coverage: share of the role's core skills you have."),
                ("Match score (0–100)", "Similarity calibrated against reality: 80 means your skill mix is closer to the role's profile "
                                        "than 80% of real postings are to their own role's profile."),
                ("Core coverage", "The specificity-weighted share of a role's core skills (listed in ≥10% of its postings) that you have."),
                ("Learning plan", "Greedy search: each step adds the missing skill with the largest combined gain in coverage and "
                                  "similarity. “Builds on” uses lift — how much more often two skills appear together than chance."),
                ("Confidence", "High ≥ 500 postings, Medium ≥ 150, otherwise Limited data.")])))
    with side:
        facts = [("Source", c["source_file"]), ("Postings", f"{c['n_postings']:,}"), ("Mapped to a role", C.pct(c["role_coverage"])),
                 ("Raw skill spellings", f"{c['n_skill_keys_raw']:,}"), (f"Canonical skills (≥{c['min_skill_df']} postings)", f"{c['n_skills']:,}"),
                 ("Roles (all / recommendable)", f"{c['n_roles']:,} / {c['n_roles_recommendable']:,}"),
                 ("Acronyms learned from data", f"{c['mined_aliases']:,}"), ("Index built", c["built_at"].replace("T", " ")[:16] + " UTC"),
                 ("Build time", f"{round(c['build_seconds'])} s")]
        C.show(C.card(C.h("Data", "database") + '<div class="jf-list">' + "".join(
            f'<div class="jf-li"><span class="t jf-muted">{C.esc(k)}</span><b class="jf-num">{C.esc(v)}</b></div>' for k, v in facts) + "</div>"))
        C.show(C.card(C.h("Pipeline", "layers") + '<ol class="jf-t2" style="font-size:13px;padding-left:18px;margin:0">'
               "<li>Titles parsed from posting URLs; company names, shifts, employment terms and seniority words removed.</li>"
               "<li>Seniority (Internship → Director+) detected from the title.</li>"
               "<li>Rare titles mapped to the longest frequent title they contain; titles posted ≥90% by one employer excluded from recommendations.</li>"
               "<li>Skill strings cleaned and merged (“Excellent communication skills” → Communication; JS → JavaScript).</li>"
               "<li>Each item typed: skill, soft skill, credential, education, experience, benefit or working condition. Only the first three drive matching.</li>"
               "<li>Profiles, co-occurrence and calibration computed; evaluation on a held-out split.</li></ol>"))
        C.show(C.card(C.h("Limitations", "alert") + '<ul class="jf-t2" style="font-size:13px;padding-left:18px;margin:0">'
               "<li>A snapshot of LinkedIn postings from early 2024, mostly US.</li>"
               "<li>Skill lists come with the dataset; their extraction method isn't verified and can miss or invent items.</li>"
               "<li>Postings describe demand, not who gets hired. No salary, location or hiring-probability data.</li>"
               "<li>Titles inferred from URLs can be imperfect; some roles are near-duplicates.</li>"
               "<li>Scores measure skill overlap — not experience depth, portfolio or network.</li></ul>"))
        C.show(C.card(C.h("Privacy", "lock") + '<p class="jf-t2" style="font-size:13px;margin:0">Resumes are parsed in memory to detect '
               'skills and are never written to disk, logged or shared. Your profile lives in this browser session; only skill ids and '
               'numbers (never resume text) are mirrored in the page URL so a refresh keeps your profile.</p>'))
