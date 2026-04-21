# SUTD Course Planner — GraphRAG with Neo4j

A learning project to understand how GraphRAG works in practice. Instead of retrieving text chunks by vector similarity, the retrieval follows typed relationships in a knowledge graph — which turns out to be a much more natural fit for questions like *"what should I take next given what I've done and where I want to go?"*

The planner takes a student's pillar, current term, completed modules, and career goal, then traverses a Neo4j knowledge graph to recommend the optimal remaining course path with full provenance.

---

## Why a graph?

The relationships here are inherently typed. Asking *"which modules teach skills required for this career that the student hasn't covered yet, and whose prerequisites are already met?"* is a natural graph traversal — not a similarity search. Every recommendation traces back through the graph: **Module → Skill → Career**.

---

## Architecture

```
scraper.py           → sutd_courses.json         (course catalog)
skill_extractor.py   → course_skills.json         (GPT-4o-mini extracts skills from course text)
career_mapper.py     → career_skills_map.json     (GPT-4o-mini generates career profiles;
                                                   SentenceTransformer does semantic bridging)
graph.py             → Neo4j                      (loads all three files into the graph)
queries.py           → Cypher queries             (gap analysis, candidates, prerequisites)
recommender.py       → full retrieval pipeline
app.py               → Streamlit frontend
```

**Why SentenceTransformer?** Course text says `scikit-learn`. Career postings say `machine learning`. The LLM is prompted to produce conceptual skill labels; cosine similarity handles the residual mismatch when cross-referencing the two.

---

## Graph Schema

**Nodes:** `Module`, `Skill`, `Career`, `Pillar`, `Track`, `Minor`, `Industry`

**Relationships:**

| Relationship | Meaning |
|---|---|
| `(Module)-[:TEACHES]→(Skill)` | module imparts a skill |
| `(Skill)-[:REQUIRED_FOR {importance}]→(Career)` | skill is essential/optional for a career |
| `(Module)-[:REQUIRES]→(Module)` | prerequisite chain |
| `(Module)-[:OFFERED_BY]→(Pillar)` | module belongs to a pillar |
| `(Track)-[:REQUIRES_CORE]→(Module)` | track core requirements |
| `(Minor)-[:MINOR_MANDATORY]→(Module)` | minor mandatory courses |

---

## Retrieval Logic

Gap analysis — find skills the student is missing:

```cypher
MATCH (s:Skill)-[r:REQUIRED_FOR]->(c:Career {name: $career})
OPTIONAL MATCH (m:Module)-[:TEACHES]->(s)
WHERE m.code IN $completed_codes
WITH s, r.importance, collect(m.code) AS covering_modules
WHERE size(covering_modules) = 0
RETURN s.name, r.importance
```

Then find modules that cover the gap, scored by:
- **+3** per essential career skill covered, **+1** per optional
- **+5/+2** for minor mandatory / elective courses
- **+2/+1** for track core / recommended elective courses

A greedy multi-pass scheduler then fills remaining terms, checking prerequisites are satisfied by earlier-scheduled modules and respecting credit limits.

---

## Tech Stack

| | |
|---|---|
| Graph database | Neo4j + Cypher (`neo4j` Python driver) |
| LLM | GPT-4o-mini (skill extraction + career profiling) |
| Semantic matching | SentenceTransformer `all-MiniLM-L6-v2` |
| Scraping | BeautifulSoup4 |
| Frontend | Streamlit |