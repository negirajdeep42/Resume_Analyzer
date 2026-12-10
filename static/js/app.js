/* ==========================================================================
   AI Career Skill Gap Analyzer - frontend logic (vanilla JavaScript)
   --------------------------------------------------------------------------
   Contents
     1. Configuration and sample data
     2. DOM references
     3. Small helpers
     4. Character counters and validation
     5. Navigation, samples and reset
     6. Talking to the backend (Fetch API)
     7. Rendering the results dashboard
     8. Event listeners (wiring everything together)

   Security note: everything coming from the user or the server is inserted
   with textContent (never innerHTML), so pasted text can never inject HTML
   or scripts into the page.
   ========================================================================== */

"use strict";

document.addEventListener("DOMContentLoaded", () => {

    /* 1. Configuration and sample data ---------------------------------- */
    const API_URL = "/api/analyze";
    const REQUEST_TIMEOUT_MS = 60000;          // first run may need to load the AI model
    const RING_CIRCUMFERENCE = 2 * Math.PI * 52; // matches r="52" in the SVG (326.73)

    // Display order for the "skills found in your resume" groups (same as backend).
    const CATEGORY_ORDER = [
        "Programming Languages", "Web Development", "Databases", "Frameworks & Libraries",
        "Cloud & DevOps", "AI/ML & Data", "Developer Tools & Practices",
    ];

    // Fictional sample texts for demonstrations.
    const SAMPLE_JOB = `Junior Backend Developer (Python)

We are looking for a junior backend developer to join our product team.

Responsibilities:
- Design and build REST APIs using Python and Flask
- Write efficient SQL queries and design PostgreSQL database schemas
- Write unit tests and take part in code reviews
- Deploy services with Docker on AWS

Requirements:
- Solid knowledge of Python and object-oriented programming
- Experience with SQL and relational databases such as PostgreSQL
- Familiarity with Git and GitHub
- Understanding of REST API design and JSON

Nice to have:
- Kubernetes
- CI/CD pipelines`;

    const SAMPLES = {
        strong: {
            resume: `Aarav Mehta - Backend Developer
Summary: Computer science graduate who builds backend services in Python.
Skills: Python, Flask, Django, SQL, MySQL, Docker, Git, GitHub, REST APIs, JSON, pytest, AWS
Experience:
- Built a REST API with Flask and MySQL for a college event management system used by 2,000 students
- Wrote unit tests with pytest and reviewed pull requests from teammates
- Containerised the application with Docker and deployed it on AWS EC2
- Designed relational database schemas and optimised slow SQL queries
Projects: Library management system using object-oriented programming in Python.`,
            job: SAMPLE_JOB,
        },
        partial: {
            resume: `Kabir Singh - Frontend Developer
Summary: Frontend developer who builds responsive websites.
Skills: HTML, CSS, JavaScript, React, Git, GitHub, Figma
Experience:
- Built responsive single-page applications in React that consume JSON from REST APIs
- Used Git and GitHub for version control and code reviews
- Improved page load speed by 30% by optimising images and bundles`,
            job: SAMPLE_JOB,
        },
        weak: {
            resume: `Riya Sharma - Graphic Designer
Summary: Creative designer with three years of experience in branding and print media.
Skills: Adobe Photoshop, Illustrator, Figma, typography, colour theory, Canva
Experience:
- Designed brand identities, posters and social media creatives for small businesses
- Created wireframes and UI mockups in Figma for a mobile app
- Collaborated with marketing teams on campaign visuals`,
            job: SAMPLE_JOB,
        },
    };

    /* 2. DOM references --------------------------------------------------- */
    const form = document.getElementById("analyze-form");
    const analyzeButton = document.getElementById("analyze-button");
    const formError = document.getElementById("form-error");
    const loadingPanel = document.getElementById("loading-panel");

    // Each input field with its counter and error element, so the same
    // functions can handle both text areas.
    const fields = [
        {
            input: document.getElementById("resume-input"),
            counter: document.getElementById("resume-count"),
            error: document.getElementById("resume-error"),
            label: "Resume",
        },
        {
            input: document.getElementById("job-input"),
            counter: document.getElementById("job-count"),
            error: document.getElementById("job-error"),
            label: "Job description",
        },
    ];

    const results = {
        section: document.getElementById("results"),
        title: document.getElementById("results-title"),
        modeBadge: document.getElementById("mode-badge"),
        warnings: document.getElementById("results-warnings"),
        scoreCard: document.querySelector(".card-score"),
        scoreRing: document.getElementById("score-ring"),
        ringFill: document.getElementById("ring-fill"),
        scoreValue: document.getElementById("score-value"),
        matchLevel: document.getElementById("match-level"),
        coverageValue: document.getElementById("coverage-value"),
        coverageBar: document.getElementById("coverage-bar"),
        contextValue: document.getElementById("context-value"),
        contextBar: document.getElementById("context-bar"),
        summary: document.getElementById("analysis-summary"),
        statMatching: document.getElementById("stat-matching"),
        statRelated: document.getElementById("stat-related"),
        statMissing: document.getElementById("stat-missing"),
        matching: document.getElementById("matching-skills"),
        missing: document.getElementById("missing-skills"),
        relatedTitle: document.getElementById("related-title"),
        related: document.getElementById("related-skills"),
        resumeSkills: document.getElementById("resume-skills"),
        requiredSkills: document.getElementById("required-skills"),
        recommendations: document.getElementById("recommendations"),
    };

    const navToggle = document.getElementById("nav-toggle");
    const siteNav = document.getElementById("site-nav");

    /* 3. Small helpers ---------------------------------------------------- */

    /** Create an element with an optional class name and text content. */
    function createElement(tag, className, text) {
        const element = document.createElement(tag);
        if (className) element.className = className;
        if (text !== undefined) element.textContent = text;
        return element;
    }

    /** Fill a <ul> with skill tags, or show a friendly empty message. */
    function renderTagList(listElement, skills, tagClass, emptyMessage) {
        listElement.replaceChildren();
        if (skills.length === 0) {
            listElement.appendChild(createElement("li", "empty-state", emptyMessage));
            return;
        }
        skills.forEach((skill) => {
            listElement.appendChild(createElement("li", `tag ${tagClass}`, skill));
        });
    }

    function toPercent(fraction) {
        return Math.round(fraction * 100);
    }

    function prefersReducedMotion() {
        return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    }

    /* 4. Character counters and validation -------------------------------- */

    function updateCharCount(field) {
        const max = field.input.maxLength;
        const length = field.input.value.length;
        field.counter.textContent = `${length.toLocaleString()} / ${max.toLocaleString()}`;
        field.counter.classList.toggle("is-near-limit", length > max * 0.9);
    }

    function setFieldError(field, message) {
        field.error.textContent = message;
        field.input.classList.toggle("is-invalid", Boolean(message));
        field.input.setAttribute("aria-invalid", message ? "true" : "false");
    }

    /**
     * Check one field. Limits come from the HTML attributes
     * (maxlength and data-min-length), which match the backend rules.
     * Returns true if the field is valid.
     */
    function validateField(field) {
        const text = field.input.value.trim();
        const minLength = Number(field.input.dataset.minLength);
        const maxLength = field.input.maxLength;

        if (text.length === 0) {
            setFieldError(field, `${field.label} cannot be empty.`);
            return false;
        }
        if (text.length < minLength) {
            setFieldError(field, `${field.label} is too short: please add at least ${minLength} characters ` +
                                 `(currently ${text.length}).`);
            return false;
        }
        if (text.length > maxLength) {
            setFieldError(field, `${field.label} is too long: the maximum is ${maxLength.toLocaleString()} characters.`);
            return false;
        }
        setFieldError(field, "");
        return true;
    }

    function showFormError(message) {
        formError.textContent = message;
        formError.hidden = false;
    }

    function hideFormError() {
        formError.textContent = "";
        formError.hidden = true;
    }

    /* 5. Navigation, samples and reset ------------------------------------ */

    function setNavOpen(isOpen) {
        siteNav.classList.toggle("is-open", isOpen);
        navToggle.setAttribute("aria-expanded", String(isOpen));
        navToggle.setAttribute("aria-label", isOpen ? "Close navigation menu" : "Open navigation menu");
    }

    function loadSample(sampleName) {
        const sample = SAMPLES[sampleName];
        if (!sample) return;
        fields[0].input.value = sample.resume;
        fields[1].input.value = sample.job;
        fields.forEach((field) => {
            updateCharCount(field);
            setFieldError(field, "");
        });
        hideFormError();
    }

    /* 6. Talking to the backend (Fetch API) ------------------------------- */

    function setLoading(isLoading) {
        analyzeButton.disabled = isLoading;
        analyzeButton.classList.toggle("is-loading", isLoading);
        analyzeButton.querySelector(".button-label").textContent = isLoading ? "Analyzing..." : "Analyze";
        form.setAttribute("aria-busy", String(isLoading));
        loadingPanel.hidden = !isLoading;
    }

    /**
     * Send both texts to Flask and return the parsed JSON result.
     * Throws an Error with a user-friendly message on any failure.
     */
    async function requestAnalysis(resumeText, jobText) {
        // AbortController lets us give up if the server takes too long.
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

        let response;
        try {
            response = await fetch(API_URL, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ resume: resumeText, job_description: jobText }),
                signal: controller.signal,
            });
        } catch (networkError) {
            if (networkError.name === "AbortError") {
                throw new Error("The analysis took too long. Please try again.");
            }
            throw new Error("Could not reach the server. Make sure the Flask app is running " +
                            "(python app.py) and refresh the page.");
        } finally {
            clearTimeout(timeoutId);
        }

        // The backend always answers with JSON; guard against anything else.
        let data = null;
        try {
            data = await response.json();
        } catch (parseError) {
            data = null;
        }

        if (!response.ok) {
            const message = data && data.error ? data.error : `The server returned an error (HTTP ${response.status}).`;
            throw new Error(message);
        }
        if (!data || typeof data.match_percentage !== "number") {
            throw new Error("The server sent an unexpected response.");
        }
        return data;
    }

    async function handleSubmit(event) {
        event.preventDefault();               // stop the browser's normal page reload
        hideFormError();

        // Validate every field (not just the first) so all messages show at once.
        const validity = fields.map(validateField);
        const firstInvalid = fields[validity.indexOf(false)];
        if (firstInvalid) {
            firstInvalid.input.focus();
            return;
        }

        setLoading(true);
        try {
            const data = await requestAnalysis(fields[0].input.value.trim(), fields[1].input.value.trim());
            renderResults(data);
        } catch (error) {
            showFormError(error.message);
        } finally {
            setLoading(false);
        }
    }

    /* 7. Rendering the results dashboard ---------------------------------- */

    function renderModeAndWarnings(data) {
        const semantic = data.analysis_mode === "semantic";
        results.modeBadge.textContent = semantic ? "Semantic AI analysis" : "Keyword fallback (AI model unavailable)";
        results.modeBadge.className = `mode-badge ${semantic ? "mode-semantic" : "mode-fallback"}`;

        results.warnings.replaceChildren();
        (data.warnings || []).forEach((warning) => {
            results.warnings.appendChild(createElement("p", "", warning));
        });
        results.warnings.hidden = results.warnings.childElementCount === 0;
    }

    /** Animate the score number from 0 up to the final value. */
    function animateNumber(element, target) {
        if (prefersReducedMotion()) {
            element.textContent = target;
            return;
        }
        const duration = 900;
        const start = performance.now();
        function step(now) {
            const progress = Math.min((now - start) / duration, 1);
            element.textContent = Math.round(target * progress);
            if (progress < 1) requestAnimationFrame(step);
        }
        requestAnimationFrame(step);
    }

    function renderScore(data) {
        const percentage = Math.max(0, Math.min(100, data.match_percentage));
        const level = data.match_level || "";
        const levelClass = level.startsWith("Strong") ? "level-strong"
                         : level.startsWith("Moderate") ? "level-moderate" : "level-weak";

        results.scoreCard.classList.remove("level-strong", "level-moderate", "level-weak");
        results.scoreCard.classList.add(levelClass);
        results.matchLevel.textContent = level;
        results.scoreRing.setAttribute("aria-label", `Match score ${percentage} percent, ${level}`);

        // The ring: offset = full circumference (empty) -> smaller offset (filled).
        // Reset first, then set the target on the next frame so CSS animates it.
        results.ringFill.style.strokeDashoffset = RING_CIRCUMFERENCE;
        requestAnimationFrame(() => {
            results.ringFill.style.strokeDashoffset = RING_CIRCUMFERENCE * (1 - percentage / 100);
        });
        animateNumber(results.scoreValue, percentage);

        const breakdown = data.score_breakdown || {};
        const coverage = toPercent(breakdown.skill_coverage || 0);
        const context = toPercent(breakdown.context_similarity || 0);
        results.coverageValue.textContent = coverage;
        results.contextValue.textContent = context;
        results.coverageBar.style.width = "0%";
        results.contextBar.style.width = "0%";
        requestAnimationFrame(() => {
            results.coverageBar.style.width = `${coverage}%`;
            results.contextBar.style.width = `${context}%`;
        });
    }

    function renderSummary(data) {
        results.summary.textContent = data.analysis_summary;
        results.statMatching.textContent = data.matching_skills.length;
        results.statRelated.textContent = data.related_skills.length;
        results.statMissing.textContent = data.missing_skills.length;
    }

    function renderSkillLists(data) {
        renderTagList(results.matching, data.matching_skills, "tag-match",
                      "No matching skills found yet.");
        renderTagList(results.missing, data.missing_skills, "tag-missing",
                      "No missing skills. Great coverage!");

        // Related skills: "PostgreSQL  related to your MySQL (similarity 0.84)"
        results.related.replaceChildren();
        data.related_skills.forEach((item) => {
            const li = createElement("li", "related-item");
            li.appendChild(createElement("span", "tag tag-related", item.required));
            li.appendChild(document.createTextNode("related to your "));
            li.appendChild(createElement("strong", "", item.resume_skill));
            li.appendChild(createElement("span", "related-score", `(similarity ${item.similarity.toFixed(2)})`));
            results.related.appendChild(li);
        });
        results.relatedTitle.hidden = data.related_skills.length === 0;
    }

    function renderResumeSkills(skills) {
        results.resumeSkills.replaceChildren();
        if (skills.length === 0) {
            results.resumeSkills.appendChild(
                createElement("p", "empty-state", "No recognised technical skills were found in your resume."));
            return;
        }

        // Group skills by category, keeping a fixed, predictable category order.
        const groups = new Map();
        skills.forEach((skill) => {
            if (!groups.has(skill.category)) groups.set(skill.category, []);
            groups.get(skill.category).push(skill);
        });
        const categories = [...groups.keys()].sort(
            (a, b) => CATEGORY_ORDER.indexOf(a) - CATEGORY_ORDER.indexOf(b));

        categories.forEach((category) => {
            const group = createElement("div", "category-group");
            group.appendChild(createElement("h4", "category-name", category));
            const list = createElement("ul", "tag-list");
            groups.get(category).forEach((skill) => {
                const inferred = skill.inferred_from && skill.inferred_from.length > 0;
                const tag = createElement("li", `tag tag-neutral${inferred ? " tag-inferred" : ""}`, skill.name);
                if (inferred) {
                    tag.title = `Inferred from ${skill.inferred_from.join(", ")}`;
                }
                list.appendChild(tag);
            });
            group.appendChild(list);
            results.resumeSkills.appendChild(group);
        });
    }

    function renderRequiredSkills(skills) {
        const statusLabels = { matched: "Matched", related: "Related", missing: "Missing" };
        results.requiredSkills.replaceChildren();
        skills.forEach((skill) => {
            const row = document.createElement("tr");
            const nameCell = createElement("td", "", skill.name);
            if (skill.optional) {
                nameCell.appendChild(createElement("span", "related-score", " (nice to have)"));
            }
            row.appendChild(nameCell);
            row.appendChild(createElement("td", "", skill.category));

            const priorityCell = document.createElement("td");
            priorityCell.appendChild(createElement("span", `badge priority-${skill.priority.toLowerCase()}`,
                                                   skill.priority));
            row.appendChild(priorityCell);

            const statusCell = document.createElement("td");
            statusCell.appendChild(createElement("span", `badge status-${skill.status}`,
                                                 statusLabels[skill.status] || skill.status));
            row.appendChild(statusCell);

            results.requiredSkills.appendChild(row);
        });
    }

    function renderRecommendations(recommendations) {
        results.recommendations.replaceChildren();
        if (recommendations.length === 0) {
            results.recommendations.appendChild(createElement("li", "empty-state",
                "No recommendations: your resume already covers every skill this job mentions."));
            return;
        }
        recommendations.forEach((rec) => {
            const priority = rec.priority.toLowerCase();
            const item = createElement("li", `recommendation priority-border-${priority}`);

            const header = createElement("div", "recommendation-header");
            header.appendChild(createElement("h4", "recommendation-skill", rec.skill));
            header.appendChild(createElement("span", `badge priority-${priority}`, `${rec.priority} priority`));
            if (rec.type === "build_on_related") {
                header.appendChild(createElement("span", "badge status-related", "Related skill"));
            }
            header.appendChild(createElement("span", "badge badge-category", rec.category));

            item.appendChild(header);
            item.appendChild(createElement("p", "recommendation-reason", rec.reason));
            item.appendChild(createElement("p", "recommendation-action", rec.action));
            results.recommendations.appendChild(item);
        });
    }

    function renderResults(data) {
        renderModeAndWarnings(data);
        results.section.hidden = false;      // show before animating so transitions run
        renderScore(data);
        renderSummary(data);
        renderSkillLists(data);
        renderResumeSkills(data.resume_skills);
        renderRequiredSkills(data.required_skills);
        renderRecommendations(data.recommendations);

        // Move the user (and screen-reader focus) to the results.
        results.title.setAttribute("tabindex", "-1");
        results.title.focus({ preventScroll: true });
        results.section.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth" });
    }

    /* 8. Event listeners -------------------------------------------------- */

    fields.forEach((field) => {
        updateCharCount(field);
        field.input.addEventListener("input", () => {
            updateCharCount(field);
            // Clear an error as soon as the user starts fixing it.
            if (field.input.classList.contains("is-invalid")) validateField(field);
        });
        // Validate when the user leaves a field that has text in it.
        field.input.addEventListener("blur", () => {
            if (field.input.value.trim().length > 0) validateField(field);
        });
    });

    form.addEventListener("submit", handleSubmit);

    // The reset event fires before the browser clears the fields,
    // so update the counters on the next tick.
    form.addEventListener("reset", () => {
        setTimeout(() => {
            fields.forEach((field) => {
                updateCharCount(field);
                setFieldError(field, "");
            });
            hideFormError();
        }, 0);
    });

    document.querySelectorAll("[data-sample]").forEach((button) => {
        button.addEventListener("click", () => loadSample(button.dataset.sample));
    });

    navToggle.addEventListener("click", () => {
        setNavOpen(!siteNav.classList.contains("is-open"));
    });

    // Close the mobile menu after choosing a link.
    siteNav.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", () => setNavOpen(false));
    });
});
