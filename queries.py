"""
queries.py
All Cypher queries for the SUTD Course Planner.
Each function takes a Neo4j session and returns structured results.
"""

from neo4j import Session


# ─────────────────────────────────────────────
# Student context queries
# ─────────────────────────────────────────────

def get_acquired_skills(session: Session, completed_codes: list[str]) -> list[str]:
    """
    Return all skills taught by the student's completed modules.
    These are the skills the student already has.
    """
    result = session.run("""
    MATCH (m:Module)-[:TEACHES]->(s:Skill)
    WHERE m.code IN $codes
    RETURN DISTINCT s.name AS skill
    ORDER BY skill
    """, {"codes": completed_codes})
    return [r["skill"] for r in result]


def get_career_skills(
    session: Session,
    career_name: str,
    importance: str = None,
) -> list[dict]:
    """
    Return all skills required for a career goal.
    Optionally filter by importance ('essential' or 'optional').

    Returns list of {skill, importance} dicts.
    """
    if importance:
        result = session.run("""
        MATCH (s:Skill)-[r:REQUIRED_FOR]->(c:Career {name: $career})
        WHERE r.importance = $importance
        RETURN s.name AS skill, r.importance AS importance
        ORDER BY skill
        """, {"career": career_name, "importance": importance})
    else:
        result = session.run("""
        MATCH (s:Skill)-[r:REQUIRED_FOR]->(c:Career {name: $career})
        RETURN s.name AS skill, r.importance AS importance
        ORDER BY importance, skill
        """, {"career": career_name})
    return [{"skill": r["skill"], "importance": r["importance"]} for r in result]


def get_skill_gap(
    session: Session,
    career_name: str,
    completed_codes: list[str],
) -> dict[str, list[str]]:
    """
    Core gap analysis query.
    Returns skills required for the career that the student does NOT yet have,
    split into essential and optional gaps.

    Graph traversal:
    Career ←[:REQUIRED_FOR]- Skill
    then check if any completed Module -[:TEACHES]-> that Skill
    """
    result = session.run("""
    MATCH (s:Skill)-[r:REQUIRED_FOR]->(c:Career {name: $career})

    // Check if student already has this skill via completed modules
    OPTIONAL MATCH (m:Module)-[:TEACHES]->(s)
    WHERE m.code IN $codes

    WITH s, r.importance AS importance, collect(m.code) AS teaching_modules
    WHERE size(teaching_modules) = 0   // student does NOT have this skill

    RETURN s.name AS skill, importance
    ORDER BY importance, skill
    """, {"career": career_name, "codes": completed_codes})

    gap = {"essential": [], "optional": []}
    for r in result:
        gap[r["importance"]].append(r["skill"])
    return gap

def get_track_module_scores(
    session: Session,
    track_id: str,
    completed_codes: list[str],
) -> dict[str, int]:
    """
    Return a dict of {module_code: boost_score} for modules in a track
    that the student hasn't yet completed.
    Core courses score 2, recommended electives score 1.
    Used to boost track-relevant modules in candidate scoring.
    """
    result = session.run("""
    MATCH (t:Track {id: $track_id})-[r]->(m:Module)
    WHERE NOT m.code IN $codes
      AND (type(r) = 'REQUIRES_CORE' OR type(r) = 'RECOMMENDS')
    RETURN m.code AS code,
           CASE type(r) WHEN 'REQUIRES_CORE' THEN 2 ELSE 1 END AS boost
    """, {"track_id": track_id, "codes": completed_codes})
    return {r["code"]: r["boost"] for r in result}


