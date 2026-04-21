"""
recommender.py
Orchestrates Cypher queries into a full recommendation pipeline.

Pipeline:
  1. Gap analysis      → what skills does the student lack?
  2. Candidate scoring → which modules cover those skills?
  3. Term scheduling   → plan modules across remaining terms
  4. Explanations      → why was each module recommended?
"""

import os
from neo4j import GraphDatabase
from dotenv import load_dotenv
from curriculum import (
    get_auto_completed_codes, 
    get_mandatory_for_remaining_terms, 
    get_mandatory_codes
)
from tracks_and_minors import (
    get_track_progress,
    get_minor_progress,
    get_tracks_for_pillar,
    get_minors_for_pillar,
    score_track_for_career,
    score_minor_for_career,
    SPECIALISATION_TRACKS,
    MINOR_PROGRAMMES,
)
from queries import (
    get_skill_gap,
    get_acquired_skills,
    get_candidate_modules,
    prereqs_satisfied,
    get_explanation_path,
    get_careers_for_pillar,
    get_all_modules,
    get_track_module_scores,
    get_minor_module_scores,
)

load_dotenv()

# ─────────────────────────────────────────────
# Neo4j connection
# ─────────────────────────────────────────────

def get_driver():
    return GraphDatabase.driver(
        os.getenv("NEO4J_URI"),
        auth=(os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD")),
    )


# ─────────────────────────────────────────────
# Term scheduler
# ─────────────────────────────────────────────

def schedule_terms(
    candidates: list[dict],
    completed_codes: list[str],
    current_term: int,
    session,
    max_credits_per_term: int = 48,
    max_modules_per_term: int = 5,
) -> dict:
    """
    Greedy topological scheduler.
    Fills remaining terms with top-scored candidate modules,
    respecting four hard constraints:

    1. Prerequisites — all direct prereqs must be in completed
       or scheduled in an earlier term
    2. Term availability — module must be offered in that term
    3. Credit limit — sum of credits per term ≤ max_credits_per_term
    4. Module count — max modules per term ≤ max_modules_per_term

    Priority ordering (scheduled first):
      freshmore_core → core → track_core → core_elective
      → capstone → elective → freshmore_elective

    Returns {term_number: [list of scheduled modules]}
    """
    type_priority = {
        "freshmore_core":     0,
        "core":               1,
        "track_core":         2,
        "core_elective":      3,
        "capstone":           4,
        "elective":           5,
        "freshmore_elective": 6,
    }

    # Sort: mandatory first, then by score descending
    sorted_candidates = sorted(
        candidates,
        key=lambda x: (
            type_priority.get(x.get("course_type", "elective"), 5),
            -x.get("score", 0),
        )
    )

    remaining_terms = list(range(current_term + 1, 9))
    plan            = {t: [] for t in remaining_terms}
    scheduled       = set()
    unschedulable   = []

    # Multiple passes to resolve prerequisite chains
    # e.g. A requires B requires C — needs 3 passes to fully schedule
    for _ in range(len(remaining_terms)):
        progress = False

        for term in remaining_terms:
            term_credits = sum(m["credits"] for m in plan[term])
            term_count   = len(plan[term])

            # Modules scheduled in earlier terms count as "completed"
            # for prerequisite checking
            earlier_scheduled = {
                m["code"]
                for t, mods in plan.items()
                if t < term
                for m in mods
            }
            available = set(completed_codes) | earlier_scheduled

            for candidate in sorted_candidates:
                code = candidate["code"]
                if code in scheduled:
                    continue

                # Constraint 1: term availability
                terms_offered = candidate.get("terms", [])
                if terms_offered and term not in terms_offered:
                    continue

                # Constraint 2: credits
                if term_credits + candidate.get("credits", 12) > max_credits_per_term:
                    continue

                # Constraint 3: module count
                if term_count >= max_modules_per_term:
                    continue

                # Constraint 4: prerequisites
                if not prereqs_satisfied(session, code, list(available)):
                    continue

                # Schedule it
                plan[term].append(candidate)
                scheduled.add(code)
                term_credits += candidate.get("credits", 12)
                term_count   += 1
                progress      = True

        if not progress:
            break

    # Collect unschedulable candidates
    for c in sorted_candidates:
        if c["code"] not in scheduled:
            unschedulable.append(c)

    if unschedulable:
        plan["unschedulable"] = unschedulable

    return plan


# ─────────────────────────────────────────────
# Main recommendation function
# ─────────────────────────────────────────────

def recommend(
    completed_codes: list[str],
    current_term: int,
    career_goal: str,
    pillar: str,
    minor_id: str | None = None,
    max_credits_per_term: int = 48,
    top_n_candidates: int = 30,
) -> dict:
    """
    Full recommendation pipeline with track and minor awareness.

    Scoring layers:
      Career essential skill covered   → +3 per skill
      Career optional skill covered    → +1 per skill
      Minor mandatory course           → +5 (if minor chosen)
      Minor elective course            → +2 (if minor chosen)
      Track core course                → +2
      Track recommended elective       → +1
    """
    driver = get_driver()

    auto_codes    = get_auto_completed_codes(pillar, current_term)
    all_completed = list(set(completed_codes) | set(auto_codes))
    mandatory_codes  = get_mandatory_codes(pillar)
    mandatory_ahead  = get_mandatory_for_remaining_terms(pillar, current_term)

    with driver.session() as session:

        # ── Gap analysis
        acquired = get_acquired_skills(session, all_completed)
        gap      = get_skill_gap(session, career_goal, all_completed)

        if not gap["essential"] and not gap["optional"]:
            driver.close()
            return {
                "status":          "complete",
                "message":         f"You already have all key skills for {career_goal}.",
                "acquired_skills": acquired,
                "skill_gap":       gap,
            }

        # ── Get career-based candidates
        candidates = get_candidate_modules(
            session, career_goal, all_completed, pillar
        )
        candidates = [c for c in candidates if c["code"] not in mandatory_codes]

        # ── Build track boost scores across all pillar tracks
        track_boost: dict[str, int] = {}
        all_tracks = get_tracks_for_pillar(pillar)
        for track in all_tracks:
            scores = get_track_module_scores(
                session, track["id"], all_completed
            )
            for code, boost in scores.items():
                track_boost[code] = track_boost.get(code, 0) + boost

        # ── Build minor boost scores if minor chosen
        minor_boost: dict[str, int] = {}
        if minor_id:
            minor_boost = get_minor_module_scores(
                session, minor_id, all_completed
            )

        # ── Apply boosts to candidate scores
        for candidate in candidates:
            code = candidate["code"]
            candidate["score"] = (
                candidate.get("score", 0)
                + track_boost.get(code, 0)
                + minor_boost.get(code, 0)
            )

        # ── Also add zero-career-score candidates that satisfy minor/track
        # (courses with no career skill match but important for minor/track)
        candidate_codes = {c["code"] for c in candidates}
        all_module_codes = {
            code
            for code in list(track_boost.keys()) + list(minor_boost.keys())
            if code not in candidate_codes
               and code not in all_completed
               and code not in mandatory_codes
        }
        for code in all_module_codes:
            boost = track_boost.get(code, 0) + minor_boost.get(code, 0)
            if boost > 0:
                # Fetch module metadata
                meta = session.run("""
                MATCH (m:Module {code: $code})
                RETURN m.code AS code, m.name AS name,
                       m.course_type AS course_type, m.terms AS terms,
                       m.credits AS credits, m.description AS description
                """, {"code": code}).single()
                if meta:
                    candidates.append({
                        "code":             meta["code"],
                        "name":             meta["name"],
                        "course_type":      meta["course_type"],
                        "terms":            meta["terms"],
                        "credits":          meta["credits"],
                        "description":      meta["description"],
                        "score":            boost,
                        "essential_skills": [],
                        "optional_skills":  [],
                    })

        # Re-sort after boosting
        candidates = sorted(candidates, key=lambda x: x["score"], reverse=True)
        top_candidates = candidates[:top_n_candidates]

        # ── Schedule
        term_plan = schedule_terms(
            top_candidates, all_completed, current_term,
            session, max_credits_per_term=max_credits_per_term,
        )

        # ── Explanations
        explanations = {}
        for term, modules in term_plan.items():
            if term == "unschedulable":
                continue
            for mod in modules:
                explanations[mod["code"]] = get_explanation_path(
                    session, mod["code"], career_goal, all_completed
                )

        # ── Track progress for all pillar tracks
        track_progress = [
            get_track_progress(t["id"], all_completed)
            for t in all_tracks
        ]
        track_progress.sort(key=lambda x: (
            -(x["cores_done"] + x["electives_done"])
        ))

        # ── Minor progress
        minor_progress = None
        if minor_id:
            minor_progress = get_minor_progress(minor_id, all_completed)

        coverage_summary = {
            "total_essential": len(gap["essential"]) + len(acquired),
            "already_covered": len(acquired),
            "gap_essential":   len(gap["essential"]),
            "gap_optional":    len(gap["optional"]),
        }

    driver.close()

    return {
        "status":           "ok",
        "career_goal":      career_goal,
        "current_term":     current_term,
        "pillar":           pillar,
        "minor_id":         minor_id,
        "acquired_skills":  acquired,
        "skill_gap":        gap,
        "top_candidates":   top_candidates,
        "term_plan":        term_plan,
        "mandatory_ahead":  mandatory_ahead,
        "explanations":     explanations,
        "track_progress":   track_progress,
        "minor_progress":   minor_progress,
        "coverage_summary": coverage_summary,
        "auto_completed":   auto_codes,
    }


# ─────────────────────────────────────────────
# Helper functions for the frontend
# ─────────────────────────────────────────────

def get_all_courses() -> list[dict]:
    """Return all modules for populating the UI dropdown."""
    driver = get_driver()
    with driver.session() as session:
        modules = get_all_modules(session)
    driver.close()
    return modules


def get_careers_by_pillar(pillar: str) -> list[str]:
    """Return career options for a given pillar."""
    driver = get_driver()
    with driver.session() as session:
        careers = get_careers_for_pillar(session, pillar)
    driver.close()
    return careers


# ─────────────────────────────────────────────
# Quick test
# ─────────────────────────────────────────────

if __name__ == "__main__":
    print("Testing recommender...")

    result = recommend(
        completed_codes=["10.001", "10.002", "10.014", "50.001", "50.002"],
        current_term=4,
        career_goal="Machine Learning Engineer",
        pillar="ISTD",
    )

    print(f"\nStatus: {result['status']}")
    print(f"Essential gap: {result['skill_gap']['essential']}")
    print(f"\nTerm Plan:")
    for term, mods in result["term_plan"].items():
        if term == "unschedulable":
            continue
        print(f"  Term {term}:")
        for m in mods:
            print(f"    {m['code']} {m['name']} (score={m['score']})")

    print(f"\nSample explanation:")
    if result["explanations"]:
        first = next(iter(result["explanations"].values()))
        print(f"  {first['code']} {first['name']}")
        for s in first["skills"]:
            print(f"    [{s['importance']}] {s['skill']}")
        print(f"  Met prereqs:   {first['met_prereqs']}")
        print(f"  Unmet prereqs: {first['unmet_prereqs']}")