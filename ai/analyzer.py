"""
The analysis pipeline: resume text + job description -> structured result.

Pipeline
--------
1. Extract skills from both texts with the skill dictionary (skill_extractor).
2. Add skills that are clearly implied by others (e.g. MySQL implies SQL).
3. Matching skills  = required skills that appear in the resume.
4. Related skills   = required skills NOT in the resume, but where the resume has
                      a semantically similar skill according to the AI model
                      (e.g. job wants PostgreSQL, resume has MySQL).
5. Missing skills   = everything else the job asks for.
6. Context score    = how well each job-description sentence is covered by the
                      most similar resume sentence (AI model).
7. Final score      = 70% skill coverage + 30% context similarity.
8. Recommendations  = one per missing / related skill, prioritised by how the
                      job description talks about it.

Scoring formula (all parts are returned so the result is explainable)
------------------------------------------------------------------
    weight(skill)  = 1.0 for required skills, 0.5 for "nice to have" skills
    credit(skill)  = 1.0 matching, 0.5 related, 0.0 missing
    skill_coverage = sum(weight * credit) / sum(weight)

    context        = average best cosine similarity of job sentences to resume
                     sentences, rescaled from [0.20, 0.70] to [0, 1]

    match %        = round(100 * (0.70 * skill_coverage + 0.30 * context))

The score measures overlap between two texts. It does NOT measure how good
someone is at a skill and it is NOT a hiring probability.
"""

from . import similarity
from .skill_extractor import (SKILL_INDEX, extract_skills, recommendation_text,
                              split_into_segments)

# ---------------------------------------------------------------------------
# Tunable constants (documented in the README)
# ---------------------------------------------------------------------------
WEIGHT_SKILL_COVERAGE = 0.70
WEIGHT_CONTEXT = 0.30

REQUIRED_SKILL_WEIGHT = 1.0
OPTIONAL_SKILL_WEIGHT = 0.5      # "nice to have" skills count half

RELATED_SKILL_THRESHOLD = 0.65   # min cosine similarity for a "related" skill
RELATED_SKILL_CREDIT = 0.5       # a related skill earns half the credit of a match

# Raw sentence similarities from MiniLM rarely go below ~0.2 for text in the same
# domain or above ~0.7 for a different author describing the same thing, so we
# stretch that range to 0..1 to make the context score readable.
CONTEXT_FLOOR = 0.20
CONTEXT_CEILING = 0.70

# Skills that clearly imply another skill. If a resume lists the key, the
# values are added as "inferred" resume skills. Kept deliberately small.
IMPLIED_SKILLS = {
    "MySQL": ["SQL"], "PostgreSQL": ["SQL"], "SQLite": ["SQL"],
    "SQL Server": ["SQL"], "Oracle Database": ["SQL"],
    "Django": ["Python"], "Flask": ["Python"], "FastAPI": ["Python"],
    "Pandas": ["Python"], "NumPy": ["Python"], "Scikit-learn": ["Python"],
    "React": ["JavaScript"], "Vue.js": ["JavaScript"], "Angular": ["TypeScript"],
    "Node.js": ["JavaScript"], "Express.js": ["Node.js", "JavaScript"],
    "Next.js": ["React", "JavaScript"], "TypeScript": ["JavaScript"],
    "Spring Boot": ["Java"], "Laravel": ["PHP"], "Ruby on Rails": ["Ruby"],
    "Flutter": ["Dart"], "GitHub": ["Git"], "GitLab": ["Git"],
    "MongoDB": ["NoSQL"], "Cassandra": ["NoSQL"], "DynamoDB": ["NoSQL"],
    "Tailwind CSS": ["CSS"], "Bootstrap": ["CSS"], "Sass": ["CSS"],
}

PRIORITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}


class AnalysisError(ValueError):
    """Raised when valid input still cannot be analysed (returned as HTTP 422)."""


def get_engine_status():
    """Status of the AI engine for /api/health."""
    return similarity.get_status()


def warm_up():
    """Load the AI model at server start so the first analysis is fast."""
    similarity.load_model()


