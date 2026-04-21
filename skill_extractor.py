"""
skill_extractor.py
Uses GPT-4o-mini to extract skills from SUTD course content.
Processes description, learning objectives, and measurable outcomes.

Usage:
    python skill_extractor.py
Output:
    data/course_skills.json
"""

import json
import os
import time
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────

DATA_DIR       = Path(__file__).parent / "data"
COURSES_FILE   = DATA_DIR / "sutd_courses.json"
OUTPUT_FILE    = DATA_DIR / "course_skills.json"

API_DELAY      = 0.5   # seconds between API calls
MAX_RETRIES    = 3


# ─────────────────────────────────────────────
# Prompt
# ─────────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert academic skills taxonomist. 
Your job is to extract the technical skills and knowledge competencies 
taught in university courses.

Critical rules:
- Extract CONCEPTUAL skills and knowledge areas, not tools or libraries
- Write "machine learning" not "scikit-learn" or "tensorflow"
- Write "statistical analysis" not "R" or "SPSS"  
- Write "programming" not "Python" or "Java" unless the language IS the skill
- Write "data structures" not "arrays" or "linked lists"
- Each skill must be 1-5 words, lowercase, no punctuation
- Only extract skills explicitly taught — do not infer or assume
- Ignore administrative content like "group work", "presentations", "attendance"
- Return 5-12 skills per course depending on course content richness
- Return ONLY valid JSON, no preamble, no markdown"""


def build_prompt(course: dict) -> str:
    """Build the extraction prompt for one course."""
    code        = course.get("code", "")
    name        = course.get("name", "")
    description = course.get("description", "").strip()
    objectives  = "\n".join(
        f"- {obj}" for obj in course.get("learning_objectives", [])
    )
    outcomes    = "\n".join(
        f"- {out}" for out in course.get("measurable_outcomes", [])
    )

    # Only include sections that have content
    sections = [f"Course: {code} {name}"]
    if description:
        sections.append(f"Description:\n{description}")
    if objectives:
        sections.append(f"Learning objectives:\n{objectives}")
    if outcomes:
        sections.append(f"Measurable outcomes:\n{outcomes}")

    sections.append("""
Return a JSON object with exactly this structure:
{
  "code": "<course code>",
  "skills": [
    "<skill 1>",
    "<skill 2>"
  ]
}""")

    return "\n\n".join(sections)


# ─────────────────────────────────────────────
# Extraction
# ─────────────────────────────────────────────

def has_content(course: dict) -> bool:
    """Check if course has enough text for meaningful extraction."""
    description = course.get("description", "")
    objectives  = course.get("learning_objectives", [])
    outcomes    = course.get("measurable_outcomes", [])
    total_text  = description + " ".join(objectives) + " ".join(outcomes)
    return len(total_text.strip()) >= 50


def extract_skills(
    client: OpenAI,
    course: dict,
) -> dict | None:
    """
    Call GPT-4o-mini to extract skills from one course.
    Returns parsed dict or None on failure.
    """
    prompt = build_prompt(course)

    for attempt in range(MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                max_tokens=512,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": prompt},
                ],
            )

            response_text = response.choices[0].message.content.strip()
            parsed        = json.loads(response_text)

            # Validate
            assert "skills" in parsed
            assert isinstance(parsed["skills"], list)

            # Normalise: lowercase, strip whitespace
            parsed["skills"] = [
                s.lower().strip()
                for s in parsed["skills"]
                if isinstance(s, str) and len(s.strip()) > 2
            ]

            return {
                "code":   course.get("code", ""),
                "name":   course.get("name", ""),
                "skills": parsed["skills"],
            }

        except json.JSONDecodeError as e:
            print(f"\n    Attempt {attempt+1}: JSON error — {e}")
        except AssertionError:
            print(f"\n    Attempt {attempt+1}: Missing skills field")
        except Exception as e:
            print(f"\n    Attempt {attempt+1}: Error — {e}")

        time.sleep(2)

    return None


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def run_extraction():
    print("=" * 60)
    print("GPT-4o-mini Course Skill Extractor")
    print("=" * 60)

    # Load courses
    with open(COURSES_FILE, encoding="utf-8") as f:
        courses = json.load(f)
    print(f"\nLoaded {len(courses)} courses")

    # Initialise client
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY not found in .env")
    client = OpenAI(api_key=api_key)
    print(f"OpenAI client initialised")
    print(f"\nExtracting skills from {len(courses)} courses...")
    print("-" * 60)

    results  = []
    skipped  = []
    failed   = []

    for i, course in enumerate(courses):
        code = course.get("code", "?")
        name = course.get("name", "")[:40]
        print(f"[{i+1:3}/{len(courses)}] {code} {name}", end=" ... ", flush=True)

        if not has_content(course):
            skipped.append(code)
            print("skip (no content)")
            continue

        result = extract_skills(client, course)

        if result:
            results.append(result)
            print(f"{len(result['skills'])} skills")
        else:
            failed.append(code)
            print("FAILED")

        time.sleep(API_DELAY)

    # Save
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    # Summary
    total_skills = sum(len(r["skills"]) for r in results)
    avg_skills   = total_skills / len(results) if results else 0

    print("\n" + "=" * 60)
    print(f"✅ Saved {len(results)} course skill profiles to {OUTPUT_FILE}")
    print(f"   Skipped (no content): {len(skipped)}")
    print(f"   Failed:               {len(failed)}")
    print(f"   Total skills:         {total_skills}")
    print(f"   Average per course:   {avg_skills:.1f}")

    # Sample
    sample = next(
        (r for r in results if r["code"] == "40.319"),
        results[0] if results else None
    )
    if sample:
        print(f"\n--- Sample: {sample['code']} {sample['name']} ---")
        for skill in sample["skills"]:
            print(f"  • {skill}")


if __name__ == "__main__":
    run_extraction()