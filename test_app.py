"""
Automated tests for the AI Career Skill Gap Analyzer.

Run from the project folder (with the virtual environment active):

    python -m unittest -v test_app.py

The first five tests are the required demonstration scenarios. The rest cover
input validation, consistency, the keyword fallback and skill extraction.
All resumes and job descriptions below are fictional.
"""

import json
import unittest

from ai import similarity
from ai.skill_extractor import extract_skills
from app import app

# ---------------------------------------------------------------------------
# Sample data (the same texts are available as "Try a sample" buttons in the UI)
# ---------------------------------------------------------------------------
SAMPLE_JOB = """Junior Backend Developer (Python)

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
- CI/CD pipelines"""

STRONG_RESUME = """Aarav Mehta - Backend Developer
Summary: Computer science graduate who builds backend services in Python.
Skills: Python, Flask, Django, SQL, MySQL, Docker, Git, GitHub, REST APIs, JSON, pytest, AWS
Experience:
- Built a REST API with Flask and MySQL for a college event management system used by 2,000 students
- Wrote unit tests with pytest and reviewed pull requests from teammates
- Containerised the application with Docker and deployed it on AWS EC2
- Designed relational database schemas and optimised slow SQL queries
Projects: Library management system using object-oriented programming in Python."""

PARTIAL_RESUME = """Kabir Singh - Frontend Developer
Summary: Frontend developer who builds responsive websites.
Skills: HTML, CSS, JavaScript, React, Git, GitHub, Figma
Experience:
- Built responsive single-page applications in React that consume JSON from REST APIs
- Used Git and GitHub for version control and code reviews
- Improved page load speed by 30% by optimising images and bundles"""

WEAK_RESUME = """Riya Sharma - Graphic Designer
Summary: Creative designer with three years of experience in branding and print media.
Skills: Adobe Photoshop, Illustrator, Figma, typography, colour theory, Canva
Experience:
- Designed brand identities, posters and social media creatives for small businesses
- Created wireframes and UI mockups in Figma for a mobile app
- Collaborated with marketing teams on campaign visuals"""

EXPECTED_KEYS = {
    "match_percentage", "match_level", "analysis_mode", "score_breakdown",
    "matching_skills", "related_skills", "missing_skills", "resume_skills",
    "required_skills", "recommendations", "analysis_summary", "warnings",
}


class BaseApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = app.test_client()
        cls.semantic_available = similarity.load_model()

    def analyze(self, resume, job):
        return self.client.post("/api/analyze", json={"resume": resume, "job_description": job})


class RequiredScenarioTests(BaseApiTest):
    """The five scenarios required by the project brief."""

    def test_1_strong_match(self):
        """Expected: high score (>= 75), Python/Flask/SQL matched, few gaps."""
        response = self.analyze(STRONG_RESUME, SAMPLE_JOB)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(set(data), EXPECTED_KEYS)
        self.assertGreaterEqual(data["match_percentage"], 75)
        self.assertEqual(data["match_level"], "Strong match")
        for skill in ("Python", "Flask", "SQL", "Docker", "Git", "REST APIs"):
            self.assertIn(skill, data["matching_skills"])
        self.assertLessEqual(len(data["missing_skills"]), 3)
        if self.semantic_available:
            # PostgreSQL is not in the resume but MySQL is: the AI model links them.
            self.assertIn({"required": "PostgreSQL", "resume_skill": "MySQL"},
                          [{k: r[k] for k in ("required", "resume_skill")} for r in data["related_skills"]])

    def test_2_weak_match(self):
        """Expected: very low score (< 25), no matching skills, many recommendations."""
        response = self.analyze(WEAK_RESUME, SAMPLE_JOB)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertLess(data["match_percentage"], 25)
        self.assertEqual(data["match_level"], "Weak match")
        self.assertEqual(data["matching_skills"], [])
        self.assertEqual(len(data["recommendations"]), len(data["missing_skills"]) + len(data["related_skills"]))

    def test_3_missing_several_skills(self):
        """Expected: some skills match, core backend skills are missing and recommended first."""
        response = self.analyze(PARTIAL_RESUME, SAMPLE_JOB)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(20 <= data["match_percentage"] < 60, data["match_percentage"])
        for skill in ("Git", "GitHub", "REST APIs", "JSON"):
            self.assertIn(skill, data["matching_skills"])
        for skill in ("Python", "SQL", "PostgreSQL", "Docker"):
            self.assertIn(skill, data["missing_skills"])
        # Recommendations are ordered High -> Medium -> Low.
        order = {"High": 0, "Medium": 1, "Low": 2}
        priorities = [order[r["priority"]] for r in data["recommendations"]]
        self.assertEqual(priorities, sorted(priorities))
        # Nice-to-have skills are Low priority.
        kubernetes = next(r for r in data["recommendations"] if r["skill"] == "Kubernetes")
        self.assertEqual(kubernetes["priority"], "Low")

    def test_4_empty_resume(self):
        """Expected: HTTP 400 with a clear message; no analysis is run."""
        response = self.analyze("", SAMPLE_JOB)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"], "Resume cannot be empty.")

    def test_5_empty_job_description(self):
        """Expected: HTTP 400 with a clear message; no analysis is run."""
        response = self.analyze(STRONG_RESUME, "")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"], "Job description cannot be empty.")


