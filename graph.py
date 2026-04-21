"""
graph.py
Loads all data into Neo4j knowledge graph.
Run once after all three data files are generated.

Usage:
    python graph.py
"""

import json
import os
from pathlib import Path
from dotenv import load_dotenv
from neo4j import GraphDatabase
from tracks_and_minors import SPECIALISATION_TRACKS, MINOR_PROGRAMMES, PILLAR_TRACKS, PILLAR_MINORS

load_dotenv()

# ─────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────

URI      = os.getenv("NEO4J_URI")
USERNAME = os.getenv("NEO4J_USERNAME")
PASSWORD = os.getenv("NEO4J_PASSWORD")

DATA_DIR          = Path(__file__).parent / "data"
COURSES_FILE      = DATA_DIR / "sutd_courses.json"
COURSE_SKILLS_FILE = DATA_DIR / "course_skills.json"
CAREERS_FILE      = DATA_DIR / "career_skills_map.json"


# ─────────────────────────────────────────────
# Load source data
# ─────────────────────────────────────────────

def load_data() -> tuple[list, dict, dict]:
    with open(COURSES_FILE, encoding="utf-8") as f:
        courses = json.load(f)

    with open(COURSE_SKILLS_FILE, encoding="utf-8") as f:
        course_skills = json.load(f)

    with open(CAREERS_FILE, encoding="utf-8") as f:
        career_data = json.load(f)

    # Build code → skills lookup from course_skills.json
    code_to_skills = {
        r["code"]: r["skills"]
        for r in course_skills
        if r.get("code") and r.get("skills")
    }

    print(f"  Courses:          {len(courses)}")
    print(f"  Course skill profiles: {len(code_to_skills)}")
    print(f"  Careers:          {len(career_data['careers'])}")

    return courses, code_to_skills, career_data


# ─────────────────────────────────────────────
# Graph setup
# ─────────────────────────────────────────────

def clear_graph(session):
    session.run("MATCH (n) DETACH DELETE n")
    print("  Cleared existing graph")


def create_constraints(session):
    """
    Uniqueness constraints serve two purposes:
    - Prevent duplicate nodes on re-runs
    - Speed up MERGE operations (Neo4j uses constraint index for lookup)
    """
    constraints = [
        "CREATE CONSTRAINT module_code   IF NOT EXISTS FOR (m:Module)   REQUIRE m.code     IS UNIQUE",
        "CREATE CONSTRAINT skill_name    IF NOT EXISTS FOR (s:Skill)    REQUIRE s.name     IS UNIQUE",
        "CREATE CONSTRAINT career_name   IF NOT EXISTS FOR (c:Career)   REQUIRE c.name     IS UNIQUE",
        "CREATE CONSTRAINT industry_name IF NOT EXISTS FOR (i:Industry) REQUIRE i.name     IS UNIQUE",
        "CREATE CONSTRAINT pillar_code   IF NOT EXISTS FOR (p:Pillar)   REQUIRE p.code     IS UNIQUE",
        "CREATE CONSTRAINT track_id      IF NOT EXISTS FOR (t:Track)    REQUIRE t.id       IS UNIQUE",
        "CREATE CONSTRAINT minor_id      IF NOT EXISTS FOR (mn:Minor)   REQUIRE mn.id      IS UNIQUE",
    ]
    for c in constraints:
        session.run(c)
    print("  Constraints created")


# ─────────────────────────────────────────────
# Node loaders
# ─────────────────────────────────────────────

