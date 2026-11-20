<div align="center">

# JobFit — Career Intelligence

**Know exactly where you fit in the job market — and what to learn next.**

Evidence-based career matching, skill-gap analysis and learning plans built on 1.3M real job postings.

<p>
  <a href="https://github.com/sharmaram25/ML-JobFit"><img alt="GitHub Repo" src="https://img.shields.io/badge/GitHub-ML--JobFit-181717?logo=github" /></a>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" />
  <img alt="Streamlit" src="https://img.shields.io/badge/Streamlit-app-FF4B4B?logo=streamlit&logoColor=white" />
  <img alt="Tests" src="https://img.shields.io/badge/tests-96%20passing-2fbf71" />
</p>

<img src="docs/screenshots/overview.png" alt="JobFit overview" width="100%" />

<p><b>Built by <a href="#creator">Ram Sharma</a></b> • If this helps, consider ⭐ starring the repo.</p>

</div>

---

## What it does

| Page | |
|---|---|
| **My Profile** | Upload a resume (PDF, DOCX, TXT) or paste text. Skills, education and years of experience are detected, each with the sentence it was found in, and you review them before anything is added. Add more skills from 20k suggestions or type any skill (abbreviations like *JS*, *K8s*, *EHR* are understood). Related-skill suggestions come from co-occurrence in real postings. |
| **Career Matches** | Roles ranked for your profile with a calibrated 0–100 match, core-skill coverage, the skills driving each match, the most valuable gaps, education/experience fit and a confidence badge. Choose the ranking method (each shows its tested accuracy), filter by field and data confidence, explore an opportunity map, open a skill-gap radar per role, and download CSV/JSON. |
| **Learning Plan** | For a target role: missing skills in the order that closes your gap fastest, which of your existing skills each one *builds on*, a progress chart, quick wins, credentials to consider and learning links. Click **I have this** and the plan recalculates. |
| **Job Description Match** | Paste a job ad: required vs. preferred skills, your coverage, the education/experience it asks for, the role it most resembles, skills usually expected but missing from the ad, and resume keywords you should add. |
| **Role Explorer** | For ~2,900 roles: what employers ask for (filterable by seniority), your gap radar, how requirements change from junior to senior, skill-category distribution, education and experience distributions, credentials, benefits, working conditions, who posts the jobs, similar roles, learning resources and real example postings. |
| **Skill Explorer** | Demand for any of 86k canonical skills, the roles that rely on it most, and what it is usually paired with. |
| **Compare Roles** | Up to four roles side by side: skill-demand heatmap, role-to-role similarity and your fit for each. |
| **Market Insights** | Most requested skills, soft skills, credentials, benefits, seniority and education mix, signature skills of the largest roles, and a dataset snapshot. |
| **Method & Accuracy** | A live model card: data, pipeline, scoring formulas, held-out evaluation of every ranking method, limitations and privacy. |
| **My Report** | Your profile, matches and plan as a downloadable Markdown report, plus CSV and JSON. |

Your profile is kept in the browser session and mirrored in the page URL (skill ids and numbers only — never resume text), so a refresh or a bookmarked link keeps it.

<table>
<tr>
<td><img src="docs/screenshots/matches.png" alt="Career matches" /></td>
<td><img src="docs/screenshots/role.png" alt="Role explorer" /></td>
</tr>
<tr>
<td><img src="docs/screenshots/plan.png" alt="Learning plan" /></td>
<td><img src="docs/screenshots/jd.png" alt="Job description match" /></td>
</tr>
</table>

## Why you can trust the numbers

* **Validated on held-out data.** Before the final index is built, 20,000 postings are held out. Role profiles (and the nearest-neighbour pool) are learned from the rest; each held-out posting's skills are then used to predict its role among 2,448 candidate roles. Every ranking method in the app is evaluated this way.
* **Calibrated, explainable scores.** A match of 80 means *your skill mix is closer to the role's profile than 80% of real postings are to their own role*. Every match shows which of your skills drive it and which gaps matter most.
* **Confidence shown everywhere.** Each role carries its posting count and a confidence badge (High ≥ 500, Medium ≥ 150, otherwise Limited data).
* **Honest about scope.** Scores measure skill overlap with postings — not salary, location or hiring odds.

Results from the current index (1,294,296 postings), right role in the top 5:

| Ranking method | Full skill list | 6 random skills (what a person typically enters) |
|---|---|---|
| **Fit + market evidence (hybrid, default)** | 68.5% | 51.4% |
| Nearest real postings (k-NN) | 61.4% | 52.1% |
| Profile similarity | 58.1% | 41.3% |
| Blend (similarity + coverage) | 50.9% | 36.7% |
| Core skill coverage | 39.6% | 27.4% |
| Baseline: guess the most common roles | 10.6% | — |

The default is the **hybrid**. Pure k-NN is best at guessing a posting's exact title because it leans toward high-volume roles, but for a person that can surface roles with weak skill fit; the hybrid keeps fit primary and uses the nearest real postings as supporting evidence. Exact-title accuracy is strict — many titles are near-synonyms ("Registered Nurse" vs "Registered Nurse ICU").

