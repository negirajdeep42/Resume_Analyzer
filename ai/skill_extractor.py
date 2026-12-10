"""
Skill extraction using a curated skill dictionary.

How it works
------------
1. Every skill has a canonical name (e.g. "PostgreSQL"), a category, a list of
   aliases people actually write ("postgres", "postgresql"), and a short
   description used for the AI embeddings and the recommendations.
2. Each alias is turned into a regular expression with "skill boundaries", so
   "java" does NOT match inside "javascript" and "sql" does NOT match inside
   "mysql", while symbols such as "c++", "c#" and "node.js" still work.
3. The text is normalised (lower-cased, typographic characters simplified) and
   every skill whose alias appears is reported, together with how many times it
   was mentioned and whether it only appeared in a "nice to have" section.

This step is deliberately rule-based: it is transparent, fast and gives exactly
the same output for the same input. The semantic AI part lives in similarity.py.
"""

import re

# ---------------------------------------------------------------------------
# Skill dictionary
# Format per category: (canonical name, [aliases], description)
#   - aliases are lower-case; an alias starting with "re:" is a raw regex,
#     used for ambiguous names such as "C" or "React" vs "React Native".
#   - the description is a short noun phrase. It is embedded by the AI model and
#     reused in the recommendation text ("Learn SQL fundamentals: ...").
# ---------------------------------------------------------------------------
SKILL_DATA = {
    "Programming Languages": [
        ("Python", ["python", "python3"],
         "a general-purpose language used for scripting, backend services, automation and data analysis"),
        ("Java", ["java", "core java", "java se", "java ee", "j2ee"],
         "an object-oriented language widely used for enterprise backends and Android apps"),
        ("JavaScript", ["javascript", "js", "es6", "ecmascript", "vanilla js", "vanilla javascript"],
         "the programming language of the web, used for interactive pages and Node.js servers"),
        ("TypeScript", ["typescript"],
         "a typed superset of JavaScript used for large frontend and Node.js codebases"),
        ("C", ["c programming", "c language", "ansi c", "embedded c",
               r"re:(?<![\w+#./-])c(?=\s*(?:/|,|and|&)\s*c\+\+)"],
         "a low-level systems programming language with manual memory management"),
        ("C++", ["c++", "cpp"],
         "a high-performance systems language with object-oriented and generic programming"),
        ("C#", ["c#", "csharp", "c sharp"],
         "Microsoft's object-oriented language for .NET applications and games"),
        ("Go", ["golang", "go programming", "go language", "go lang"],
         "a compiled language from Google for concurrent backend services and cloud tooling"),
        ("Rust", ["rust"],
         "a memory-safe systems programming language focused on performance and safety"),
        ("Kotlin", ["kotlin"],
         "a modern JVM language used for Android development and backend services"),
        ("Swift", ["swift"],
         "Apple's programming language for iOS and macOS application development"),
        ("PHP", ["php"],
         "a server-side scripting language widely used for web applications"),
        ("Ruby", ["ruby"],
         "a dynamic, object-oriented scripting language popular for web development"),
        ("R", ["r programming", "r language", "rstudio"],
         "a language for statistical computing, data analysis and visualisation"),
        ("Scala", ["scala"],
         "a functional and object-oriented JVM language often used with Apache Spark"),
        ("MATLAB", ["matlab"],
         "a numerical computing environment for engineering and scientific analysis"),
        ("Dart", ["dart"],
         "a client-optimised language used to build Flutter applications"),
        ("Shell Scripting", ["bash", "shell scripting", "shell script", "shell scripts", "powershell"],
         "automating command-line tasks with Bash or PowerShell scripts"),
    ],
    "Web Development": [
        ("HTML", ["html", "html5"],
         "the markup language that structures web pages with semantic elements and forms"),
        ("CSS", ["css", "css3"],
         "styling web pages with layouts, Flexbox, Grid and visual design rules"),
        ("Responsive Design", ["responsive design", "responsive web design", "mobile-first", "mobile first"],
         "building layouts that adapt to desktop, tablet and mobile screens"),
        ("REST APIs", ["restful", "rest api", "rest apis", r"re:rest\s+(?:services?|endpoints?|web\s+services?)",
                       "api development", "web apis", "backend apis"],
         "designing and building HTTP APIs that exchange JSON using REST principles"),
        ("GraphQL", ["graphql"],
         "a query language for APIs that lets clients request exactly the data they need"),
        ("JSON", ["json"],
         "the standard text format for exchanging structured data between systems"),
        ("WebSockets", ["websocket", "websockets", "socket.io"],
         "real-time, two-way communication between browsers and servers"),
        ("Web Accessibility", ["web accessibility", "accessibility", "wcag", "a11y"],
         "making websites usable for people with disabilities following WCAG guidelines"),
        ("Sass", ["sass", "scss"],
         "a CSS preprocessor that adds variables, nesting and reusable styles"),
        ("Webpack / Vite", ["webpack", "vite"],
         "frontend build tools that bundle and optimise JavaScript and CSS"),
        ("Authentication (OAuth/JWT)", ["oauth", "oauth2", "jwt", "json web token", "json web tokens",
                                        "single sign-on", "sso"],
         "securing applications with login flows, tokens and authorization"),
        ("Web Security", ["web security", "owasp", "xss", "csrf", "application security"],
         "protecting web applications against common attacks such as XSS and injection"),
        ("Figma", ["figma"],
         "a collaborative design tool for UI mockups and prototypes"),
        ("UI/UX Design", ["ui/ux", "ux design", "ui design", "user experience", "user interface design"],
         "designing usable, user-centred interfaces and interaction flows"),
    ],
    "Databases": [
        ("SQL", ["sql", "t-sql", "pl/sql", "structured query language"],
         "querying relational databases with SELECT, JOIN, GROUP BY and subqueries"),
        ("MySQL", ["mysql", "mariadb"],
         "a popular open-source relational SQL database"),
        ("PostgreSQL", ["postgresql", "postgres", "psql"],
         "an advanced open-source relational SQL database"),
        ("SQLite", ["sqlite"],
         "a lightweight file-based relational SQL database"),
        ("SQL Server", ["sql server", "mssql", "ms sql"],
         "Microsoft's relational SQL database server"),
        ("Oracle Database", ["oracle database", "oracle db", "oracle sql"],
         "Oracle's enterprise relational SQL database"),
        ("MongoDB", ["mongodb", "mongo", "mongoose"],
         "a document-oriented NoSQL database that stores JSON-like records"),
        ("Redis", ["redis"],
         "an in-memory key-value store used for caching and queues"),
        ("Cassandra", ["cassandra"],
         "a distributed wide-column NoSQL database for large-scale data"),
        ("DynamoDB", ["dynamodb"],
         "Amazon's managed key-value NoSQL database"),
        ("Firebase", ["firebase", "firestore"],
         "Google's backend platform with a realtime NoSQL database and authentication"),
        ("Elasticsearch", ["elasticsearch", "elastic search"],
         "a distributed search and analytics engine for full-text search"),
        ("NoSQL", ["nosql"],
         "non-relational databases such as document, key-value and graph stores"),
        ("Database Design", ["database design", "data modeling", "data modelling", "schema design",
                             "database normalization", "normalization"],
         "designing relational schemas, keys, relationships and normalisation"),
        ("ORM", ["orm", "object relational mapping", "sqlalchemy", "hibernate", "prisma", "sequelize"],
         "mapping database tables to code objects with tools such as SQLAlchemy or Hibernate"),
    ],
    "Frameworks & Libraries": [
        ("React", ["react.js", "reactjs", r"re:(?<![\w.-])react(?!\w|\.\w|[\s-]*native)"],
         "a JavaScript library for building component-based user interfaces"),
        ("React Native", ["react native", "react-native"],
         "a framework for building mobile apps with React and JavaScript"),
        ("Angular", ["angular", "angularjs", "angular.js"],
         "Google's TypeScript framework for building single-page web applications"),
        ("Vue.js", ["vue", "vue.js", "vuejs"],
         "a progressive JavaScript framework for building user interfaces"),
        ("Next.js", ["next.js", "nextjs"],
         "a React framework for server-rendered and full-stack web applications"),
        ("Node.js", ["node.js", "nodejs", "node js"],
         "a JavaScript runtime for building backend servers and tools"),
        ("Express.js", ["express.js", "expressjs", "express js"],
         "a minimal Node.js framework for building web servers and REST APIs"),
        ("Django", ["django", "django rest framework", "drf"],
         "a full-featured Python web framework with an ORM and admin panel"),
        ("Flask", ["flask"],
         "a lightweight Python web framework for building web apps and REST APIs"),
        ("FastAPI", ["fastapi"],
         "a modern, high-performance Python framework for building APIs"),
        ("Spring Boot", ["spring boot", "spring framework", "spring mvc", "springboot"],
         "a Java framework for building production-ready backend services"),
        (".NET", [".net", "asp.net", ".net core", "dotnet"],
         "Microsoft's framework for building web, desktop and cloud applications"),
        ("Laravel", ["laravel"],
         "a PHP web framework with routing, ORM and templating"),
        ("Ruby on Rails", ["ruby on rails", "rails"],
         "a Ruby web framework that favours convention over configuration"),
        ("jQuery", ["jquery"],
         "a JavaScript library that simplifies DOM manipulation and AJAX"),
        ("Bootstrap", ["bootstrap"],
         "a CSS framework of ready-made responsive components"),
        ("Tailwind CSS", ["tailwind", "tailwindcss", "tailwind css"],
         "a utility-first CSS framework for building custom designs"),
        ("Redux", ["redux"],
         "a state management library for JavaScript applications"),
        ("Flutter", ["flutter"],
         "Google's UI toolkit for building cross-platform mobile apps with Dart"),
    ],
    "Cloud & DevOps": [
        ("AWS", ["aws", "amazon web services", "ec2", "s3"],
         "Amazon's cloud platform for compute, storage and managed services"),
        ("Azure", ["azure", "microsoft azure"],
         "Microsoft's cloud platform for hosting applications and data"),
        ("Google Cloud", ["gcp", "google cloud", "google cloud platform"],
         "Google's cloud platform for compute, storage, data and AI services"),
        ("Docker", ["docker", "dockerfile", "docker compose", "containerization", "containerisation"],
         "packaging applications and their dependencies into portable containers"),
        ("Kubernetes", ["kubernetes", "k8s"],
         "orchestrating and scaling containers across clusters of machines"),
        ("CI/CD", ["ci/cd", "ci cd", "cicd", "continuous integration", "continuous delivery",
                   "continuous deployment"],
         "automating the building, testing and deployment of code changes"),
        ("Jenkins", ["jenkins"],
         "an automation server used to run CI/CD pipelines"),
        ("GitHub Actions", ["github actions"],
         "GitHub's built-in automation for CI/CD workflows"),
        ("Terraform", ["terraform", "infrastructure as code", "iac"],
         "defining and provisioning cloud infrastructure as code"),
        ("Ansible", ["ansible"],
         "automating server configuration and application deployment"),
        ("Linux", ["linux", "unix", "ubuntu"],
         "the Linux operating system, its command line and server administration"),
        ("Nginx", ["nginx"],
         "a web server and reverse proxy used to serve and load-balance applications"),
        ("Serverless", ["serverless", "aws lambda", "azure functions", "cloud functions"],
         "running code in managed functions without provisioning servers"),
        ("Microservices", ["microservices", "microservice", "microservice architecture"],
         "building an application as small, independently deployable services"),
        ("Monitoring & Observability", ["prometheus", "grafana", "observability", "datadog",
                                        "application monitoring"],
         "collecting metrics and logs to monitor the health of running systems"),
        ("Cloud Computing", ["cloud computing", "cloud services", "cloud platforms", "cloud deployment"],
         "deploying and running applications on cloud infrastructure"),
    ],
    "AI/ML & Data": [
        ("Machine Learning", ["machine learning", "ml", "supervised learning", "unsupervised learning"],
         "training models that learn patterns from data to make predictions"),
        ("Deep Learning", ["deep learning", "neural networks", "neural network", "cnn", "rnn", "lstm"],
         "training multi-layer neural networks for complex tasks such as vision and language"),
        ("Natural Language Processing", ["natural language processing", "nlp", "text mining",
                                         "text classification"],
         "analysing and understanding human language text with computational methods"),
        ("Computer Vision", ["computer vision", "image processing", "image classification",
                             "object detection"],
         "extracting information from images and video with algorithms and models"),
        ("Large Language Models", ["llm", "llms", "large language model", "large language models",
                                   "generative ai", "genai", "prompt engineering", "rag",
                                   "retrieval augmented generation"],
         "building applications with generative AI and large language models"),
        ("Data Analysis", ["data analysis", "data analytics", "exploratory data analysis", "eda",
                           "data cleaning"],
         "cleaning, exploring and interpreting datasets to find insights"),
        ("Data Visualization", ["data visualization", "data visualisation", "matplotlib", "seaborn",
                                "plotly", "dashboards"],
         "presenting data clearly with charts and dashboards"),
        ("Statistics", ["statistics", "statistical analysis", "probability", "hypothesis testing",
                        "regression analysis"],
         "statistical reasoning, probability, hypothesis testing and regression"),
        ("Pandas", ["pandas"],
         "a Python library for loading, cleaning and analysing tabular data"),
        ("NumPy", ["numpy"],
         "a Python library for fast numerical computing with arrays"),
        ("Scikit-learn", ["scikit-learn", "sklearn", "scikit learn"],
         "a Python library of classic machine learning algorithms and tools"),
        ("TensorFlow", ["tensorflow", "tf.keras"],
         "Google's framework for building and training deep learning models"),
        ("PyTorch", ["pytorch", "torch"],
         "a Python deep learning framework for building and training neural networks"),
        ("Keras", ["keras"],
         "a high-level API for building neural networks quickly"),
        ("Hugging Face", ["hugging face", "huggingface", "sentence transformers",
                          "sentence-transformers"],
         "a library and hub of pre-trained transformer models for NLP and AI"),
        ("OpenCV", ["opencv"],
         "a library of computer vision and image processing algorithms"),
        ("Power BI", ["power bi", "powerbi"],
         "Microsoft's business intelligence tool for reports and dashboards"),
        ("Tableau", ["tableau"],
         "a business intelligence tool for interactive data visualisation"),
        ("Excel", ["excel", "ms excel", "microsoft excel", "spreadsheets", "vlookup", "pivot tables"],
         "analysing and summarising data in spreadsheets with formulas and pivot tables"),
        ("Apache Spark", ["apache spark", "spark", "pyspark"],
         "a distributed engine for processing very large datasets"),
        ("Hadoop", ["hadoop", "hdfs", "mapreduce"],
         "a framework for distributed storage and batch processing of big data"),
        ("ETL / Data Pipelines", ["etl", "data pipeline", "data pipelines", "data engineering",
                                  "airflow", "apache airflow"],
         "extracting, transforming and loading data through automated pipelines"),
        ("MLOps", ["mlops", "model deployment", "mlflow"],
         "deploying, monitoring and maintaining machine learning models in production"),
    ],
    "Developer Tools & Practices": [
        ("Git", ["git", "version control"],
         "tracking code changes with commits, branches and merges"),
        ("GitHub", ["github"],
         "hosting Git repositories and collaborating with pull requests"),
        ("GitLab", ["gitlab"],
         "a Git hosting platform with built-in CI/CD"),
        ("Jira", ["jira"],
         "tracking tasks, bugs and sprints in agile teams"),
        ("Postman", ["postman"],
         "a tool for designing, sending and testing API requests"),
        ("Unit Testing", ["unit testing", "unit tests", "unit test", "test-driven development", "tdd",
                          "automated testing", "pytest", "junit", "jest", "mocha"],
         "writing automated tests that check individual pieces of code"),
        ("Selenium", ["selenium"],
         "automating web browsers for end-to-end testing"),
        ("Agile / Scrum", ["agile", "scrum", "kanban", "sprint planning"],
         "iterative team delivery with sprints, stand-ups and retrospectives"),
        ("Data Structures & Algorithms", ["data structures", "algorithms", "dsa", "data structure"],
         "organising data efficiently and solving problems with well-known algorithms"),
        ("Object-Oriented Programming", ["object-oriented programming", "object oriented programming",
                                         "oop", "object-oriented design", "object oriented design"],
         "designing code with classes, objects, inheritance and encapsulation"),
        ("System Design", ["system design", "distributed systems", "scalable systems",
                           "software architecture"],
         "designing scalable, reliable software architectures"),
        ("Debugging", ["debugging", "troubleshooting"],
         "systematically finding and fixing defects in software"),
        ("Code Review", ["code review", "code reviews", "pull request reviews", "peer reviews",
                 r"re:review(?:ed|ing|s)?\s+(?:pull\s+requests?|prs?|code)\b"],
         "reviewing teammates' code for quality, correctness and maintainability"),
        ("Jupyter Notebook", ["jupyter", "jupyter notebook", "jupyter notebooks", "google colab", "colab"],
         "interactive notebooks for data exploration and experiments"),
        ("VS Code", ["vs code", "vscode", "visual studio code"],
         "a popular code editor with debugging and extensions"),
    ],
}

