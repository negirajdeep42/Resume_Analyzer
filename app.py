"""
AI Career Skill Gap Analyzer - Flask application entry point.

Routes:
    GET  /             -> serves the single-page frontend (templates/index.html)
    GET  /api/health   -> reports server status and AI engine status
    POST /api/analyze  -> validates input and runs the resume vs job analysis

Run with:
    python app.py
"""

import logging
import os

from flask import Flask, jsonify, render_template, request

from ai import analyzer

# ---------------------------------------------------------------------------
# Input limits (also mirrored in the frontend validation)
# ---------------------------------------------------------------------------
MIN_TEXT_LENGTH = 50       # characters; shorter texts cannot be analysed meaningfully
MAX_TEXT_LENGTH = 20000    # characters; protects the server from huge payloads

app = Flask(__name__)

# Reject request bodies larger than 100 KB before Flask even parses them.
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024
# Keep JSON keys in the order we build them (easier to read in the browser).
app.json.sort_keys = False

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def error_response(message, status_code):
    """Return a consistent JSON error body: {"error": "..."}."""
    return jsonify({"error": message}), status_code


def validate_text_field(value, field_label):
    """
    Check one text input from the request.

    Returns an error message string, or None if the value is valid.
    """
    if value is None:
        return f"{field_label} is required."
    if not isinstance(value, str):
        return f"{field_label} must be text."

    stripped = value.strip()
    if not stripped:
        return f"{field_label} cannot be empty."
    if len(stripped) < MIN_TEXT_LENGTH:
        return (f"{field_label} is too short. Please provide at least "
                f"{MIN_TEXT_LENGTH} characters so the analysis is meaningful.")
    if len(stripped) > MAX_TEXT_LENGTH:
        return f"{field_label} is too long. The maximum is {MAX_TEXT_LENGTH} characters."
    return None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    """Serve the frontend page."""
    return render_template("index.html")


@app.route("/api/health", methods=["GET"])
def health():
    """Simple health check used for debugging and by the frontend."""
    return jsonify({
        "status": "ok",
        "limits": {"min_characters": MIN_TEXT_LENGTH, "max_characters": MAX_TEXT_LENGTH},
        "engine": analyzer.get_engine_status(),
    })


@app.route("/api/analyze", methods=["POST"])
def analyze():
    """
    Analyse a resume against a job description.

    Expected JSON body:
        {"resume": "...", "job_description": "..."}
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response(
            'Request body must be JSON like {"resume": "...", "job_description": "..."}.', 400)

    resume_text = payload.get("resume")
    job_text = payload.get("job_description")

    # Backend validation - never trust the frontend alone.
    for value, label in ((resume_text, "Resume"), (job_text, "Job description")):
        problem = validate_text_field(value, label)
        if problem:
            return error_response(problem, 400)

    try:
        result = analyzer.analyze(resume_text.strip(), job_text.strip())
    except analyzer.AnalysisError as exc:
        # Input was well-formed but could not be analysed (e.g. no skills found).
        return error_response(str(exc), 422)
    except Exception:
        # Log full details on the server, return a safe message to the user.
        logger.exception("Unexpected error during analysis")
        return error_response("An unexpected error occurred while analysing the text. "
                              "Please try again.", 500)

    return jsonify(result)


# ---------------------------------------------------------------------------
# JSON error handlers for API routes
# ---------------------------------------------------------------------------
@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return error_response("API endpoint not found.", 404)
    return "Page not found.", 404


@app.errorhandler(405)
def method_not_allowed(_error):
    return error_response("HTTP method not allowed for this endpoint.", 405)


@app.errorhandler(413)
def payload_too_large(_error):
    return error_response("Request is too large.", 413)


if __name__ == "__main__":
    # Debug mode is off by default; enable with:  $env:FLASK_DEBUG = "1"
    debug_mode = os.environ.get("FLASK_DEBUG") == "1"
    # Load the AI model before accepting requests (first run downloads ~90 MB).
    analyzer.warm_up()
    app.run(host="127.0.0.1", port=5000, debug=debug_mode)
