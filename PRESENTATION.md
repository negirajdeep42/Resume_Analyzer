# Team Presentation Guide: AI Career Skill Gap Analyzer

This guide prepares all three team members for the final presentation. Every member presents one
frontend layer, and **everyone** must be able to explain the architecture and the AI pipeline
(sections 1, 2 and 6).

Line numbers refer to the current version of each file. Open the file in VS Code and press
**Ctrl + G** to jump to a line.

---

## 1. Architecture in one picture

```
   ┌──────────────────────────┐   POST /api/analyze    ┌──────────────────────┐
   │        BROWSER           │  {resume, job_desc}    │     FLASK SERVER     │
   │                          │ ─────────────────────► │       app.py         │
   │  index.html  (Member 1)  │                        │  validate input      │
   │  style.css   (Member 2)  │ ◄───────────────────── │  call the analyzer   │
   │  app.js      (Member 3)  │     JSON result        └──────────┬───────────┘
   └──────────────────────────┘                                   │
                                                                  ▼
                       ┌──────────────────────── ai/ ─────────────────────────┐
                       │ skill_extractor.py  dictionary + regex → skills       │
                       │ similarity.py       MiniLM embeddings → similarity    │
                       │ analyzer.py         match/related/missing → score,    │
                       │                     recommendations, summary          │
                       └───────────────────────────────────────────────────────┘
```

**One-sentence explanation:** *"The browser sends the two texts to our Flask server. Python
extracts skills with a dictionary, uses a sentence-transformer AI model to find related skills and
compare the texts by meaning, calculates an explainable score, and sends JSON back. JavaScript then
draws the dashboard."*

## 2. Frontend-to-backend data flow

| Step | Where | What happens |
|---|---|---|
| 1 | `index.html` | User types or pastes into two `<textarea>`s and clicks the submit button |
| 2 | `app.js` `handleSubmit` | `event.preventDefault()` stops the page reload; `validateField()` checks both fields |
| 3 | `app.js` `requestAnalysis` | `fetch("/api/analyze", { method: "POST", body: JSON.stringify(...) })` |
| 4 | `app.py` `analyze()` | `request.get_json()`; `validate_text_field()` checks again (never trust the browser) |
| 5 | `ai/analyzer.py` `analyze()` | Extract skills, find matches, ask the AI model for related skills and context similarity |
| 6 | `ai/analyzer.py` | Compute the score, priorities, recommendations and summary as a Python `dict` |
| 7 | `app.py` | `jsonify(result)` sends it as JSON with HTTP 200 (or `{"error": ...}` with 400/422/500) |
| 8 | `app.js` `renderResults` | Builds tags, table rows and cards with `createElement` + `textContent`; shows `#results` |
| 9 | `style.css` | Classes added by JS (`tag-match`, `level-strong`, ...) give colours and layout |

## 3. Member 1: HTML (structure)

**Key message:** *"HTML gives the page meaning and structure. CSS and JavaScript build on it."*

| Topic | Where (`templates/index.html`) | What to explain |
|---|---|---|
| Page skeleton | lines 15–38, 40, 323 | `<header>`, `<nav>`, `<main>`, `<section>`, `<footer>`: semantic landmarks used by screen readers and search engines instead of plain `div`s |
| Skip link and `aria-label` | lines 12, 29 | Accessibility: keyboard users can jump straight to the content |
| Hero and steps | lines 42, 73 | `<h1>` is used once; the steps are an ordered list `<ol>` because their order matters |
| The form | line 117 | `<form id="analyze-form" novalidate>`: `novalidate` turns off the browser's pop-ups so our own messages are shown |
| Labels and inputs | lines 121–145 | `<label for="resume-input">` is linked to `<textarea id="resume-input">`. Clicking the label focuses the field, and screen readers read the label |
| Validation attributes | line 125 | `maxlength="20000"`, `required`, and `data-min-length="50"`: a custom `data-*` attribute that JavaScript reads |
| `aria-describedby` / `role="alert"` | lines 125, 130, 144 | Connects the hint and error text to the field; errors are announced automatically |
| Buttons | sample buttons and form actions | `type="submit"` vs `type="reset"` vs `type="button"` |
| Results dashboard | line 170 | `<section id="results" hidden>`: hidden until JavaScript removes `hidden`. Each card is an `<article>` |
| Score ring | line 188 | Inline `<svg>` with two `<circle>`s (track and fill) |
| Score breakdown | line 197 | `<dl>`/`<dt>`/`<dd>`: a description list of term and value pairs |
| Skills table | line 250 | `<table>` with `<thead>`, `<th scope="col">` and an empty `<tbody>` that JS fills |
| Recommendations | line 267 | Empty `<ol>` filled by JS in priority order |

**Likely questions**
- *Why not use `div` everywhere?* Semantic tags describe their content, which helps accessibility,
  SEO and code readability.
- *Why are some elements empty?* They are placeholders with `id`s that JavaScript fills with live results.
- *What is `{{ url_for(...) }}`?* Flask's template syntax (Jinja2). It builds the correct path to the CSS and JS files.