def get_minor_module_scores(
    session: Session,
    minor_id: str,
    completed_codes: list[str],
) -> dict[str, int]:
    """
    Return a dict of {module_code: boost_score} for modules in a minor
    that the student hasn't yet completed.
    Mandatory courses score 5, electives score 2.
    """
    result = session.run("""
    MATCH (mn:Minor {id: $minor_id})-[r]->(m:Module)
    WHERE NOT m.code IN $codes
      AND (type(r) = 'MINOR_MANDATORY' OR type(r) = 'MINOR_ELECTIVE')
    RETURN m.code AS code,
           CASE type(r) WHEN 'MINOR_MANDATORY' THEN 5 ELSE 2 END AS boost
    """, {"minor_id": minor_id, "codes": completed_codes})
    return {r["code"]: r["boost"] for r in result}


def get_tracks_for_pillar_query(session: Session, pillar: str) -> list[dict]:
    """Return all tracks for a pillar from the graph."""
    result = session.run("""
    MATCH (p:Pillar {code: $pillar})-[:HAS_TRACK]->(t:Track)
    RETURN t.id AS id, t.name AS name, t.description AS description
    ORDER BY t.name
    """, {"pillar": pillar})
    return [dict(r) for r in result]


def get_minors_for_pillar_query(session: Session, pillar: str) -> list[dict]:
    """Return all minors available to a pillar from the graph."""
    result = session.run("""
    MATCH (p:Pillar {code: $pillar})-[:OFFERS_MINOR]->(mn:Minor)
    RETURN mn.id AS id, mn.name AS name, mn.description AS description
    ORDER BY mn.name
    """, {"pillar": pillar})
    return [dict(r) for r in result]


# ─────────────────────────────────────────────
# Candidate module queries
# ─────────────────────────────────────────────

def get_candidate_modules(
    session: Session,
    career_name: str,
    completed_codes: list[str],
    pillar: str = None,
) -> list[dict]:
    """
    Find modules that teach gap skills for the career.
    Uses [:OFFERED_BY] relationship for pillar filtering
    instead of the pillars property.
    """
    params = {"career": career_name, "codes": completed_codes}

    if pillar:
        params["pillar"] = pillar
        pillar_filter = """
        AND (EXISTS {
            MATCH (m)-[:OFFERED_BY]->(p:Pillar)
            WHERE p.code IN [$pillar, 'SMT', 'HASS']
        } OR NOT EXISTS {
            MATCH (m)-[:OFFERED_BY]->(p:Pillar)
        })
        """
    else:
        pillar_filter = ""

    result = session.run(f"""
    MATCH (s:Skill)-[r:REQUIRED_FOR]->(c:Career {{name: $career}})
    OPTIONAL MATCH (done:Module)-[:TEACHES]->(s)
    WHERE done.code IN $codes

    WITH s, r.importance AS importance, collect(done.code) AS done_modules
    WHERE size(done_modules) = 0

    MATCH (m:Module)-[:TEACHES]->(s)
    WHERE NOT m.code IN $codes
    AND NOT EXISTS {{
        MATCH (m)-[:OFFERED_BY]->(hass:Pillar {{code: 'HASS'}})
    }}
    {pillar_filter}

    WITH m,
         importance,
         s.name AS skill_name,
         sum(CASE importance WHEN 'essential' THEN 3 ELSE 1 END) AS score,
         collect(CASE importance WHEN 'essential' THEN s.name ELSE null END) AS essential_skills,
         collect(CASE importance WHEN 'optional'  THEN s.name ELSE null END) AS optional_skills

    WITH m,
         sum(score) AS total_score,
         collect(DISTINCT CASE importance WHEN 'essential' THEN skill_name ELSE null END) AS essential_skills,
         collect(DISTINCT CASE importance WHEN 'optional'  THEN skill_name ELSE null END) AS optional_skills

    RETURN
        m.code        AS code,
        m.name        AS name,
        m.course_type AS course_type,
        m.terms       AS terms,
        m.credits     AS credits,
        m.description AS description,
        total_score   AS score,
        [x IN essential_skills WHERE x IS NOT NULL] AS essential_skills,
        [x IN optional_skills  WHERE x IS NOT NULL] AS optional_skills

    ORDER BY total_score DESC
    """, params)

    return [dict(r) for r in result]