class ValidationTests(BaseApiTest):
    def test_whitespace_only_is_empty(self):
        response = self.analyze("   \n\t  ", SAMPLE_JOB)
        self.assertEqual(response.status_code, 400)
        self.assertIn("cannot be empty", response.get_json()["error"])

    def test_too_short(self):
        response = self.analyze("Python developer", SAMPLE_JOB)
        self.assertEqual(response.status_code, 400)
        self.assertIn("too short", response.get_json()["error"])

    def test_too_long(self):
        response = self.analyze("python " * 3000, SAMPLE_JOB)
        self.assertEqual(response.status_code, 400)
        self.assertIn("too long", response.get_json()["error"])

    def test_missing_field_and_wrong_type(self):
        response = self.client.post("/api/analyze", json={"resume": STRONG_RESUME})
        self.assertEqual(response.status_code, 400)
        response = self.client.post("/api/analyze", json={"resume": 123, "job_description": SAMPLE_JOB})
        self.assertEqual(response.get_json()["error"], "Resume must be text.")

    def test_body_not_json(self):
        response = self.client.post("/api/analyze", data="resume=hello")
        self.assertEqual(response.status_code, 400)

    def test_job_without_recognisable_skills(self):
        response = self.analyze(STRONG_RESUME, "We want a friendly, motivated person who enjoys "
                                               "talking to customers and working in a busy shop.")
        self.assertEqual(response.status_code, 422)
        self.assertIn("No recognisable technical skills", response.get_json()["error"])

    def test_resume_without_skills_gives_warning(self):
        response = self.analyze("I am a hard-working person who loves learning new things "
                                "and working with people every day.", SAMPLE_JOB)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(any("resume" in w for w in response.get_json()["warnings"]))

    def test_wrong_method_and_unknown_route(self):
        self.assertEqual(self.client.get("/api/analyze").status_code, 405)
        self.assertEqual(self.client.get("/api/unknown").status_code, 404)

    def test_health_and_index(self):
        health = self.client.get("/api/health").get_json()
        self.assertEqual(health["status"], "ok")
        self.assertIn(health["engine"]["mode"], ("semantic", "keyword_fallback", "not_loaded"))
        self.assertEqual(self.client.get("/").status_code, 200)


class ConsistencyAndFallbackTests(BaseApiTest):
    def test_identical_input_gives_identical_output(self):
        first = self.analyze(PARTIAL_RESUME, SAMPLE_JOB).get_json()
        second = self.analyze(PARTIAL_RESUME, SAMPLE_JOB).get_json()
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))

    def test_scores_are_ordered_strong_partial_weak(self):
        scores = [self.analyze(r, SAMPLE_JOB).get_json()["match_percentage"]
                  for r in (STRONG_RESUME, PARTIAL_RESUME, WEAK_RESUME)]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_keyword_fallback_is_labelled(self):
        """Simulate a model that failed to load: results must say so clearly."""
        saved = (similarity._model, similarity._load_error, similarity._load_attempted)
        try:
            similarity._model = None
            similarity._load_error = "simulated failure"
            similarity._load_attempted = True
            data = self.analyze(STRONG_RESUME, SAMPLE_JOB).get_json()
            self.assertEqual(data["analysis_mode"], "keyword_fallback")
            self.assertEqual(data["related_skills"], [])
            self.assertTrue(any("fallback" in w for w in data["warnings"]))
            self.assertIn("keyword overlap", data["analysis_summary"])
        finally:
            similarity._model, similarity._load_error, similarity._load_attempted = saved


class SkillExtractionTests(unittest.TestCase):
    def names(self, text):
        return set(extract_skills(text))

    def test_java_is_not_javascript(self):
        self.assertEqual(self.names("I know JavaScript."), {"JavaScript"})
        self.assertEqual(self.names("I know Java and JavaScript."), {"Java", "JavaScript"})

    def test_sql_is_not_matched_inside_mysql(self):
        self.assertEqual(self.names("Worked with MySQL/PostgreSQL."), {"MySQL", "PostgreSQL"})

    def test_symbols_in_skill_names(self):
        self.assertEqual(self.names("C/C++, C# and .NET with Node.js"), {"C", "C++", "C#", ".NET", "Node.js"})

    def test_react_vs_react_native(self):
        self.assertEqual(self.names("Built apps in React Native."), {"React Native"})
        self.assertEqual(self.names("Built apps in React."), {"React"})

    def test_rest_word_is_not_rest_api(self):
        self.assertEqual(self.names("The rest of the team used Python."), {"Python"})

    def test_nice_to_have_section_is_optional(self):
        found = extract_skills("Requirements:\nPython, SQL\nNice to have:\nDocker\nKubernetes")
        self.assertFalse(found["Python"]["optional"])
        self.assertTrue(found["Docker"]["optional"])
        self.assertTrue(found["Kubernetes"]["optional"])

    def test_aliases_map_to_canonical_names(self):
        self.assertEqual(self.names("postgres, k8s, sklearn, golang"),
                         {"PostgreSQL", "Kubernetes", "Scikit-learn", "Go"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