## 4. Member 2: CSS (layout and design)

**Key message:** *"One stylesheet, no framework: design variables, Grid for page layout, Flexbox
for components, and three breakpoints."*

| Topic | Where (`static/css/style.css`) | What to explain |
|---|---|---|
| Design tokens | line 22 `:root` | Colours, spacing, radius and shadows as CSS custom properties. Change `--color-accent` once and the whole theme updates |
| Buttons | line 269 `.btn` | One base class plus modifiers (`.btn-primary`, `.btn-ghost`, `.btn-lg`): reusable components |
| Grid: steps | line 441 `.steps` | `grid-template-columns: repeat(4, 1fr)` → 2 columns on tablet → 1 on phone |
| Grid: inputs | line 490 `.input-grid` | Two equal columns that stack at 768px |
| Grid: dashboard | line 659 `.dashboard-grid` | 3 columns; the summary spans 2 (`grid-column: span 2`) and the table spans all (`1 / -1`) |
| **Bug we fixed** | line 669 | Grid items default to `min-width: auto`, so the wide table pushed the phone layout off-screen. `min-width: 0` lets the table scroll inside its wrapper. A good story to tell |
| Flexbox | `.tag-list` line 970, header, buttons, stats | `display: flex; flex-wrap: wrap; gap` for rows of tags that wrap naturally |
| Score colour | line 705 `.card-score` | JavaScript adds `.level-strong/-moderate/-weak`, which changes one variable `--ring-color` |
| SVG ring animation | line 738 `.ring-fill` | `stroke-dasharray: 326.73` (circumference 2πr, r = 52). JS sets `stroke-dashoffset`; a CSS `transition` animates it |
| Status colours | line 988 onward | Green = matching, red = missing, violet = related, amber = warning or medium priority |
| Responsive | lines 1121, 1140, 1183 | `@media (max-width: 1024px / 768px / 600px)`: tablet, hamburger menu, phone |
| Accessibility | line 1226 | `prefers-reduced-motion` turns animations off for users who ask their system for less motion; visible `:focus-visible` ring |

**UI/UX decisions to mention**
- Dark navy theme with violet and blue accents: professional and easy on the eyes. Text colours
  were chosen to stay readable on the dark background.
- Colour is never the *only* signal: tags are in labelled sections ("Matching skills") and
  badges carry words ("High priority", "Missing").
- Motion is limited to the score ring, the progress bars and the spinner.
- A loading state and error boxes are always visible, so the user knows what is happening.

**Demo tip:** open DevTools (F12) → device toolbar (Ctrl + Shift + M) → switch between
iPhone, iPad and desktop widths.

## 5. Member 3: JavaScript (behaviour and integration)

**Key message:** *"JavaScript connects the page to the AI: it validates input, calls the Flask
API with `fetch`, and builds the dashboard from the JSON."*

| Topic | Where (`static/js/app.js`) | What to explain |
|---|---|---|
| Start-up | line 21 | `DOMContentLoaded`: run the code once the HTML is ready |
| Config and samples | lines 24, 55 | `API_URL`; the sample texts behind the demo buttons |
| Field objects | line 98 | Each field groups its input, counter, error and label, so one function handles both textareas |
| Safe DOM building | line 146 `createElement` | Uses `textContent`, **never** `innerHTML`, so pasted text like `<script>` cannot run (prevents XSS) |
| Character counter | line 175 | Runs on every `input` event; turns amber near the limit |
| Validation | line 193 `validateField` | Reads `data-min-length` and `maxlength` from the HTML; sets `aria-invalid` |
| Loading state | line 247 `setLoading` | Disables the button (prevents double submits) and shows the spinner and panel |
| **Fetch API** | line 259 `requestAnalysis` | `async/await`, JSON body, `AbortController` timeout, and separate messages for network errors, HTTP errors and bad JSON |
| Submit handler | line 300 `handleSubmit` | `preventDefault()` → validate → `try / catch / finally` |
| Score ring | line 353 `renderScore` | `offset = circumference × (1 − percent / 100)`, set inside `requestAnimationFrame` so CSS animates it |
| Grouping data | line 411 `renderResumeSkills` | A `Map` groups skills by category, sorted in a fixed order |
| Rendering | lines 445, 471, 497 | Table rows, recommendation cards, then focus and scroll to the results |
| Event listeners | lines 517–552 | `input`, `blur`, `submit`, `reset`, `click` (samples, menu toggle, nav links) |

**Live demo in the console (F12 → Console):**
```js
await fetch("/api/health").then(r => r.json())
```

**Likely questions**
- *Why `async/await`?* The AI analysis takes time. `await` waits for the server without freezing the page.
- *What happens if the server is down?* `fetch` rejects; we catch it and show "Could not reach the server".
- *Why validate in JS if Flask validates too?* JS gives instant feedback; Flask protects the
  server, because requests can bypass the browser.

## 6. Everyone: the AI pipeline and the backend