def get_prerequisites(
    session: Session,
    module_code: str,
) -> list[str]:
    """
    Return direct prerequisite codes for a module.
    """
    result = session.run("""
    MATCH (m:Module {code: $code})-[:REQUIRES]->(prereq:Module)
    RETURN prereq.code AS code
    """, {"code": module_code})
    return [r["code"] for r in result]


def get_all_prerequisites_recursive(
    session: Session,
    module_code: str,
) -> list[str]:
    """
    Return ALL prerequisites recursively (transitive closure).
    Uses Cypher's variable-length path syntax.
    Useful for checking if a module is reachable given completed courses.
    """
    result = session.run("""
    MATCH (m:Module {code: $code})-[:REQUIRES*1..]->(prereq:Module)
    RETURN DISTINCT prereq.code AS code
    """, {"code": module_code})
    return [r["code"] for r in result]


def prereqs_satisfied(
    session: Session,
    module_code: str,
    completed_codes: list[str],
) -> bool:
    """
    Check if all direct prerequisites for a module are completed.
    Returns True if safe to schedule.
    """
    prereqs = get_prerequisites(session, module_code)
    if not prereqs:
        return True
    completed = set(completed_codes)
    return all(p in completed for p in prereqs)


# ─────────────────────────────────────────────
# Explanation queries
# ─────────────────────────────────────────────

def get_explanation_path(
    session: Session,
    module_code: str,
    career_name: str,
    completed_codes: list[str],
) -> dict:
    """
    Generate explanation data for one recommended module.
    Returns all information needed to explain WHY this module was recommended:
    - Which skills it teaches that the career requires
    - Which prerequisites are satisfied vs missing
    - Term availability and course type
    """
    # Skills this module teaches that the career needs
    skills_result = session.run("""
    MATCH (m:Module {code: $code})-[:TEACHES]->(s:Skill)-[r:REQUIRED_FOR]->(c:Career {name: $career})
    RETURN s.name AS skill, r.importance AS importance
    ORDER BY importance
    """, {"code": module_code, "career": career_name})

    skills = [{"skill": r["skill"], "importance": r["importance"]} for r in skills_result]

    # Prerequisite status
    prereqs    = get_prerequisites(session, module_code)
    completed  = set(completed_codes)
    met_prereqs   = [p for p in prereqs if p in completed]
    unmet_prereqs = [p for p in prereqs if p not in completed]

    # Module metadata
    meta = session.run("""
    MATCH (m:Module {code: $code})
    RETURN m.name AS name, m.course_type AS course_type,
           m.terms AS terms, m.credits AS credits,
           m.description AS description
    """, {"code": module_code}).single()

    return {
        "code":          module_code,
        "name":          meta["name"]        if meta else "",
        "course_type":   meta["course_type"] if meta else "",
        "terms":         meta["terms"]       if meta else [],
        "credits":       meta["credits"]     if meta else 12,
        "description":   meta["description"] if meta else "",
        "skills":        skills,
        "met_prereqs":   met_prereqs,
        "unmet_prereqs": unmet_prereqs,
    }


def get_careers_for_pillar(session: Session, pillar_code: str) -> list[str]:
    """Return career names targeted by a given pillar."""
    result = session.run("""
    MATCH (p:Pillar {code: $code})-[:TARGETS]->(c:Career)
    RETURN c.name AS career
    ORDER BY career
    """, {"code": pillar_code})
    return [r["career"] for r in result]


def get_all_modules(session: Session) -> list[dict]:
    """Return all modules with basic metadata for UI dropdowns."""
    result = session.run("""
    MATCH (m:Module)
    OPTIONAL MATCH (m)-[:OFFERED_BY]->(p:Pillar)
    RETURN m.code        AS code,
           m.name        AS name,
           m.course_type AS course_type,
           m.terms       AS terms,
           m.credits     AS credits,
           collect(p.code) AS pillars
    ORDER BY m.code
    """)
    return [dict(r) for r in result]