"""
curriculum.py
Defines the fixed SUTD curriculum for Terms 1-3 and mandatory
pillar cores from Term 4 onwards.

Note: Some Freshmore course codes are marked as placeholders (XXXX)
because they were not captured by the scraper. These courses still
appear in the UI for reference but won't affect graph matching.
"""

# ─────────────────────────────────────────────
# Terms 1 and 2 — fully fixed for all students
# ─────────────────────────────────────────────

FRESHMORE_FIXED = {
    1: [
        {"code": "03.007A", "name": "Innovating with Design and AI 1"},
        {"code": "FM1001",  "name": "Introduction to Programming"},         # not scraped
        {"code": "FM1002",  "name": "Calculus"},                            # not scraped
        {"code": "FM1003",  "name": "Sustainability: Science and System Thinking"},  # not scraped
        {"code": "FM1004",  "name": "Introduction to Social Sciences / Global Humanities"},  # not scraped
    ],
    2: [
        {"code": "03.007B", "name": "Innovating with Design and AI 2"},
        {"code": "FM2001",  "name": "Algorithmic Thinking & Object-Oriented Programming"},  # not scraped
        {"code": "FM2002",  "name": "Linear Algebra & Multivariable Calculus"},             # not scraped
        {"code": "FM2003",  "name": "Physics Principles and Applications 1"},               # not scraped
        {"code": "FM2004",  "name": "Introduction to Social Sciences / Global Humanities"}, # not scraped
    ],
}

FRESHMORE_CODES = [
    c["code"]
    for term_courses in FRESHMORE_FIXED.values()
    for c in term_courses
]

# ─────────────────────────────────────────────
# Term 3 — fixed cores for all students
# Students also choose 2 electives from TERM3_ELECTIVES
# ─────────────────────────────────────────────

TERM3_FIXED_CORES = [
    {"code": "FM3001", "name": "Innovating with Design and AI 3"},          # not scraped
    {"code": "FM3002", "name": "Introduction to Machine Learning"},         # not scraped
    {"code": "FM3003", "name": "Introduction to Probability and Statistics"}, # not scraped
]

TERM3_ELECTIVES = [
    {"code": "10.026", "name": "Design Computation"},
    {"code": "FM3004", "name": "Designing Sustainable Energy Solutions"},   # not scraped
    {"code": "FM3005", "name": "Freshmore Design Studio"},                  # not scraped
    {"code": "FM3006", "name": "Introduction to Discrete Mathematics"},     # not scraped
    {"code": "10.019", "name": "Science and Technology for Healthcare"},
    {"code": "02.005", "name": "Introduction to Human-Centred Design"},
    {"code": "FM3007", "name": "Physics Principles and Applications 2"},    # not scraped
    {"code": "FM3008", "name": "Qualitative & Quantitative Research Methods"}, # not scraped
]

TERM3_FIXED_CODES = [c["code"] for c in TERM3_FIXED_CORES]

# ─────────────────────────────────────────────
# Mandatory pillar cores (Term 4 onwards)
# ─────────────────────────────────────────────

# DAI studio options — student picks ONE per term for Terms 4 and 5
DAI_STUDIO_OPTIONS = [
    {"code": "60.003", "name": "Product Design Studio"},
    {"code": "60.004", "name": "Service Design Studio"},
    {"code": "60.006", "name": "Spatial Design Studio"},
    {"code": "60.008", "name": "Systems Design Studio"},
]

PILLAR_MANDATORY = {

    "ISTD": {
        4: [
            {"code": "50.001", "name": "Information Systems & Programming"},
            {"code": "50.002", "name": "Computation Structures"},
            {"code": "50.004", "name": "Algorithms"},
        ],
        5: [
            {"code": "50.003", "name": "Elements of Software Construction"},
            {"code": "50.005", "name": "Computer System Engineering"},
        ],
    },

    "ESD": {
        4: [
            {"code": "40.002", "name": "Optimisation"},
            {"code": "40.011", "name": "Data and Business Analytics"},
            {"code": "40.017", "name": "Probability and Statistics"},
        ],
        5: [
            {"code": "40.012", "name": "Manufacturing and Service Operations"},
            {"code": "40.016", "name": "The Analytics Edge"},
            {"code": "40.018", "name": "Heuristics and Systems Theory"},
        ],
        6: [
            {"code": "40.015", "name": "Simulation Modelling and Analysis"},
        ],
    },

    "EPD": {
        4: [
            {"code": "30.100", "name": "Computational and Data-Driven Engineering"},
            {"code": "30.002", "name": "Circuits and Electronics"},
            {"code": "30.001", "name": "Structures and Materials"},
        ],
        5: [
            {"code": "30.101", "name": "Systems and Control"},
            {"code": "30.007", "name": "Engineering Design Innovation"},
        ],
    },

    "DAI": {
        # Only truly mandatory DAI courses here
        # Studios are elective choices — handled separately via DAI_STUDIO_OPTIONS
        4: [
            {"code": "60.002", "name": "AI Applications in Design"},
        ],
        5: [
            {"code": "60.005", "name": "Human Computer Interaction (HCI) and AI"},
        ],
    }
}


# ─────────────────────────────────────────────
# Helper functions
# ─────────────────────────────────────────────

def get_mandatory_codes(pillar: str) -> list[str]:
    """All mandatory course codes for a pillar across all terms."""
    mandatory = PILLAR_MANDATORY.get(pillar, {})
    return [
        c["code"]
        for term_courses in mandatory.values()
        for c in term_courses
    ]


def get_auto_completed_codes(pillar: str, current_term: int) -> list[str]:
    """
    Return codes automatically marked as completed based on current term.
    - current_term >= 2: Term 1 fixed courses done
    - current_term >= 3: Terms 1-2 fixed courses done
    - current_term >= 4: Terms 1-3 fixed cores done
    - current_term > N: Mandatory pillar cores for term N done
    """
    completed = []

    if current_term >= 2:
        completed.extend(c["code"] for c in FRESHMORE_FIXED[1])

    if current_term >= 3:
        completed.extend(c["code"] for c in FRESHMORE_FIXED[2])

    if current_term >= 4:
        completed.extend(TERM3_FIXED_CODES)

    mandatory = PILLAR_MANDATORY.get(pillar, {})
    for term, courses in mandatory.items():
        if term < current_term:
            completed.extend(c["code"] for c in courses)

    return list(set(completed))


def get_mandatory_for_remaining_terms(
    pillar: str,
    current_term: int,
) -> dict[int, list[dict]]:
    """
    Return mandatory pillar cores for terms strictly after current_term.
    Displayed in the plan as locked modules.
    """
    mandatory = PILLAR_MANDATORY.get(pillar, {})
    return {
        term: courses
        for term, courses in mandatory.items()
        if term > current_term
    }