## How it works

```
job_skills.csv ──► normalize ──► roles & skills ──► profiles ──► evaluate ──► index (~20 MB)
   1.3M rows        titles,        2,942 roles      prevalence    held-out     loaded by the
                    skills,        86k skills       × IDF,        split        app in ~2 s
                    seniority                       co-occurrence
```

1. **Title normalization.** Titles are parsed from posting URLs; company names, shifts, employment terms and fluff are removed and abbreviations expanded (`travel rn er trauma` → *Registered Nurse ER Trauma*). Seniority (Internship → Director+) is detected from the title. Rare titles are mapped to the longest frequent title they contain; titles posted ≥90% by one employer stay browsable but aren't recommended.
2. **Skill normalization.** 2.5M raw spellings are merged into canonical skills (`Excellent communication skills` → *Communication*, `JS` → *JavaScript*); acronyms are learned from the data (`Applied Behavior Analysis (ABA)`).
3. **Skill typing.** Each item is a skill, soft skill, credential, education, experience requirement, benefit or working condition. Only the first three drive matching; the rest are reported separately.
4. **Role profiles.** For each role, the share of its postings listing each skill, weighted by specificity (IDF) — overall and per seniority level.
5. **Matching.** Cosine similarity between your specificity-weighted skills and each role profile, boosted by votes from the 150 most similar real postings, and calibrated against real postings.
6. **Learning plan.** Greedy search for the largest combined gain in coverage and similarity; *builds on* uses co-occurrence lift.
7. **Free-text extraction.** Resumes and job ads are matched against the vocabulary with precision guards (ambiguous words such as "excel at" vs *Excel*, boilerplate words, job titles, section headers); every hit keeps its evidence snippet.

## Run it

```powershell
git clone https://github.com/sharmaram25/ML-JobFit.git
cd ML-JobFit
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The built index (`artifacts/jobfit_index.joblib`) is included, so the app runs immediately — locally or on Streamlit Community Cloud (main file: `app.py`).

### Rebuild the index from the raw data

Download `job_skills.csv` from the Kaggle dataset
[1.3M LinkedIn Jobs & Skills (2024)](https://www.kaggle.com/datasets/asaniczka/1-3m-linkedin-jobs-and-skills-2024),
place it in the project folder and run (about 6 minutes):

```powershell
python -m jobfit build
```

Options: `--data <csv> --rows N --out artifacts --title-col C --link-col C --skills-col C --company-col C`. Columns are auto-detected: a title column or a URL column (titles and companies are parsed from it) plus a comma/semicolon/pipe-separated skills column. A small synthetic demo dataset is included: `python -m jobfit build --data sample_job_skills.csv`.

## Project structure

```
app.py               Streamlit entry point (navigation, sidebar, theme)
jobfit/
  normalize.py       title & skill canonicalization, seniority, skill types/categories
  taxonomy.py        curated aliases, type patterns, categories, job boards (pure data)
  build.py           offline pipeline: CSV → index + evaluation + model card
  engine.py          matching, role/skill profiles, plans, comparisons, JD analysis
  extract.py         skill / education / experience extraction from resumes and job ads
  documents.py       PDF / DOCX / TXT → text (in memory)
  synthetic.py       synthetic demo/test data
  ui/                Streamlit pages, components, charts, theme, session state
artifacts/           built index + model card
tests/               96 tests: normalization, extraction, engine, documents, every UI page
```

## Testing

```powershell
pip install pytest
python -m pytest
```

The suite builds a real index from synthetic postings and renders every Streamlit page headlessly (with and without a profile), including the job-description analysis and "I have this" flows.

## Privacy

Resumes are parsed in memory to detect skills and are never written to disk, logged or shared. Your profile lives in your browser session; only skill ids and numbers are mirrored in the URL.

## Limitations

* A snapshot of LinkedIn postings from early 2024, mostly US-based.
* Skill lists come with the dataset; their extraction method isn't verified here and can miss or invent items.
* Postings describe demand, not who gets hired. No salary, location or hiring-probability data is used.
* Titles inferred from URLs can be imperfect; some roles are near-duplicates.

## Creator

Made with care by Ram Sharma.

- LinkedIn: https://www.linkedin.com/in/ram-sharma-20rs02
- GitHub: https://github.com/sharmaram25
- Instagram: https://www.instagram.com/ramsharma.25
- Email: mailto:sharmaram2504@gmail.com

Feedback and pull requests are welcome.

## License

This project is for demonstration and educational use.

## Dataset attribution

Built from the public Kaggle dataset “1.3M Linkedin Jobs & Skills (2024)” by asaniczka:
https://www.kaggle.com/datasets/asaniczka/1-3m-linkedin-jobs-and-skills-2024

The raw dataset is not redistributed here; the committed index contains derived statistics and a sample of postings with their skill lists and links. Follow the dataset's license and terms when reusing it.