# ---------------------------------------------------------------------------
# Pipeline steps
# ---------------------------------------------------------------------------
def _add_implied_skills(resume_skills):
    """Add skills implied by others, marking them with 'inferred_from'."""
    for source_name in sorted(resume_skills):
        for implied_name in IMPLIED_SKILLS.get(source_name, []):
            if implied_name in resume_skills and "inferred_from" not in resume_skills[implied_name]:
                continue  # the resume already mentions it directly
            entry = resume_skills.setdefault(implied_name, {
                "name": implied_name,
                "category": SKILL_INDEX[implied_name]["category"],
                "description": SKILL_INDEX[implied_name]["description"],
                "mentions": 0,
                "optional": False,
                "inferred_from": [],
            })
            entry["inferred_from"].append(source_name)


def _skill_embedding_text(name):
    """Text given to the AI model for one skill: name plus a short description."""
    return f"{name}: {SKILL_INDEX[name]['description']}"


def _find_related_skills(unmatched_required, resume_skill_names):
    """
    For each required skill the resume lacks, find the most similar resume skill
    with the AI model. Keep it only if the cosine similarity >= threshold.
    """
    if not unmatched_required or not resume_skill_names:
        return []
    matrix = similarity.similarity_matrix(
        [_skill_embedding_text(n) for n in unmatched_required],
        [_skill_embedding_text(n) for n in resume_skill_names],
        use_cache=True,
    )
    related = []
    for row, required_name in enumerate(unmatched_required):
        best_col = int(matrix[row].argmax())
        score = float(matrix[row][best_col])
        if score >= RELATED_SKILL_THRESHOLD:
            related.append({
                "required": required_name,
                "resume_skill": resume_skill_names[best_col],
                "similarity": round(score, 2),
            })
    return related


def _context_similarity(resume_text, job_text, semantic):
    """
    Returns (score 0..1, raw value). Semantic mode uses sentence embeddings,
    fallback mode uses keyword overlap.
    """
    if not semantic:
        raw = similarity.keyword_overlap(job_text, resume_text)
        return raw, raw

    job_segments = split_into_segments(job_text) or [job_text.lower()]
    resume_segments = split_into_segments(resume_text) or [resume_text.lower()]
    raw = similarity.average_best_match(job_segments, resume_segments)
    scaled = (raw - CONTEXT_FLOOR) / (CONTEXT_CEILING - CONTEXT_FLOOR)
    return round(min(max(scaled, 0.0), 1.0), 4), raw


def _priority(job_skill):
    """High = mentioned 2+ times, Medium = once, Low = only 'nice to have'."""
    if job_skill["optional"]:
        return "Low"
    return "High" if job_skill["mentions"] >= 2 else "Medium"


def _priority_reason(job_skill):
    if job_skill["optional"]:
        return "Listed as a nice-to-have / preferred skill."
    times = job_skill["mentions"]
    return f"Mentioned {times} time{'s' if times != 1 else ''} in the job description."


def _build_recommendations(job_skills, missing, related):
    recommendations = []
    for name in missing:
        recommendations.append({
            "skill": name,
            "category": job_skills[name]["category"],
            "priority": _priority(job_skills[name]),
            "type": "learn",
            "reason": _priority_reason(job_skills[name]),
            "action": recommendation_text(name),
        })
    for item in related:
        name = item["required"]
        recommendations.append({
            "skill": name,
            "category": job_skills[name]["category"],
            "priority": _priority(job_skills[name]),
            "type": "build_on_related",
            "reason": (f"{_priority_reason(job_skills[name])} You already know "
                       f"{item['resume_skill']}, which is closely related."),
            "action": (f"Build on your {item['resume_skill']} experience: {recommendation_text(name)} "
                       f"Mention the transferable experience on your resume."),
        })
    recommendations.sort(key=lambda r: (PRIORITY_ORDER[r["priority"]], r["category"], r["skill"]))
    return recommendations


def _match_level(percentage):
    if percentage >= 75:
        return "Strong match"
    if percentage >= 50:
        return "Moderate match"
    return "Weak match"


def _describe_level(value):
    if value >= 0.7:
        return "high"
    if value >= 0.4:
        return "moderate"
    return "low"