| Concept | Where | 20-second explanation |
|---|---|---|
| Flask routes | `app.py` lines 67–116 | `/` serves the page, `/api/health` reports status, `/api/analyze` validates and calls the analyzer |
| Backend validation | `app.py` line 42 | Empty, too short (< 50), too long (> 20,000), wrong type → HTTP 400 |
| Skill dictionary | `ai/skill_extractor.py` line 30 | 120 skills in 7 categories, 350 aliases, each with a description |
| Skill boundaries | `ai/skill_extractor.py` lines 325–335 | Regex lookarounds: `java` ≠ `javascript`, `sql` ≠ `mysql`, but `c++` and `node.js` still work |
| Extraction | `ai/skill_extractor.py` line 402 | Counts mentions and marks "nice to have" skills |
| Embeddings | `ai/similarity.py` line 85 | MiniLM turns text into 384 numbers that capture its meaning |
| Cosine similarity | `ai/similarity.py` line 108 | Normalised vectors, so a dot product gives the similarity (about 0 unrelated → 1 same meaning) |
| Related skills | `ai/analyzer.py` line 114 | Missing skill vs resume skills; ≥ 0.65 → "related" (half credit) |
| Context score | `ai/similarity.py` line 120 | Each job sentence is matched to its best resume sentence, then averaged |
| Scoring constants | `ai/analyzer.py` lines 41–54 | 70/30 weights, 0.65 threshold, half credit, 0.20–0.70 rescaling |
| Full pipeline | `ai/analyzer.py` line 235 | Extract → imply → match → relate → score → recommend → summarise |
| Fallback | `ai/similarity.py` line 46, 149 | If the model fails to load → keyword overlap, clearly labelled |

**Formula everyone should be able to write on the board:**
```
Match % = 100 × (0.70 × Skill coverage + 0.30 × Context similarity)
```
Worked example (Strong sample): coverage 12.5 / 14 = 0.893, context 0.652 → 62.5 + 19.6 = **82%**.

**Questions any member may be asked**
- *Is this real AI?* Yes. Related-skill detection and context similarity use a pre-trained
  transformer neural network (MiniLM). Skill extraction is deliberately rule-based because that
  part must be exact and explainable.
- *Did you train the model?* No. We use a pre-trained model and apply it to our task (transfer
  learning). We tuned the 0.65 threshold by measuring all 7,140 skill pairs.
- *Why not ChatGPT or an API?* That would need an API key and the internet, could cost money,
  and might give different answers for the same input. Our app is free, runs offline and is
  deterministic.
- *Does 82% mean I will get the job?* No. It measures text overlap, not proficiency or hiring chances.
- *What are the limitations?* Skills outside the dictionary are ignored, there is no
  proficiency or negation detection, and the app works on English plain text only.

## 7. Demonstration sequence (about 10–12 minutes)

| Time | Presenter | Action | Say |
|---|---|---|---|
| 0:00 | All | Title slide; introduce the team | The problem: "Which skills am I missing for this job?" |
| 0:45 | Member 3 | Show `python app.py` in the terminal; point to "AI model loaded" | The server loads the AI model at start-up |
| 1:15 | Member 1 | Landing page; scroll through hero, how-it-works and form | Semantic structure, form labels |
| 2:30 | Member 1 | Click **Analyze** with empty fields | Errors appear under both fields |
| 3:00 | Member 3 | Click **Strong match** sample → **Analyze** | Loading state → dashboard: 82%, PostgreSQL related to MySQL |
| 4:00 | All | Walk through the dashboard cards | Score breakdown, tags, table, recommendations |
| 5:00 | Member 3 | Click **Partial match** → Analyze (34%), then **Weak match** (0%) | Scores change with the actual content (not random) |
| 6:00 | Member 2 | DevTools device toolbar: phone and tablet | Grid/Flexbox, breakpoints, hamburger menu |
| 7:00 | Member 2 | Show `style.css` `:root` and `.dashboard-grid` | Design tokens and grid spans |
| 7:45 | Member 3 | Show `requestAnalysis` in `app.js` and the Network tab (F12) | The real POST request and its JSON response |
| 8:45 | Any | Show `ai/analyzer.py` constants and explain the formula | Explainable scoring |
| 9:45 | Any | Run `python -m unittest -v test_app.py` | 24 tests pass, including the 5 required scenarios |
| 10:30 | All | Limitations and future work; questions | Be honest about what the score means |

**Optional extras if time allows**
- Paste a real job posting from a job site, plus one member's resume.
- Stop the server and click Analyze to show error handling.
- Paste `<script>alert(1)</script>` into the resume to show that it is displayed as text, not run.

## 8. Pre-demo checklist

- [ ] Run the app once **with internet** beforehand, so the model is downloaded and cached
- [ ] `python -m unittest -v test_app.py` passes on the demo laptop
- [ ] Browser zoom at 100%, other tabs closed, notifications off
- [ ] `python app.py` already running, with **http://127.0.0.1:5000** open (hard-refresh with Ctrl + F5)
- [ ] VS Code open with `app.js`, `style.css`, `index.html` and `analyzer.py` in tabs
- [ ] Each member has rehearsed their section and the formula
- [ ] Backup: screenshots of the dashboard, in case the laptop or projector misbehaves