def load_pillar_nodes(session):
    """
    Create one Pillar node per SUTD pillar.
    Pillars are a first-class entity in the graph — they link
    modules to academic programmes and careers to programmes.
    """
    pillars = [
        {"code": "ASD",  "name": "Architecture and Sustainable Design"},
        {"code": "DAI",  "name": "Design and Artificial Intelligence"},
        {"code": "EPD",  "name": "Engineering Product Development"},
        {"code": "ESD",  "name": "Engineering Systems and Design"},
        {"code": "HASS", "name": "Humanities, Arts and Social Sciences"},
        {"code": "ISTD", "name": "Information Systems Technology and Design"},
        {"code": "SMT",  "name": "Science, Mathematics and Technology"},
    ]
    query = """
    MERGE (p:Pillar {code: $code})
    SET p.name = $name
    """
    for pillar in pillars:
        session.run(query, pillar)
    print(f"  Created {len(pillars)} Pillar nodes")


def load_module_nodes(session, courses: list, code_to_skills: dict):
    """
    Create one Module node per course.
    Includes all metadata scraped in Lesson 2.
    Also creates [:BELONGS_TO_PILLAR] edges from Module to Pillar.
    """
    module_query = """
    MERGE (m:Module {code: $code})
    SET m.name                = $name,
        m.description         = $description,
        m.course_type         = $course_type,
        m.terms               = $terms,
        m.credits             = $credits,
        m.learning_objectives = $learning_objectives,
        m.measurable_outcomes = $measurable_outcomes,
        m.url                 = $url
    """
    pillar_query = """
    MATCH (m:Module {code: $code})
    MATCH (p:Pillar {code: $pillar})
    MERGE (m)-[:OFFERED_BY]->(p)
    """
    count = 0
    for course in courses:
        code = course.get("code", "")
        if not code:
            continue

        session.run(module_query, {
            "code":                code,
            "name":                course.get("name", ""),
            "description":         course.get("description", ""),
            "course_type":         course.get("course_type", "elective"),
            "terms":               course.get("terms", []),
            "credits":             course.get("credits", 12),
            "learning_objectives": course.get("learning_objectives", []),
            "measurable_outcomes": course.get("measurable_outcomes", []),
            "url":                 course.get("url", ""),
        })
        count += 1

        # Link to pillar(s)
        for pillar in course.get("pillars", []):
            session.run(pillar_query, {"code": code, "pillar": pillar})

    print(f"  Created {count} Module nodes")


def load_skill_nodes_and_teaches(session, code_to_skills: dict):
    """
    Create Skill nodes and [:TEACHES] edges from Module to Skill.
    One Skill node per unique skill label — shared across courses.
    """
    skill_query = "MERGE (s:Skill {name: $name})"
    teaches_query = """
    MATCH (m:Module {code: $code})
    MATCH (s:Skill  {name: $skill})
    MERGE (m)-[:TEACHES]->(s)
    """
    skill_count   = 0
    teaches_count = 0
    all_skills    = set()

    for code, skills in code_to_skills.items():
        for skill in skills:
            if skill not in all_skills:
                session.run(skill_query, {"name": skill})
                all_skills.add(skill)
                skill_count += 1

            result  = session.run(teaches_query, {"code": code, "skill": skill})
            summary = result.consume()
            teaches_count += summary.counters.relationships_created

    print(f"  Created {skill_count} Skill nodes")
    print(f"  Created {teaches_count} [:TEACHES] relationships")


def load_requires_relationships(session, courses: list):
    """
    Create [:REQUIRES] edges between Module nodes.
    Uses all_requirement_codes which merges prerequisites and co-requisites.
    Skips references to modules not in the catalog (graceful degradation).
    """
    query = """
    MATCH (a:Module {code: $course_code})
    MATCH (b:Module {code: $prereq_code})
    MERGE (a)-[:REQUIRES]->(b)
    """
    count   = 0
    skipped = 0

    for course in courses:
        code      = course.get("code", "")
        req_codes = course.get("all_requirement_codes", [])
        for prereq in req_codes:
            result  = session.run(query, {
                "course_code": code,
                "prereq_code": prereq,
            })
            summary = result.consume()
            if summary.counters.relationships_created > 0:
                count += 1
            else:
                skipped += 1

    print(f"  Created {count} [:REQUIRES] relationships")
    if skipped:
        print(f"  Skipped {skipped} (prerequisite not in catalog)")


