"""
career_mapper.py
Uses Claude to generate structured career-skill profiles for each
career goal, then cross-references with course_skills.json to
identify which SUTD courses cover each skill.

Usage:
    python career_mapper.py
Output:
    data/career_skills_map.json
"""

import numpy as np
import torch
import json
import os
import time
from openai import OpenAI
from sentence_transformers import SentenceTransformer
from pathlib import Path
from dotenv import load_dotenv


load_dotenv()

# ─────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────

DATA_DIR           = Path(__file__).parent / "data"
COURSE_SKILLS_FILE = DATA_DIR / "course_skills.json"
OUTPUT_FILE        = DATA_DIR / "career_skills_map.json"

SKILL_MATCH_THRESHOLD = 0.75  # minimum similarity to consider a skill covered

# Career goals organised by pillar
PILLAR_CAREERS = {
    "ASD": [
        "Architectural Designer",
        "Urban Designer",
        "Sustainability Consultant",
        "Computational Designer",
        "BIM Specialist",
    ],
    "EPD": [
        "Product Engineer",
        "Design Engineer",
        "Mechanical Engineer",
        "Robotics Engineer",
        "R&D Engineer",
    ],
    "ESD": [
        "Business Analyst",
        "Operations Analyst",
        "Data Analyst",
        "Project Manager",
        "Operations Manager",
    ],
    "ISTD": [
        "Software Engineer",
        "Full Stack Engineer",
        "Cybersecurity Analyst",
        "Data Scientist",
        "Systems Analyst",
        "AI Engineer",
        "Machine Learning Engineer",
    ],
    "DAI": [
        "Software Engineer",
        "Full Stack Engineer",
        "Cybersecurity Analyst",
        "Data Scientist",
        "Systems Analyst",
        "AI Engineer",
        "Machine Learning Engineer",
    ],
}

# Flat deduplicated list — shared careers across pillars appear once
CAREER_GOALS = list(dict.fromkeys(
    career
    for careers in PILLAR_CAREERS.values()
    for career in careers
))

# Delay between API calls to avoid rate limiting
API_DELAY = 1.0


# ─────────────────────────────────────────────
# Prompt engineering
# ─────────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert career advisor specialising in Singapore's 
technology and engineering industry. You have deep knowledge of what technical 
competencies are required for each role at entry to mid-level in Singapore 
companies including GovTech, Grab, Sea Group, DBS, ST Engineering, and similar.

You will be given a career goal and must return a structured JSON object
describing the skills required for that role.

Critical rules for skill naming — you MUST follow these exactly:
- Skills must be CONCEPTUAL competencies, not specific tools or libraries
- Write "machine learning" not "scikit-learn" or "tensorflow"
- Write "statistical analysis" not "R" or "SPSS"
- Write "data structures" not "arrays" or "linked lists"
- Write "version control" not "git" or "github"
- Write "cloud computing" not "AWS" or "GCP"
- Write "computer networks" not "TCP/IP" or "HTTP"
- Write "database management" not "MySQL" or "PostgreSQL"
- Write "programming" not "Python" or "Java" unless the language IS the skill
- Each skill must be 1-5 words, lowercase, no punctuation
- Essential skills: core competencies required by most job postings for this role
- Optional skills: valuable differentiators that strengthen a candidate
- Return 12-15 essential skills and 8-10 optional skills
- Context: students are Singapore undergraduates at SUTD, a technical design university
- Return ONLY valid JSON, no preamble, no markdown, no explanation"""

def build_prompt(career: str, pillar: str) -> str:
    # Sanitise career string to remove special characters that break JSON
    career_clean = career.replace("/", " or ").replace("&", "and")
    return f"""Career goal: {career_clean}
Student pillar at SUTD: {pillar}

Return a JSON object with exactly this structure:
{{
  "career": "{career_clean}",
  "pillar": "{pillar}",
  "industry": "<industry sector>",
  "essential_skills": [
    "<conceptual skill 1>",
    "<conceptual skill 2>"
  ],
  "optional_skills": [
    "<conceptual skill 1>",
    "<conceptual skill 2>"
  ],
  "common_tools": [
    "<tool or library name>"
  ]
}}