# Practical next step per category, appended to each recommendation.
CATEGORY_TIPS = {
    "Programming Languages": "Work through the core syntax, then build a small project in it and publish it on GitHub.",
    "Web Development": "Build a small web page or service that uses it and add it to your portfolio.",
    "Databases": "Design a small schema, load sample data and practise writing queries against it.",
    "Frameworks & Libraries": "Follow the official tutorial, then build a small CRUD application with it.",
    "Cloud & DevOps": "Use a free tier or a local setup to deploy one of your existing projects with it.",
    "AI/ML & Data": "Complete a hands-on notebook project on a public dataset and document your results.",
    "Developer Tools & Practices": "Use it in your day-to-day workflow on a team or open-source project.",
}

# Words that mark a "nice to have" part of a job description.
OPTIONAL_MARKERS = re.compile(
    r"nice[\s-]to[\s-]have|preferred|bonus|good to have|a plus|is a plus|desirable|optional")
# Words that mark a "must have" part (ends an optional section).
REQUIRED_MARKERS = re.compile(
    r"required|requirements|must[\s-]have|qualifications|responsibilities|you will|what you'll")

# Characters that count as part of a skill token (so "c++", "c#", "node.js" stay intact).
_LEFT_BOUNDARY = r"(?<![\w+#.-])"
_RIGHT_BOUNDARY = r"(?![\w+#]|\.\w)"