def load_career_nodes(session, career_data: dict):
    """
    Create Career and Industry nodes.
    Create [:REQUIRED_FOR] edges from Skill to Career with importance property.
    Create [:BELONGS_TO] edges from Career to Industry.
    Create [:TARGETS] edges from Pillar to Career.
    """
    career_query   = "MERGE (c:Career {name: $name}) SET c.industry = $industry"
    industry_query = "MERGE (i:Industry {name: $name})"
    belongs_query  = """
    MATCH (c:Career   {name: $career})
    MATCH (i:Industry {name: $industry})
    MERGE (c)-[:BELONGS_TO]->(i)
    """
    required_query = """
    MATCH (s:Skill  {name: $skill})
    MATCH (c:Career {name: $career})
    MERGE (s)-[r:REQUIRED_FOR]->(c)
    SET r.importance = $importance
    """
    targets_query = """
    MATCH (p:Pillar {code: $pillar})
    MATCH (c:Career {name: $career})
    MERGE (p)-[:TARGETS]->(c)
    """

    career_count   = 0
    industry_count = 0
    required_count = 0
    industries_seen = set()

    careers     = career_data.get("careers", {})
    pillar_map  = career_data.get("pillar_careers", {})

    for career_name, career_info in careers.items():
        industry = career_info.get("industry", "Tech")

        # Career node
        session.run(career_query, {
            "name":     career_name,
            "industry": industry,
        })
        career_count += 1

        # Industry node
        if industry not in industries_seen:
            session.run(industry_query, {"name": industry})
            industries_seen.add(industry)
            industry_count += 1

        # Career → Industry
        session.run(belongs_query, {
            "career":   career_name,
            "industry": industry,
        })

        # Essential skills → Career
        for skill in career_info.get("essential_skills", []):
            result = session.run(required_query, {
                "skill":      skill,
                "career":     career_name,
                "importance": "essential",
            })
            required_count += result.consume().counters.relationships_created

        # Optional skills → Career
        for skill in career_info.get("optional_skills", []):
            result = session.run(required_query, {
                "skill":      skill,
                "career":     career_name,
                "importance": "optional",
            })
            required_count += result.consume().counters.relationships_created

    # Pillar → Career [:TARGETS] edges
    targets_count = 0
    for pillar_code, career_list in pillar_map.items():
        for career_name in career_list:
            result = session.run(targets_query, {
                "pillar": pillar_code,
                "career": career_name,
            })
            targets_count += result.consume().counters.relationships_created

    print(f"  Created {career_count} Career nodes")
    print(f"  Created {industry_count} Industry nodes")
    print(f"  Created {required_count} [:REQUIRED_FOR] relationships")
    print(f"  Created {targets_count} [:TARGETS] relationships")

