<div align="center">

# ML‑Based Job Fit Analyzer

Discover suitable career paths or skills needed for your desired job — powered by TF‑IDF and lightweight ML models.

<p>
  <a href="https://github.com/sharmaram25/ML-JobFit"><img alt="GitHub Repo" src="https://img.shields.io/badge/GitHub-ML--JobFit-181717?logo=github" /></a>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" />
  <img alt="Streamlit" src="https://img.shields.io/badge/Streamlit-1.x-FF4B4B?logo=streamlit&logoColor=white" />
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-555" />
</p>

<img src="image.png" alt="App home screen" width="100%" />

<p>
  <b>Built by <a href="#creator">Ram Sharma</a></b> • If this helps, consider ⭐ starring the repo.
</p>

</div>

## Highlights

- Two focused workflows:
  - Desired Job → Skills Needed (find key skills for a role)
  - My Profile → Career Path Suggestions (get role recommendations from your skills)
- Models: TF‑IDF over skill lists with KMeans, Nearest Neighbors (cosine), and Logistic Regression
- Visuals: Skill category distribution and a radar‑style skill‑gap chart
- One‑click CSV report of recommendations + gaps
- Fast on large CSVs via sampling and Streamlit caching
- Optional offline training with persisted artifacts for instant startup

## How it works

1. Data ingestion: The app loads `job_skills.csv` (delimiter auto‑detected) and heuristically maps columns.
   - Job title: accepts `job_title`, `title`, `role`, `position`, `designation`, or `job_link` (URLs are prettified).
   - Skills: accepts `skills`, `skill_list`, `skills_list`, `required_skills`, `keywords`, `tags`, `competencies`.
   - Optional: `industry`, `experience_level`.
2. Vectorization: TF‑IDF is built over comma/semicolon/pipe‑separated skills.
3. Modeling: Pick one in the sidebar (KMeans / NearestNeighbors / LogReg). For speed, training uses a sampled subset.
4. Recommendations: From your selected skills, the model returns top roles with match scores + skill gaps.
5. Persistence: Pre‑trained models (artifacts) are used automatically if present.

## Project structure

```
app.py                # Streamlit app (UI + logic)
train_models.py       # Offline training pipeline saving artifacts/
requirements.txt      # Dependencies
image.png             # Home screen image (used in this README)
job_skills.csv        # Your dataset (place next to app.py)
sample_job_skills.csv # Small sample for quick demo
artifacts/
  ├─ vectorizer.joblib
  ├─ kmeans.joblib
  ├─ knn.joblib
  ├─ logreg.joblib
  └─ meta.json
```

## Quickstart

1) Create a virtual environment and install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

2) Prepare data (dataset not included)

- This repo does NOT include the main dataset. Use the Kaggle dataset:
  - 1.3M Linkedin Jobs & Skills (2024): https://www.kaggle.com/datasets/asaniczka/1-3m-linkedin-jobs-and-skills-2024
- Download from Kaggle and place the relevant CSV as `job_skills.csv` next to `app.py`.
- Skills should be comma/semicolon/pipe separated inside each cell.
- Column names are detected automatically (see How it works).

3) Train (optional but recommended for production‑like startup)

Artifacts enable instant startup without training in the app.

```powershell
# Example: map URL titles and skills columns
.\.venv\Scripts\python.exe train_models.py --rows 100000 --data job_skills.csv --title-col job_link --skills-col job_skills
```

4) Run the app

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open http://localhost:8501 — if artifacts exist, the app uses them automatically.

## What’s not in this repo (and why)

- Main dataset (`job_skills.csv`): not redistributed. Please download from Kaggle and place next to `app.py`.
- Trained model artifacts (`artifacts/*.joblib`, `artifacts/meta.json`): ignored by git to keep the repo light. Regenerate locally via `train_models.py`.
- Virtual environment (`.venv/`), OS/editor files (`.vscode/`, `.idea/`, `.DS_Store`, `Thumbs.db`): ignored by `.gitignore`.
- Any secrets: none required for local usage.

## Complete setup guide

1) Clone and prepare Python

```powershell
git clone https://github.com/sharmaram25/ML-JobFit.git
cd ML-JobFit
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
```

2) Get the dataset (not included)

- Download “1.3M Linkedin Jobs & Skills (2024)” from Kaggle:
  https://www.kaggle.com/datasets/asaniczka/1-3m-linkedin-jobs-and-skills-2024
- Place the chosen CSV as `job_skills.csv` in this folder (alongside `app.py`).

3) (Recommended) Pre-train artifacts for fast startup

```powershell
# Map columns appropriately; adjust names if your CSV differs
.\.venv\Scripts\python.exe train_models.py --rows 100000 --data job_skills.csv --title-col job_link --skills-col job_skills
```

4) Run the app

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

5) Verify

- Open http://localhost:8501
- The sidebar should show “Using pre-trained models from artifacts/” if step 3 completed.

## Creator

Made with care by Ram Sharma.

- LinkedIn: https://www.linkedin.com/in/ram-sharma-20rs02
- GitHub: https://github.com/sharmaram25
- Instagram: https://www.instagram.com/ramsharma.25
- Email: mailto:sharmaram2504@gmail.com

If you find this useful, please share feedback or feature requests. PRs are welcome.

## Notes for contributors

- Keep large files (datasets/artifacts) out of the repo; `.gitignore` is configured accordingly.
- If you change public behavior, update this README and consider adding small tests or samples.

## Usage tips

- Use the sidebar to switch models, tweak K for KMeans, and control training sample size.
- In “My Profile → Career Path Suggestions,” start typing to add your skills; the app returns top roles, overlap/missing skills, a radar chart, and a downloadable CSV report.
- In “Desired Job → Skills Needed,” type or pick a role to view a curated skill list, learning resources, and category breakdown.

## Troubleshooting

- “Artifacts found on disk but failed to load”
  - Click “Clear app caches and reload” in the sidebar. This flushes Streamlit caches.
  - Ensure artifacts were created with `train_models.py` in the same environment.
- “Main dataset could not be used; falling back to sample”
  - Ensure `job_skills.csv` is next to `app.py` and isn’t locked by another program.
  - The loader auto‑detects delimiters and commonly used column names, including `job_link` for titles.
- Duplicate Plotly element ID
  - Fixed in code by passing unique `key` to charts. If you fork, keep unique keys on repeated charts.

## Tech stack

- Streamlit, pandas, scikit‑learn, plotly
- Python 3.10+ (tested on Windows with Python 3.13)

## License

This project is for demonstration and educational use.

## Dataset attribution

This project references the public Kaggle dataset “1.3M Linkedin Jobs & Skills (2024)” by asaniczka:
https://www.kaggle.com/datasets/asaniczka/1-3m-linkedin-jobs-and-skills-2024

The dataset is not redistributed here. Please download it directly from Kaggle and follow its license/terms. Place your chosen CSV as `job_skills.csv` alongside `app.py` before training or running the app.