The common_tools field is separate and should contain specific software,
libraries, or platforms associated with the role. This keeps tools out
of the skills matching pipeline."""


def get_pillar_for_career(career: str) -> str:
    """Return the first pillar that lists this career."""
    for pillar, careers in PILLAR_CAREERS.items():
        if career in careers:
            return pillar
    return "ISTD"


# ─────────────────────────────────────────────
# API call
# ─────────────────────────────────────────────

def generate_career_skills(
    client: OpenAI,
    career: str,
    pillar: str,
    max_retries: int = 3,
) -> dict | None:
    """
    Call GPT-4o-mini to generate skill profile for one career.
    Retries on failure up to max_retries times.
    """
    prompt = build_prompt(career, pillar)

    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                max_tokens=1024,
                response_format={"type": "json_object"},  # enforces valid JSON output
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": prompt},
                ],
            )

            response_text = response.choices[0].message.content.strip()
            parsed = json.loads(response_text)

            assert "essential_skills" in parsed
            assert "optional_skills"  in parsed
            assert isinstance(parsed["essential_skills"], list)
            assert isinstance(parsed["optional_skills"],  list)

            return parsed

        except json.JSONDecodeError as e:
            print(f"    Attempt {attempt+1}: JSON parse error — {e}")
        except AssertionError:
            print(f"    Attempt {attempt+1}: Missing required fields")
        except Exception as e:
            print(f"    Attempt {attempt+1}: Error — {e}")

        time.sleep(2)

    return None

# ─────────────────────────────────────────────
# Cross-reference with course skills
# ─────────────────────────────────────────────

def build_skill_index(
    course_skills: list[dict],
    model: SentenceTransformer,
) -> tuple[list[str], list[list[str]], np.ndarray]:
    """
    Build a semantic index of all course skills.
    Returns:
      - skill_labels:   flat list of all unique skill strings
      - skill_courses:  parallel list of course codes per skill
      - skill_embeddings: embedding matrix (num_skills, embedding_dim)
    """
    # Collect all unique skills across all courses
    skill_to_courses = {}
    for course in course_skills:
        code = course.get("code", "")
        for skill in course.get("skills", []):
            skill_lower = skill.lower()
            if skill_lower not in skill_to_courses:
                skill_to_courses[skill_lower] = []
            if code not in skill_to_courses[skill_lower]:
                skill_to_courses[skill_lower].append(code)

    skill_labels  = list(skill_to_courses.keys())
    skill_courses = [skill_to_courses[s] for s in skill_labels]

    print(f"  Embedding {len(skill_labels)} unique course skills...")
    embeddings = model.encode(
        skill_labels,
        batch_size=16,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=True,
    )

    return skill_labels, skill_courses, embeddings


def find_covering_courses(
    skills: list[str],
    skill_labels: list[str],
    skill_courses: list[list[str]],
    skill_embeddings: np.ndarray,
    model: SentenceTransformer,
    threshold: float = SKILL_MATCH_THRESHOLD,
) -> dict[str, list[str]]:
    """
    For each career skill, find covering SUTD courses using
    semantic similarity against the course skill index.

    This replaces string matching — "python programming" now
    correctly matches "Python" and "programming" in course skills.
    """
    if not skills:
        return {}

    # Embed career skills
    career_skill_embeddings = model.encode(
        [s.lower() for s in skills],
        batch_size=32,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    # Cosine similarity: (num_career_skills, num_course_skills)
    similarities = np.dot(career_skill_embeddings, skill_embeddings.T)

    coverage = {}
    for i, skill in enumerate(skills):
        # Find all course skills above threshold
        matched_courses = set()
        above_threshold = np.where(similarities[i] >= threshold)[0]

        for idx in above_threshold:
            matched_courses.update(skill_courses[idx])

        coverage[skill] = sorted(matched_courses)

    return coverage


def compute_coverage_rate(
    essential_skills: list[str],
    coverage: dict[str, list[str]],
) -> float:
    """Percentage of essential skills covered by at least one SUTD course."""
    if not essential_skills:
        return 0.0
    covered = sum(1 for s in essential_skills if coverage.get(s))
    return round(covered / len(essential_skills), 3)


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def run_mapper():
    print("=" * 60)
    print("LLM Career-Skill Mapper")
    print("=" * 60)

    # ── Load course skills
    with open(COURSE_SKILLS_FILE, encoding="utf-8") as f:
        course_skills = json.load(f)
    print(f"\nLoaded {len(course_skills)} course skill profiles")

    # ── Build semantic skill index
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"\nLoading SentenceTransformer on {device.upper()}...")
    model = SentenceTransformer("all-MiniLM-L6-v2", device=device)

    print("Building semantic course skill index...")
    skill_labels, skill_courses, skill_embeddings = build_skill_index(
        course_skills, model
    )
    print(f"Index built: {len(skill_labels)} unique skills")

    # ── Initialise OpenAI client
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY not found in .env")
    client = OpenAI(api_key=api_key)
    print(f"\nOpenAI client initialised")
    print(f"Generating skill profiles for {len(CAREER_GOALS)} careers...\n")
    print("-" * 60)

    # ── Generate skill profile for each career
    careers_map = {}
    failed      = []

    for i, career in enumerate(CAREER_GOALS):
        pillar = get_pillar_for_career(career)
        print(f"[{i+1:2}/{len(CAREER_GOALS)}] {career} ({pillar})", end=" ... ", flush=True)

        result = generate_career_skills(client, career, pillar)

        if result:
            # Semantic cross-reference with SUTD courses
            essential_coverage = find_covering_courses(
                result["essential_skills"],
                skill_labels, skill_courses, skill_embeddings, model,
            )
            optional_coverage = find_covering_courses(
                result["optional_skills"],
                skill_labels, skill_courses, skill_embeddings, model,
            )
            coverage_rate = compute_coverage_rate(
                result["essential_skills"], essential_coverage
            )

            careers_map[career] = {
                "pillar":             pillar,
                "industry":           result.get("industry", ""),
                "essential_skills":   result["essential_skills"],
                "optional_skills":    result["optional_skills"],
                "essential_coverage": essential_coverage,
                "optional_coverage":  optional_coverage,
                "coverage_rate":      coverage_rate,
            }

            covered_count = sum(
                1 for s in result["essential_skills"]
                if essential_coverage.get(s)
            )
            print(
                f"{len(result['essential_skills'])} essential, "
                f"{len(result['optional_skills'])} optional, "
                f"{covered_count}/{len(result['essential_skills'])} covered"
            )
        else:
            failed.append(career)
            print("FAILED")

        time.sleep(API_DELAY)

    # ── Save output
    # Also save the flat skill_to_courses mapping for graph loader
    skill_to_courses_flat = {
        skill_labels[i]: skill_courses[i]
        for i in range(len(skill_labels))
        if skill_courses[i]
    }

    output = {
        "careers":          careers_map,
        "skill_to_courses": skill_to_courses_flat,
        "pillar_careers":   PILLAR_CAREERS,
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    # ── Summary
    print("\n" + "=" * 60)
    print(f"✅ Saved career skills map to {OUTPUT_FILE}")
    print(f"   Careers mapped:  {len(careers_map)}")
    print(f"   Failed:          {len(failed)}")

    avg_coverage = (
        sum(c["coverage_rate"] for c in careers_map.values()) / len(careers_map)
        if careers_map else 0
    )
    print(f"   Avg coverage rate: {avg_coverage*100:.0f}%")

    # ── Print sample
    sample_career = "Machine Learning Engineer"
    sample = careers_map.get(sample_career, {})
    if sample:
        print(f"\n--- Sample: {sample_career} ---")
        print(f"  Industry: {sample['industry']}")
        print(f"  Essential skills:")
        for skill in sample["essential_skills"]:
            courses = sample["essential_coverage"].get(skill, [])
            icon    = "✅" if courses else "❌"
            print(f"    {icon} {skill:35s} → {courses[:3]}")
        print(f"  Coverage rate: {sample['coverage_rate']*100:.0f}%")

if __name__ == "__main__":
    run_mapper()