def load_tracks(session, courses: list):
    """
    Create Track nodes and relationships.
    [:HAS_TRACK]     Pillar → Track
    [:REQUIRES_CORE] Track  → Module (core course)
    [:RECOMMENDS]    Track  → Module (elective)
    """
    track_query  = """
    MERGE (t:Track {id: $id})
    SET t.name        = $name,
        t.pillar      = $pillar,
        t.description = $description,
        t.min_cores   = $min_cores,
        t.min_electives = $min_electives
    """
    pillar_query = """
    MATCH (p:Pillar {code: $pillar})
    MATCH (t:Track  {id: $track_id})
    MERGE (p)-[:HAS_TRACK]->(t)
    """
    core_query = """
    MATCH (t:Track   {id: $track_id})
    MATCH (m:Module  {code: $code})
    MERGE (t)-[:REQUIRES_CORE {group_index: $group_index}]->(m)
    """
    elective_query = """
    MATCH (t:Track  {id: $track_id})
    MATCH (m:Module {code: $code})
    MERGE (t)-[:RECOMMENDS]->(m)
    """

    track_count = 0
    core_count  = 0
    elec_count  = 0

    existing_codes = {c.get("code") for c in courses if c.get("code")}

    for track_id, track in SPECIALISATION_TRACKS.items():
        session.run(track_query, {
            "id":             track_id,
            "name":           track["name"],
            "pillar":         track["pillar"],
            "description":    track["description"],
            "min_cores":      track["min_cores"],
            "min_electives":  track["min_electives"],
        })
        track_count += 1

        session.run(pillar_query, {
            "pillar":    track["pillar"],
            "track_id":  track_id,
        })

        for i, group in enumerate(track.get("cores", [])):
            for code in group:
                if code in existing_codes:
                    session.run(core_query, {
                        "track_id":    track_id,
                        "code":        code,
                        "group_index": i,
                    })
                    core_count += 1

        for code in track.get("electives", []):
            if code in existing_codes:
                session.run(elective_query, {
                    "track_id": track_id,
                    "code":     code,
                })
                elec_count += 1

    print(f"  Created {track_count} Track nodes")
    print(f"  Created {core_count} [:REQUIRES_CORE] relationships")
    print(f"  Created {elec_count} [:RECOMMENDS] relationships")


def load_minors(session, courses: list):
    """
    Create Minor nodes and relationships.
    [:OFFERS_MINOR]    Pillar → Minor
    [:MINOR_MANDATORY] Minor  → Module (mandatory course)
    [:MINOR_ELECTIVE]  Minor  → Module (approved elective)
    """
    minor_query   = """
    MERGE (mn:Minor {id: $id})
    SET mn.name               = $name,
        mn.offered_by         = $offered_by,
        mn.description        = $description,
        mn.min_mandatory      = $min_mandatory,
        mn.min_electives      = $min_electives
    """
    pillar_query  = """
    MATCH (p:Pillar {code: $pillar})
    MATCH (mn:Minor {id: $minor_id})
    MERGE (p)-[:OFFERS_MINOR]->(mn)
    """
    mandatory_query = """
    MATCH (mn:Minor  {id: $minor_id})
    MATCH (m:Module  {code: $code})
    MERGE (mn)-[:MINOR_MANDATORY {group_index: $group_index}]->(m)
    """
    elective_query  = """
    MATCH (mn:Minor {id: $minor_id})
    MATCH (m:Module {code: $code})
    MERGE (mn)-[:MINOR_ELECTIVE]->(m)
    """

    minor_count = 0
    mand_count  = 0
    elec_count  = 0

    existing_codes = {c.get("code") for c in courses if c.get("code")}

    for minor_id, minor in MINOR_PROGRAMMES.items():
        session.run(minor_query, {
            "id":              minor_id,
            "name":            minor["name"],
            "offered_by":      minor["offered_by"],
            "description":     minor["description"],
            "min_mandatory":   minor["min_mandatory"],
            "min_electives":   minor["min_electives"],
        })
        minor_count += 1

        for pillar in minor.get("open_to", []):
            session.run(pillar_query, {
                "pillar":   pillar,
                "minor_id": minor_id,
            })

        for i, group in enumerate(minor.get("mandatory", [])):
            for code in group:
                if code in existing_codes:
                    session.run(mandatory_query, {
                        "minor_id":    minor_id,
                        "code":        code,
                        "group_index": i,
                    })
                    mand_count += 1

        for code in minor.get("electives", []):
            if code in existing_codes:
                session.run(elective_query, {
                    "minor_id": minor_id,
                    "code":     code,
                })
                elec_count += 1

    print(f"  Created {minor_count} Minor nodes")
    print(f"  Created {mand_count} [:MINOR_MANDATORY] relationships")
    print(f"  Created {elec_count} [:MINOR_ELECTIVE] relationships")