def _build_summary(percentage, matching, related, missing, required_count, context, semantic):
    parts = [f"{_match_level(percentage)}: your resume matches {percentage}% of this job's skill profile."]
    parts.append(f"It directly covers {len(matching)} of the {required_count} skills the job mentions")
    if related:
        parts[-1] += f", and shows {len(related)} closely related skill{'s' if len(related) != 1 else ''}"
    parts[-1] += "."
    if missing:
        top = ", ".join(missing[:3])
        more = f" and {len(missing) - 3} more" if len(missing) > 3 else ""
        parts.append(f"Key gaps: {top}{more}.")
    else:
        parts.append("No required skills are completely missing.")
    measure = "semantic similarity" if semantic else "keyword overlap"
    parts.append(f"The overall {measure} between your experience and the job description is "
                 f"{_describe_level(context)}.")
    parts.append("This score compares text only; it does not measure proficiency "
                 "or predict hiring decisions.")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def analyze(resume_text, job_text):
    """Run the full pipeline and return a JSON-serialisable dict."""
    job_skills = extract_skills(job_text)
    if not job_skills:
        raise AnalysisError(
            "No recognisable technical skills were found in the job description. "
            "Please paste a job description that lists the required skills or technologies.")

    resume_skills = extract_skills(resume_text)
    _add_implied_skills(resume_skills)

    warnings = []
    semantic = similarity.is_available()
    if not semantic:
        warnings.append("The AI model could not be loaded, so a keyword-matching fallback was used. "
                        "Related-skill detection is disabled and results are less accurate.")
    if not resume_skills:
        warnings.append("No recognisable technical skills were found in the resume. "
                        "List your skills and technologies explicitly to get a useful analysis.")

    # Sorted lists keep the output identical for identical input.
    required_names = sorted(job_skills)
    resume_names = sorted(resume_skills)

    matching = [n for n in required_names if n in resume_skills]
    unmatched = [n for n in required_names if n not in resume_skills]
    related = _find_related_skills(unmatched, resume_names) if semantic else []
    related_names = {item["required"] for item in related}
    missing = [n for n in unmatched if n not in related_names]

    # Weighted skill coverage
    total_weight = earned_weight = 0.0
    for name in required_names:
        weight = OPTIONAL_SKILL_WEIGHT if job_skills[name]["optional"] else REQUIRED_SKILL_WEIGHT
        credit = 1.0 if name in matching else RELATED_SKILL_CREDIT if name in related_names else 0.0
        total_weight += weight
        earned_weight += weight * credit
    skill_coverage = round(earned_weight / total_weight, 4)

    context_score, context_raw = _context_similarity(resume_text, job_text, semantic)
    percentage = round(100 * (WEIGHT_SKILL_COVERAGE * skill_coverage + WEIGHT_CONTEXT * context_score))
    recommendations = _build_recommendations(job_skills, missing, related)
    # Missing skills listed most important first (same order as recommendations).
    missing_by_priority = [r["skill"] for r in recommendations if r["type"] == "learn"]

    def status(name):
        return "matched" if name in matching else "related" if name in related_names else "missing"

    return {
        "match_percentage": percentage,
        "match_level": _match_level(percentage),
        "analysis_mode": "semantic" if semantic else "keyword_fallback",
        "score_breakdown": {
            "skill_coverage": skill_coverage,
            "context_similarity": context_score,
            "context_similarity_raw": context_raw,
            "weights": {"skill_coverage": WEIGHT_SKILL_COVERAGE, "context_similarity": WEIGHT_CONTEXT},
            "related_skill_threshold": RELATED_SKILL_THRESHOLD if semantic else None,
            "formula": "match % = 100 x (0.70 x skill coverage + 0.30 x context similarity)",
        },
        "matching_skills": matching,
        "related_skills": related,
        "missing_skills": missing,
        "resume_skills": [
            {"name": n, "category": resume_skills[n]["category"],
             "inferred_from": resume_skills[n].get("inferred_from", [])}
            for n in resume_names
        ],
        "required_skills": [
            {"name": n, "category": job_skills[n]["category"], "mentions": job_skills[n]["mentions"],
             "optional": job_skills[n]["optional"], "priority": _priority(job_skills[n]),
             "status": status(n)}
            for n in required_names
        ],
        "recommendations": recommendations,
        "analysis_summary": _build_summary(percentage, matching, related, missing_by_priority,
                                           len(required_names), context_score, semantic),
        "warnings": warnings,
    }