def _alias_to_regex(alias):
    """Turn one alias into a compiled regex with skill-aware word boundaries."""
    if alias.startswith("re:"):
        return re.compile(alias[3:])
    # Allow flexible whitespace inside multi-word aliases ("machine   learning").
    escaped = r"\s+".join(re.escape(part) for part in alias.split())
    return re.compile(_LEFT_BOUNDARY + escaped + _RIGHT_BOUNDARY)


def _build_skill_index():
    """Flatten SKILL_DATA into {name: {...}} with pre-compiled patterns."""
    index = {}
    for category, skills in SKILL_DATA.items():
        for name, aliases, description in skills:
            index[name] = {
                "name": name,
                "category": category,
                "description": description,
                "patterns": [_alias_to_regex(alias) for alias in aliases],
            }
    return index


SKILL_INDEX = _build_skill_index()


def normalize_text(text):
    """
    Lower-case the text and simplify typographic characters.

    Line breaks are kept because they help detect "nice to have" sections.
    """
    replacements = {"‘": "'", "’": "'", "“": '"', "”": '"',
                    "–": "-", "—": "-", " ": " ", "•": "\n", "\t": " "}
    for old, new in replacements.items():
        text = text.replace(old, new)
    text = text.lower()
    # Collapse runs of spaces but keep newlines.
    text = re.sub(r"[ ]{2,}", " ", text)
    return text