# ─────────────────────────────────────────────
# Verification
# ─────────────────────────────────────────────

def verify_graph(session):
    """Run sanity checks and print graph summary."""
    print("\n📊 Graph Summary")
    print("─" * 50)

    # Node counts by label
    result = session.run("""
    MATCH (n)
    RETURN labels(n)[0] AS label, count(n) AS count
    ORDER BY label
    """)
    total_nodes = 0
    for record in result:
        print(f"  {record['label']:15s}: {record['count']} nodes")
        total_nodes += record["count"]
    print(f"  {'TOTAL':15s}: {total_nodes} nodes")

    # Relationship counts by type
    result = session.run("""
    MATCH ()-[r]->()
    RETURN type(r) AS type, count(r) AS count
    ORDER BY type
    """)
    print()
    total_rels = 0
    for record in result:
        print(f"  [:{record['type']:20s}]: {record['count']}")
        total_rels += record["count"]
    print(f"  {'TOTAL':24s}: {total_rels} relationships")

    # Spot checks
    print("\n🔍 Spot Checks")
    print("─" * 50)

    # Check a known module
    r = session.run(
        "MATCH (m:Module {code: '50.021'}) RETURN m.name AS name"
    ).single()
    status = f"✅ 50.021 → '{r['name']}'" if r else "❌ 50.021 not found"
    print(f"  {status}")

    # Check a known skill path
    r = session.run("""
    MATCH (m:Module)-[:TEACHES]->(s:Skill)-[:REQUIRED_FOR]->(c:Career)
    WHERE c.name = 'Machine Learning Engineer'
    RETURN m.code AS code, s.name AS skill
    LIMIT 3
    """)
    print("  Module → Skill → Machine Learning Engineer:")
    for record in r:
        print(f"    {record['code']} → {record['skill']}")

    # Check prerequisite chain
    r = session.run("""
    MATCH (a:Module)-[:REQUIRES]->(b:Module)
    RETURN a.code AS course, b.code AS requires
    LIMIT 3
    """)
    print("  Sample [:REQUIRES] chains:")
    for record in r:
        print(f"    {record['course']} requires {record['requires']}")

    # Check pillar targets
    r = session.run("""
    MATCH (p:Pillar)-[:TARGETS]->(c:Career)
    WHERE p.code = 'ISTD'
    RETURN c.name AS career
    """)
    print("  ISTD targets:")
    for record in r:
        print(f"    → {record['career']}")


# ─────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────

def run_loader():
    print("=" * 60)
    print("SUTD Knowledge Graph Loader")
    print("=" * 60)

    print("\nLoading source data...")
    courses, code_to_skills, career_data = load_data()

    driver = GraphDatabase.driver(URI, auth=(USERNAME, PASSWORD))
    driver.verify_connectivity()
    print("Connected to Neo4j ✓")

    with driver.session() as session:
        print("\nStep 1: Clearing graph")
        clear_graph(session)

        print("\nStep 2: Creating constraints")
        create_constraints(session)

        print("\nStep 3: Loading Pillar nodes")
        load_pillar_nodes(session)

        print("\nStep 4: Loading Module nodes")
        load_module_nodes(session, courses, code_to_skills)

        print("\nStep 5: Loading [:REQUIRES] relationships")
        load_requires_relationships(session, courses)

        print("\nStep 6: Loading Skill nodes and [:TEACHES] relationships")
        load_skill_nodes_and_teaches(session, code_to_skills)

        print("\nStep 7: Loading Career and Industry nodes")
        load_career_nodes(session, career_data)

        print("\nStep 8: Loading Track nodes")
        load_tracks(session, courses)

        print("\nStep 9: Loading Minor nodes")
        load_minors(session, courses)

        print("\nStep 10: Verifying graph")
        verify_graph(session)

    driver.close()
    print("\n✅ Graph loading complete")


if __name__ == "__main__":
    run_loader()