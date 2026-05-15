"""
Job filtering logic — experience level, tech keywords, and location validation.

This is the brain of the tracker: it decides which jobs are relevant
for freshers/0-2 year candidates in Indian tech roles.
"""

import re
from typing import Optional
from app.utils.logger import setup_logger

logger = setup_logger("filters")


# ═══════════════════════════════════════════════════════════════
# TECH ROLE KEYWORDS — job title must match at least one
# ═══════════════════════════════════════════════════════════════

TECH_KEYWORDS: list[str] = [
    # Engineering titles
    "software engineer", "software developer", "sde", "swe",
    "associate software", "graduate engineer", "trainee",
    "programmer", "coder",
    # Language / stack specific
    "python", "java", "javascript", "typescript", "react",
    "angular", "node", "golang", "go developer", "rust",
    "c++", "c#", ".net", "ruby", "php", "kotlin", "swift",
    # Specializations
    "full stack", "fullstack", "full-stack",
    "backend", "back-end", "back end",
    "frontend", "front-end", "front end",
    "web developer", "web engineer",
    # Data & AI
    "data scientist", "data analyst", "data engineer",
    "machine learning", "ml engineer", "ai engineer",
    "artificial intelligence", "deep learning",
    "nlp", "natural language", "computer vision",
    "genai", "gen ai", "generative ai", "llm",
    # Cloud & DevOps
    "cloud engineer", "cloud developer",
    "devops", "dev ops", "site reliability", "sre",
    "platform engineer",
    # Security
    "cybersecurity", "cyber security", "information security",
    "security engineer", "security analyst",
    # General IT
    "it engineer", "it analyst", "it developer",
    "computer science", "technology analyst",
    "systems engineer", "application developer",
    "quality assurance", "qa engineer", "test engineer",
    "automation engineer", "sdet",
]

# ═══════════════════════════════════════════════════════════════
# EXPERIENCE FILTERS — include freshers, exclude seniors
# ═══════════════════════════════════════════════════════════════

FRESHER_INCLUDE_PATTERNS: list[str] = [
    r"\b0[\s\-–—to]+[12]\s*(?:year|yr)",     # 0-1, 0-2, 0 to 1, 0 to 2
    r"\b[01]\s*[\-–—to]+\s*2\s*(?:year|yr)",  # 1-2
    r"\b0\s*(?:year|yr)",                      # 0 years
    r"\b1\s*(?:year|yr)",                      # 1 year
    r"\b2\s*(?:year|yr)",                      # 2 years
    r"\bfresher",                              # fresher / freshers
    r"\bfresh\s*graduate",                     # fresh graduate
    r"\bentry[\s\-]*level",                    # entry-level
    r"\bcampus",                               # campus hiring
    r"\bgraduate\s*(?:program|trainee|engineer|hire)",
    r"\bearly\s*career",                       # early career
    r"\bnew\s*grad",                           # new grad
    r"\bjunior\b",                             # junior
    r"\bassociate\b",                          # associate
    r"\bintern\b",                             # intern
    r"\btrainee\b",                            # trainee (GET)
]

SENIOR_EXCLUDE_PATTERNS: list[str] = [
    r"\bsenior\b", r"\bsr\.\b", r"\bsr\b",
    r"\blead\b", r"\bprincipal\b", r"\bstaff\b",
    r"\bmanager\b", r"\bdirector\b", r"\bhead\b",
    r"\bvp\b", r"\bvice\s*president\b",
    r"\barchitect\b",
    r"\b[3-9]\s*[\-–—to]+\s*\d+\s*(?:year|yr)",   # 3-5, 4-6, 5-8 years
    r"\b1[0-9]+\s*(?:year|yr)",                     # 10+ years
    r"\b[3-9]\+?\s*(?:year|yr)",                    # 3+ years, 5+ years
]

# ═══════════════════════════════════════════════════════════════
# INDIA LOCATION VALIDATION
# ═══════════════════════════════════════════════════════════════

INDIA_LOCATIONS: list[str] = [
    "india", "bangalore", "bengaluru", "hyderabad",
    "pune", "chennai", "gurgaon", "gurugram",
    "noida", "mumbai", "delhi", "kolkata",
    "ahmedabad", "jaipur", "thiruvananthapuram",
    "kochi", "coimbatore", "chandigarh", "lucknow",
    "indore", "nagpur", "visakhapatnam", "vizag",
    "remote india", "pan india", "india remote",
]