def _split_lines_with_optional_flag(normalized_text):
    """
    Return [(line, is_optional)] where is_optional means the line belongs to a
    "nice to have / preferred" part of the text.

    A short header line such as "Nice to have:" switches into optional mode until
    a header such as "Requirements:" switches back. A single line that itself
    says "... is a plus" is also optional.
    """
    result = []
    in_optional_section = False
    for raw_line in normalized_text.split("\n"):
        line = raw_line.strip()
        if not line:
            continue
        # A header is a short line ending in ":" or a few words starting with a
        # marker, e.g. "Nice to have" / "Requirements". "Docker is a plus" is not
        # a header, but that single line is still optional.
        words = line.split()
        is_header = len(line) <= 60 and (line.endswith(":") or (len(words) <= 4 and "," not in line))
        has_optional_word = bool(OPTIONAL_MARKERS.search(line))
        if is_header and OPTIONAL_MARKERS.match(line.rstrip(":")):
            in_optional_section = True
        elif is_header and REQUIRED_MARKERS.match(line.rstrip(":")):
            in_optional_section = False
        elif is_header and line.endswith(":") and has_optional_word:
            in_optional_section = True
        result.append((line, in_optional_section or has_optional_word))
    return result


def extract_skills(text):
    """
    Find all dictionary skills in the text.

    Returns a dict keyed by canonical skill name:
        {"Python": {"name", "category", "description", "mentions", "optional"}}

    "mentions" counts how many times any alias appeared.
    "optional" is True only if every mention was in a nice-to-have context.
    """
    found = {}
    for line, is_optional in _split_lines_with_optional_flag(normalize_text(text)):
        for name, skill in SKILL_INDEX.items():
            count = sum(len(pattern.findall(line)) for pattern in skill["patterns"])
            if count == 0:
                continue
            if name not in found:
                found[name] = {
                    "name": name,
                    "category": skill["category"],
                    "description": skill["description"],
                    "mentions": 0,
                    "optional": True,
                }
            found[name]["mentions"] += count
            if not is_optional:
                found[name]["optional"] = False
    return found


def split_into_segments(text, min_words=3, max_segments=80):
    """
    Split text into sentence-like segments for the context-similarity step.

    Splits on line breaks, bullets and sentence punctuation; drops fragments
    shorter than `min_words` words (headers like "Skills:").
    """
    normalized = normalize_text(text)
    pieces = re.split(r"\n+|(?<=[.!?;])\s+", normalized)
    segments = []
    for piece in pieces:
        cleaned = piece.strip(" -*:•")
        if len(cleaned.split()) >= min_words:
            segments.append(cleaned)
    return segments[:max_segments]


def recommendation_text(skill_name):
    """Build the 'what to learn' sentence for one skill from the dictionary."""
    skill = SKILL_INDEX[skill_name]
    return (f"Learn {skill_name} fundamentals: {skill['description']}. "
            f"{CATEGORY_TIPS[skill['category']]}")
