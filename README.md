# AI Career Skill Gap Analyzer

A web application that compares a resume with a job description and shows which skills match,
which are missing, an explainable match score, and what to learn next. It uses a curated skill
dictionary for skill extraction and a Sentence-Transformer AI model
(`sentence-transformers/all-MiniLM-L6-v2`) for semantic comparison.

> Academic team project · HTML · CSS · JavaScript · Python · Flask · Sentence Transformers

---

## Table of contents

1. [Project overview](#1-project-overview)
2. [Problem statement](#2-problem-statement)
3. [Features](#3-features)
4. [Technology stack](#4-technology-stack)
5. [System architecture](#5-system-architecture)
6. [How the AI analysis works](#6-how-the-ai-analysis-works)
7. [Scoring methodology](#7-scoring-methodology)
8. [API reference](#8-api-reference)
9. [Folder structure](#9-folder-structure)
10. [Installation on Windows](#10-installation-on-windows)
11. [Running the application](#11-running-the-application)
12. [Testing](#12-testing)
13. [Troubleshooting](#13-troubleshooting)
14. [Limitations and future improvements](#14-limitations-and-future-improvements)

---

## 1. Project overview

The user pastes two pieces of plain text, their **resume** and a **job description**, and clicks
**Analyze**. The Flask backend extracts skills from both texts, compares them (exactly, and
semantically with an AI model), calculates a match percentage and returns a structured JSON
result. The frontend turns that JSON into a dashboard:

- overall match percentage (circular progress indicator) and its two components
- matching skills (green), missing skills (red) and related skills (violet, partial credit)
- skills found in the resume, grouped by category
- every skill the job requires, with its priority and status
- prioritised recommendations for what to learn
- a plain-language summary of the analysis

Everything runs locally on a normal Windows laptop. There is no database, no paid API and no API key.

## 2. Problem statement

Students and job seekers often apply for roles without knowing how well their skills fit the
requirements. Reading a job description and comparing it with your own resume by hand is slow,
and it is easy to miss a requirement or to overlook that a skill you already have (such as MySQL)
is closely related to one the job asks for (such as PostgreSQL).

This project automates that comparison in a **transparent** way: every number on the dashboard
can be traced back to the skills found and to a documented formula, so users can see *why* they
got their score and what to do about it.

## 3. Features

| Feature | Details |
|---|---|
| Two-panel input | Resume and job description text areas with live character counters and validation |
| Sample data | "Strong", "Partial" and "Weak" sample buttons for demonstrations |
| Skill extraction | 120 skills in 7 categories, recognised through 350 aliases (e.g. `postgres` becomes PostgreSQL, `k8s` becomes Kubernetes) |
| Semantic matching | The AI model detects related skills (MySQL ↔ PostgreSQL, Flask ↔ FastAPI, AWS ↔ Azure) |
| Context similarity | The AI model checks how well each job-description sentence is covered by the resume |
| Explainable score | Weighted formula; both components are shown on the dashboard |
| Priorities | Skills mentioned more often are *High* priority; "nice to have" skills are *Low* |
| Recommendations | One concrete action per missing or related skill, ordered by priority |
| Honest fallback | If the AI model cannot load, keyword matching is used and the UI clearly says so |
| Validation | On both frontend and backend: empty, too short (< 50 chars), too long (> 20,000 chars) |
| Responsive UI | Desktop, tablet and phone layouts; keyboard and screen-reader friendly |
| Consistent output | Identical inputs always produce identical results |

## 4. Technology stack

| Layer | Technology | Why |
|---|---|---|
| Structure | **HTML5** | Semantic elements (`header`, `nav`, `section`, `article`, `form`, `table`) |
| Styling | **CSS3** | Custom properties, Flexbox, Grid, media queries. No framework. |
| Behaviour | **Vanilla JavaScript** | DOM APIs, event listeners, Fetch API. No framework. |
| Backend | **Python 3 + Flask** | Small, readable web framework: one file defines all routes |
| AI / NLP | **Sentence Transformers** (`all-MiniLM-L6-v2`) | Free, about 90 MB, runs on a laptop CPU, produces 384-number sentence embeddings |
| Text processing | Python `re` (regular expressions) + a curated dictionary | Transparent and deterministic skill extraction |
| Storage | None (in memory) | Each request is processed and forgotten |

Tested with: Python 3.14.2, Flask 3.1.3, sentence-transformers 6.3.0, torch 2.15.0 (CPU), Windows 11.

## 5. System architecture

```
┌──────────────────────────────── BROWSER ────────────────────────────────┐
│  templates/index.html   static/css/style.css   static/js/app.js          │
│  (structure)            (presentation)         (behaviour)               │
│                                                                          │
│   [Resume textarea]  [Job description textarea]   [Analyze]              │
│            │  1. validate input (app.js)                                 │
│            │  2. fetch POST /api/analyze  {resume, job_description}      │
└────────────┼─────────────────────────────────────────────────────────────┘
             ▼                                              ▲
┌──────────────────────────── FLASK  (app.py) ─────────────┼───────────────┐
│  GET  /             -> index.html                         │ 6. JSON result│
│  GET  /api/health   -> server + AI model status           │               │
│  POST /api/analyze  -> 3. validate again (never trust the browser)        │
│                        4. analyzer.analyze(resume, job)                   │
└────────────┼──────────────────────────────────────────────┼───────────────┘
             ▼                                              │
┌──────────────────────────── ai/ package ─────────────────┼───────────────┐
│  skill_extractor.py   dictionary + regex  -> skills in each text          │
│  similarity.py        MiniLM embeddings + cosine similarity               │
│                       (keyword-overlap fallback if the model is missing)  │
│  analyzer.py          5. match / related / missing, score, priorities,    │
│                          recommendations, summary  ─────────────────────► │
└──────────────────────────────────────────────────────────────────────────┘
```

**Request lifecycle**

1. The user clicks **Analyze**. `app.js` validates both fields and shows a loading state.
2. `fetch()` sends `POST /api/analyze` with JSON `{ "resume": "...", "job_description": "..." }`.
3. Flask (`app.py`) validates the JSON again and returns HTTP 400 with a message if it is invalid.
4. `analyzer.analyze()` runs the AI pipeline (section 6).
5. The pipeline builds a Python dictionary with the results.
6. Flask returns it as JSON. `app.js` renders the dashboard and scrolls to it.

## 6. How the AI analysis works

### Step 1: Normalise the text
Lower-case the text, convert typographic quotes and dashes to plain characters, and turn bullet
characters into line breaks. Symbols that belong to skill names (`c++`, `c#`, `node.js`, `.net`)
are kept.

### Step 2: Extract skills with a curated dictionary (`ai/skill_extractor.py`)
Each of the 120 skills has a **canonical name**, a **category**, a list of **aliases** and a short
**description**. Every alias becomes a regular expression with *skill-aware boundaries*:

- `java` does **not** match inside `javascript`, and `sql` does **not** match inside `mysql`
- `react` does not match `react native` (a separate skill)
- the word "rest" in "the rest of the team" is **not** the skill *REST APIs*

The extractor also counts how many times each skill is mentioned and detects
**"Nice to have" / "Preferred"** sections in the job description.

### Step 3: Add implied skills
A short, explicit list adds skills that are clearly implied: MySQL → SQL, Flask → Python,
React → JavaScript, GitHub → Git, and so on. These appear with a dashed border on the dashboard
("inferred from MySQL").

### Step 4: Exact matching
**Matching skills** are the required skills that are also in the resume.

### Step 5: Semantic matching with Sentence Transformers (`ai/similarity.py`)
The model turns text into an **embedding**: a list of 384 numbers that captures its meaning.
Texts with similar meaning point in a similar direction, which is measured with **cosine similarity**:

```
cosine(a, b) = (a · b) / (|a| × |b|)        ≈ 0 for unrelated text, close to 1 for the same meaning
```

For every required skill the resume does **not** have, the model compares
`"<skill>: <description>"` against every resume skill. If the best similarity is **≥ 0.65**, the
pair is reported as a **related skill** (for example *PostgreSQL ← MySQL, 0.84*).

The threshold was chosen by measuring all 7,140 skill pairs in the dictionary. Every pair above
0.65 is a skill you could transfer to the other (MySQL/PostgreSQL 0.84, React/Vue 0.73,
AWS/Azure 0.70, Flask/FastAPI 0.70), while looser pairs fall below it (Java/Spring Boot 0.60,
Docker/Kubernetes 0.48).

### Step 6: Context similarity
Both texts are split into sentences. For each job-description sentence, the model finds the most
similar resume sentence. The average of those best scores shows how well the resume's experience
covers the job's requirements as a whole, including things that are not written as keywords.

### Step 7: Missing skills, priorities and recommendations
Required skills with neither an exact nor a related match are **missing**. Each missing or
related skill gets a recommendation built from the dictionary description plus a practical tip
for its category, with a priority:

| Priority | Rule |
|---|---|
| High | Mentioned 2 or more times in the job description |
| Medium | Mentioned once |
| Low | Only mentioned in a "nice to have" / "preferred" context |

### Fallback mode (no AI model)
If the model cannot be loaded (for example, there was no internet on the very first run), the app
still works, but:
- related-skill detection is switched off
- context similarity is replaced by **keyword overlap** (the share of the job description's
  content words that also appear in the resume)
- the response contains `"analysis_mode": "keyword_fallback"` and a warning, and the dashboard
  shows an amber badge. The fallback is **never** presented as semantic AI.

## 7. Scoring methodology

```
weight(skill)   = 1.0 for required skills, 0.5 for "nice to have" skills
credit(skill)   = 1.0 if matching, 0.5 if related, 0.0 if missing

Skill coverage  = Σ (weight × credit) / Σ weight

Context score   = (average best sentence similarity − 0.20) / (0.70 − 0.20), clamped to 0…1

Match %         = round( 100 × (0.70 × Skill coverage + 0.30 × Context score) )
```

**Why these numbers?**
- **70 / 30 split:** concrete skills are the most objective evidence, so they carry most of the
  weight. Context similarity adds credit for relevant experience described in sentences.
- **Half credit for related skills:** knowing MySQL makes learning PostgreSQL faster, but it is
  not the same skill.
- **Context rescaling:** MiniLM similarities between texts in the same domain rarely fall below
  about 0.20 or rise above about 0.70, so that range is stretched to 0–100% to make it readable.

**Match levels:** ≥ 75% *Strong match* · 50–74% *Moderate match* · < 50% *Weak match*

### Worked example (the "Strong match" sample)

The job mentions 15 skills: 13 required and 2 nice-to-have (Kubernetes, CI/CD).

| Item | Value |
|---|---|
| Total weight | 13 × 1.0 + 2 × 0.5 = **14.0** |
| Earned | 12 matching required skills × 1.0 + PostgreSQL (related to MySQL) × 0.5 = **12.5** |
| Skill coverage | 12.5 / 14.0 = **0.893** |
| Raw context similarity | 0.526 → (0.526 − 0.20) / 0.50 = **0.652** |
| Match % | 100 × (0.70 × 0.893 + 0.30 × 0.652) = 62.5 + 19.6 = **82%** |

### What the score does **not** mean
- It measures **text overlap**, not proficiency. Listing a skill does not prove expertise.
- It is **not** a hiring probability. Recruiters weigh many factors this tool cannot see.
- Semantic similarity shows that two pieces of text are *related*, not that a person can do the job.

## 8. API reference

### `POST /api/analyze`

Request:
```json
{ "resume": "Resume text (50–20,000 characters)", "job_description": "Job text (50–20,000 characters)" }
```

Successful response (`200`), shortened:
```json
{
  "match_percentage": 82,
  "match_level": "Strong match",
  "analysis_mode": "semantic",
  "score_breakdown": {
    "skill_coverage": 0.8929,
    "context_similarity": 0.6516,
    "context_similarity_raw": 0.5258,
    "weights": { "skill_coverage": 0.7, "context_similarity": 0.3 },
    "related_skill_threshold": 0.65,
    "formula": "match % = 100 x (0.70 x skill coverage + 0.30 x context similarity)"
  },
  "matching_skills": ["AWS", "Code Review", "Docker", "Flask", "..."],
  "related_skills": [{ "required": "PostgreSQL", "resume_skill": "MySQL", "similarity": 0.84 }],
  "missing_skills": ["CI/CD", "Kubernetes"],
  "resume_skills": [{ "name": "SQL", "category": "Databases", "inferred_from": [] }],
  "required_skills": [{ "name": "Kubernetes", "category": "Cloud & DevOps", "mentions": 1,
                        "optional": true, "priority": "Low", "status": "missing" }],
  "recommendations": [{ "skill": "PostgreSQL", "category": "Databases", "priority": "High",
                        "type": "build_on_related", "reason": "...", "action": "..." }],
  "analysis_summary": "Strong match: your resume matches 82% of this job's skill profile. ...",
  "warnings": []
}
```

Errors always have the form `{ "error": "message" }`:

| Status | When |
|---|---|
| 400 | Body is not JSON; a field is missing, not text, empty, shorter than 50 or longer than 20,000 characters |
| 413 | Request body larger than 100 KB |
| 422 | Valid input, but no recognisable technical skills in the job description |
| 500 | Unexpected server error (details are logged on the server, never sent to the browser) |

### `GET /api/health`
```json
{ "status": "ok", "limits": { "min_characters": 50, "max_characters": 20000 },
  "engine": { "ready": true, "mode": "semantic", "model": "sentence-transformers/all-MiniLM-L6-v2" } }
```

## 9. Folder structure

```
career-skill-gap-analyzer/
├── app.py                  Flask app: routes, input validation, error handlers
├── requirements.txt        Python dependencies (flask, sentence-transformers)
├── README.md               This file
├── PRESENTATION.md         Team presentation guide (architecture, code tour, demo script)
├── test_app.py             24 automated tests (unittest)
├── ai/
│   ├── __init__.py         Marks ai/ as a Python package
│   ├── skill_extractor.py  Skill dictionary, text normalisation, regex extraction
│   ├── similarity.py       Model loading, embeddings, cosine similarity, keyword fallback
│   └── analyzer.py         Full pipeline, scoring formula, recommendations, summary
├── templates/
│   └── index.html          The single page (semantic HTML)
└── static/
    ├── css/style.css       All styling: theme variables, Grid/Flexbox layout, breakpoints
    └── js/app.js           Validation, Fetch API call, dashboard rendering
```

## 10. Installation on Windows

**Prerequisites:** Python 3.10 or newer (tested with 3.14). Check in a terminal:

```powershell
python --version
```

If Python is missing, install it from https://www.python.org/downloads/ and tick
**"Add python.exe to PATH"** during installation.

**Install the project** (PowerShell, from the folder that contains `career-skill-gap-analyzer`):

```powershell
cd career-skill-gap-analyzer
python -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

- `python -m venv venv` creates an isolated Python environment in the `venv` folder.
- `venv\Scripts\activate` switches the terminal to that environment; you will see `(venv)` in the prompt.
- The install downloads PyTorch (CPU version) and the other packages. It can take several minutes.
- On the **first run** the AI model (about 90 MB) is downloaded automatically and cached in
  `%USERPROFILE%\.cache\huggingface`. After that the app works offline.

> Using Command Prompt instead of PowerShell? The activation command is `venv\Scripts\activate.bat`.

## 11. Running the application

```powershell
cd career-skill-gap-analyzer
venv\Scripts\activate
python app.py
```

Wait for these lines:

```
INFO AI model loaded.
 * Running on http://127.0.0.1:5000
```

Open **http://127.0.0.1:5000** in your browser. Click a **"Try a sample"** button and then
**Analyze**, or paste your own text. Stop the server with **Ctrl + C**.

Optional: enable Flask's debug mode (auto-reload while editing):
```powershell
$env:FLASK_DEBUG = "1"
python app.py
```

## 12. Testing

### Automated tests

```powershell
venv\Scripts\activate
python -m unittest -v test_app.py
```

Expected result: `Ran 24 tests ... OK`. This takes about 30 seconds because the AI model is
loaded once.

### The five required test scenarios

The sample texts are fictional and live in `test_app.py`. The same texts are behind the
"Try a sample" buttons in the UI.

| # | Scenario | Input | Expected behaviour | Actual result |
|---|---|---|---|---|
| 1 | Strong match | Backend developer resume (Python, Flask, MySQL, Docker, AWS...) vs Junior Backend Developer job | High score, most skills matched, PostgreSQL detected as related to MySQL | **82%** Strong match. 12 matching, 1 related, 2 missing (both nice-to-have) |
| 2 | Weak match | Graphic designer resume (Photoshop, Figma, typography) vs the same job | Very low score, no matching skills, a recommendation for every gap | **0%** Weak match. 0 matching, 15 missing, 15 recommendations |
| 3 | Missing several skills | Frontend developer resume (HTML, CSS, JavaScript, React, Git) vs the same job | Some matches; core backend skills missing; High-priority gaps listed first | **34%** Weak match. Matches Git, GitHub, REST APIs, JSON and Code Review; missing Python, SQL, PostgreSQL, Docker and more |
| 4 | Empty resume | `""` + valid job description | No analysis; clear error | HTTP **400** `"Resume cannot be empty."` (the browser shows the same message under the field) |
| 5 | Empty job description | Valid resume + `""` | No analysis; clear error | HTTP **400** `"Job description cannot be empty."` |

The suite also checks: too-short and too-long text, wrong types, non-JSON bodies, a job
description with no technical skills (422), identical output for identical input,
strong > partial > weak score ordering, the labelled keyword fallback, and tricky skill
extraction cases (Java vs JavaScript, C/C++, React vs React Native...).

### Manual browser checklist

1. **Strong match** sample → about 82%, green ring, PostgreSQL shown under *Related skills*.
2. **Weak match** sample → 0%, red ring, 15 recommendations.
3. Click **Analyze** with empty fields → red messages under both fields.
4. Stop the server, click **Analyze** → "Could not reach the server..." message.
5. Narrow the window below 768px → the hamburger menu appears; panels stack.

### Testing the API from the terminal

```powershell
curl.exe http://127.0.0.1:5000/api/health
curl.exe -X POST http://127.0.0.1:5000/api/analyze -H "Content-Type: application/json" -d '{\"resume\": \"Python developer. Skills: Python, Flask, MySQL, Docker, Git. Built REST APIs with Flask.\", \"job_description\": \"We need a backend engineer with Python, PostgreSQL, Docker and Kubernetes to build REST APIs.\"}'
```

## 13. Troubleshooting

| Problem | Fix |
|---|---|
| `pip` is not recognized | Use `python -m pip ...` instead of `pip ...` |
| `venv\Scripts\activate` is blocked ("running scripts is disabled") | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or use Command Prompt with `venv\Scripts\activate.bat` |
| Dashboard shows the amber "Keyword fallback" badge | The model could not be downloaded or loaded. Connect to the internet, restart `python app.py`, and check `http://127.0.0.1:5000/api/health` for the reason |
| Warning about "symlinks" when the model loads | Harmless on Windows; the model cache just uses a little more disk space |
| PyTorch fails to install | Install Python 3.12 from python.org, then recreate the venv with `py -3.12 -m venv venv` |
| `Address already in use` / port 5000 busy | Close the other server (Ctrl + C in its terminal) or change `port=5000` at the bottom of `app.py` |
| Page looks unstyled or old after changes | Hard-refresh the browser with **Ctrl + F5** |

## 14. Limitations and future improvements

### Limitations
- **Dictionary coverage:** only the 120 skills in the dictionary are recognised. A skill that is
  not in it (for example a niche tool) is ignored in both texts.
- **No proficiency measurement:** "Python" in a skills list counts the same as five years of
  Python experience.
- **Soft skills are not analysed:** communication, leadership and teamwork are out of scope.
- **Context is simplified:** a sentence like "no experience with Docker" would still count as a
  Docker mention.
- **English only**, and the model was trained on general text rather than resumes specifically.
- **Plain text only:** PDF and DOCX resumes must be copied and pasted.
- The thresholds (0.65 related-skill cut-off, 70/30 weights, 0.20–0.70 context range) were tuned
  on a small set of examples, not validated on a large labelled dataset.

### Future improvements
- PDF / DOCX upload with text extraction
- Let users add custom skills, or learn new skills from many job descriptions
- Detect negation ("no experience with...") and years of experience
- Soft-skill analysis
- Links to free learning resources for each recommendation
- Compare one resume against several job descriptions at once
- Export the report as PDF
- Save analysis history (would require adding a database)
- Validate the scoring against recruiter judgements on a labelled dataset
#   R e s u m e _ A n a l y z e r  
 