PRIORITY_CITIES: list[str] = [
    "bangalore", "bengaluru", "hyderabad", "pune",
    "chennai", "gurgaon", "gurugram", "noida", "mumbai",
]


# ═══════════════════════════════════════════════════════════════
# FILTER FUNCTIONS
# ═══════════════════════════════════════════════════════════════


def is_tech_role(title: str, description: str = "") -> bool:
    """Check if job title or description matches tech keywords."""
    combined = f"{title} {description}".lower()
    return any(kw in combined for kw in TECH_KEYWORDS)


def is_fresher_eligible(
    title: str, experience: str = "", description: str = ""
) -> bool:
    """
    Return True if the job is suitable for freshers / 0-2 years experience.

    Strategy:
    1. If SENIOR patterns match → exclude immediately.
    2. If FRESHER patterns match → include.
    3. If experience text is empty → include (benefit of doubt).
    4. Otherwise → exclude.
    """
    combined = f"{title} {experience} {description}".lower()

    # Hard exclude: senior-level indicators
    for pat in SENIOR_EXCLUDE_PATTERNS:
        if re.search(pat, combined, re.IGNORECASE):
            logger.debug(f"EXCLUDED (senior pattern '{pat}'): {title}")
            return False

    # Positive match: fresher indicators
    for pat in FRESHER_INCLUDE_PATTERNS:
        if re.search(pat, combined, re.IGNORECASE):
            return True

    # If no experience info at all, include as potentially fresher
    if not experience.strip():
        return True

    return False


def is_india_location(location: str) -> bool:
    """Check if the location is in India."""
    loc_lower = location.lower().strip()
    if not loc_lower:
        return False
    return any(city in loc_lower for city in INDIA_LOCATIONS)


def is_priority_city(location: str) -> bool:
    """Check if job is in one of the priority Indian cities."""
    loc_lower = location.lower()
    return any(city in loc_lower for city in PRIORITY_CITIES)


def extract_experience(text: str) -> str:
    """Try to extract experience requirement from text."""
    patterns = [
        r"(\d+\s*[\-–—to]+\s*\d+\s*(?:years?|yrs?))",
        r"(\d+\+?\s*(?:years?|yrs?)\s*(?:of\s*)?(?:experience)?)",
        r"(fresher|entry[\s\-]*level|new\s*grad|associate|junior)",
    ]
    text_lower = text.lower()
    for pattern in patterns:
        match = re.search(pattern, text_lower)
        if match:
            return match.group(1).strip().title()
    return ""


def extract_skills_from_text(text: str) -> list[str]:
    """Extract technology/skill keywords from job description."""
    skill_patterns = [
        "python", "java", "javascript", "typescript", "react", "angular",
        "vue", "node.js", "nodejs", "express", "django", "flask", "fastapi",
        "spring", "spring boot", "hibernate", "sql", "mysql", "postgresql",
        "mongodb", "redis", "elasticsearch", "docker", "kubernetes", "k8s",
        "aws", "azure", "gcp", "google cloud", "terraform", "ansible",
        "jenkins", "ci/cd", "git", "linux", "rest api", "graphql",
        "microservices", "kafka", "rabbitmq", "tensorflow", "pytorch",
        "scikit-learn", "pandas", "numpy", "spark", "hadoop", "airflow",
        "tableau", "power bi", "machine learning", "deep learning",
        "nlp", "computer vision", "genai", "llm", "langchain",
        "c++", "c#", ".net", "golang", "rust", "kotlin", "swift",
        "html", "css", "sass", "tailwind", "bootstrap",
        "selenium", "playwright", "cypress", "jira", "agile", "scrum",
    ]
    text_lower = text.lower()
    found = []
    for skill in skill_patterns:
        if skill in text_lower and skill not in found:
            found.append(skill)
    return found[:15]  # Cap at 15 most relevant skills


def passes_all_filters(
    title: str,
    location: str,
    experience: str = "",
    description: str = "",
) -> bool:
    """Master filter: returns True only if ALL conditions pass."""
    if not is_india_location(location):
        logger.debug(f"FILTERED OUT (location): {title} | {location}")
        return False

    if not is_tech_role(title, description):
        logger.debug(f"FILTERED OUT (not tech): {title}")
        return False

    if not is_fresher_eligible(title, experience, description):
        logger.debug(f"FILTERED OUT (not fresher): {title} | {experience}")
        return False

    return True
