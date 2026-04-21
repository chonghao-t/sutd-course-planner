"""
tracks_and_minors.py
Single source of truth for all SUTD specialisation tracks and minor programmes.

Tracks:  Not declared. Automatically awarded at graduation if requirements met.
         The planner shows completion progress and boosts relevant courses.

Minors:  Declared at Term 3/4 boundary. The planner treats required minor
         courses as elevated priority in the schedule.
"""

# ─────────────────────────────────────────────────────────────────────────────
# SPECIALISATION TRACKS
# ─────────────────────────────────────────────────────────────────────────────
# Structure per track:
#   name:        display name
#   pillar:      which pillar offers this track
#   description: brief description
#   cores:       list of core course code groups — student must complete
#                min_cores out of all groups. Each group is a list because
#                some positions allow a choice (e.g. "50.007 OR 40.319")
#   min_cores:   how many core groups must be satisfied (usually 2 out of 3)
#   electives:   approved elective course codes for this track
#   min_electives: how many electives must be completed (usually 4)

SPECIALISATION_TRACKS = {

    # ── ISTD Tracks ──────────────────────────────────────────────────────────

    "ISTD_AI": {
        "name":        "Artificial Intelligence",
        "pillar":      "ISTD",
        "description": "Focus on building intelligent systems that learn, reason, and act autonomously.",
        "cores": [
            ["50.007", "40.319"],   # Machine Learning (choose one)
            ["50.039"],              # Theory and Practice of Deep Learning
            ["50.021"],              # Artificial Intelligence
        ],
        "min_cores": 2,
        "electives": [
            "50.038", "50.035", "50.006", "50.040",
            "01.116", "01.117", "30.119", "40.316", "60.004",
        ],
        "min_electives": 4,
    },

    "ISTD_DA": {
        "name":        "Data Analytics",
        "pillar":      "ISTD",
        "description": "Focus on data capture, analysis, and exploitation for data-driven industries.",
        "cores": [
            ["50.007", "40.319"],   # Machine Learning (choose one)
            ["50.038"],              # Computational Data Science
            ["50.043"],              # Database Systems
        ],
        "min_cores": 2,
        "electives": [
            "50.035", "50.039", "50.040",
            "01.116", "01.117", "40.016", "60.004",
        ],
        "min_electives": 4,
    },

    "ISTD_FT": {
        "name":        "Financial Technology",
        "pillar":      "ISTD",
        "description": "Combines big data, mobile computing, and financial services for fintech careers.",
        "cores": [
            ["50.007", "40.319"],   # Machine Learning (choose one)
            ["50.043"],              # Database Systems
            ["40.324"],              # Fundamentals of Investing
        ],
        "min_cores": 2,
        "electives": [
            "50.038", "50.006", "50.037", "50.040",
            "01.116", "01.117", "40.242", "40.316", "60.004",
        ],
        "min_electives": 4,
    },

    "ISTD_IOT": {
        "name":        "IoT and Intelligent Systems",
        "pillar":      "ISTD",
        "description": "Focus on large-scale networked and distributed intelligent systems.",
        "cores": [
            ["50.046", "50.012"],   # Cloud Computing/IoT OR Networks (choose one)
            ["50.041"],              # Distributed Systems and Computing
            ["50.021"],              # Artificial Intelligence
        ],
        "min_cores": 2,
        "electives": [
            "50.038", "50.044",
            "01.116", "01.117", "30.002", "30.115", "30.202", "60.004",
        ],
        "min_electives": 4,
    },

    "ISTD_SEC": {
        "name":        "Security",
        "pillar":      "ISTD",
        "description": "State-of-the-art knowledge of computer, network, and cybersecurity.",
        "cores": [
            ["50.042"],  # Foundations of Cybersecurity
            ["50.020"],  # Network Security
            ["50.044"],  # System Security
        ],
        "min_cores": 2,
        "electives": [
            "50.041", "50.037",
            "01.116", "01.117", "60.004",
        ],
        "min_electives": 4,
    },

    "ISTD_SE": {
        "name":        "Software Engineering",
        "pillar":      "ISTD",
        "description": "Skills in designing, developing, testing, and maintaining software systems.",
        "cores": [
            ["50.043"],  # Database Systems
            ["50.051"],  # Programming Language Concepts
            ["50.053"],  # Software Testing and Verification
        ],
        "min_cores": 2,
        "electives": [
            "50.041", "50.050", "50.054", "50.056", "60.004",
            "01.116", "01.117",
        ],
        "min_electives": 4,
    },

    "ISTD_VAC": {
        "name":        "Visual Analytics and Computing",
        "pillar":      "ISTD",
        "description": "Skills in visual data systems: images, videos, and shapes.",
        "cores": [
            ["50.006"],              # User Interface Design & Implementation
            ["50.035", "50.039"],   # Computer Vision OR Deep Learning (choose one)
            ["50.017"],              # Graphics and Visualization
        ],
        "min_cores": 2,
        "electives": [
            "01.116", "01.117", "60.004",
        ],
        "min_electives": 4,
    },

    # ── ESD Tracks ────────────────────────────────────────────────────────────
    # ESD tracks require 3 electives from the track list (Terms 6-8)

    "ESD_AVN": {
        "name":        "Aviation Systems",
        "pillar":      "ESD",
        "description": "Airport systems design, operation, and integration with land transport.",
        "cores": [],
        "min_cores": 0,
        "electives": ["40.320", "40.321"],
        "min_electives": 3,
    },

    "ESD_BAOR": {
        "name":        "Business Analytics and Operations Research",
        "pillar":      "ESD",
        "description": "Data-driven decision making using optimisation and reinforcement learning.",
        "cores": [],
        "min_cores": 0,
        "electives": ["40.302", "40.305", "40.316", "40.319"],
        "min_electives": 3,
    },

    "ESD_FS": {
        "name":        "Financial Services",
        "pillar":      "ESD",
        "description": "Portfolio theory, derivatives valuation, and financial risk analysis.",
        "cores": [],
        "min_cores": 0,
        "electives": ["40.242", "40.323", "40.324"],
        "min_electives": 3,
    },

    "ESD_SCL": {
        "name":        "Supply Chain and Logistics",
        "pillar":      "ESD",
        "description": "Quantitative methods for supply chain coordination and logistics.",
        "cores": [],
        "min_cores": 0,
        "electives": ["40.260", "40.318"],
        "min_electives": 3,
    },

    # ── EPD Tracks (advising tracks — soft, no hard requirements) ─────────────

    "EPD_CE": {
        "name":        "Computer Engineering",
        "pillar":      "EPD",
        "description": "Computer architecture, electronic engineering, networks, and software.",
        "cores": [],
        "min_cores": 0,
        "electives": ["30.100", "30.002", "30.202", "30.115"],
        "min_electives": 3,
    },

    "EPD_EE": {
        "name":        "Electrical Engineering",
        "pillar":      "EPD",
        "description": "Circuits, electronics, signals, and embedded systems.",
        "cores": [],
        "min_cores": 0,
        "electives": ["30.002", "30.106", "30.115", "30.114"],
        "min_electives": 3,
    },

    "EPD_HED": {
        "name":        "Healthcare Engineering Design",
        "pillar":      "EPD",
        "description": "Engineering solutions for healthcare products and systems.",
        "cores": [],
        "min_cores": 0,
        "electives": ["30.123", "30.203", "01.116", "01.101"],
        "min_electives": 3,
    },

    "EPD_ME": {
        "name":        "Mechanical Engineering",
        "pillar":      "EPD",
        "description": "Structures, materials, fluid mechanics, and mechanical systems.",
        "cores": [],
        "min_cores": 0,
        "electives": ["30.001", "30.103", "30.102", "30.104"],
        "min_electives": 3,
    },

    "EPD_ROB": {
        "name":        "Robotics",
        "pillar":      "EPD",
        "description": "Intelligent robotics, control systems, and automation.",
        "cores": [],
        "min_cores": 0,
        "electives": ["30.119", "30.101", "30.100", "50.047"],
        "min_electives": 3,
    },

    # ── DAI Tracks (discontinued from AY2026 — shown as legacy) ──────────────

    "DAI_HD": {
        "name":        "Healthcare Design (Legacy — AY2025 and earlier)",
        "pillar":      "DAI",
        "description": "Design healthcare products and services with AI. No longer offered from AY2026.",
        "cores": [],
        "min_cores": 0,
        "electives": ["01.116", "01.101", "01.117", "30.123", "30.203"],
        "min_electives": 2,
    },

    "DAI_ED": {
        "name":        "Enterprise Design (Legacy — AY2025 and earlier)",
        "pillar":      "DAI",
        "description": "Design, manufacturing, and business for enterprise transformation.",
        "cores": [],
        "min_cores": 0,
        "electives": ["40.316", "40.324"],
        "min_electives": 2,
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# MINOR PROGRAMMES
# ─────────────────────────────────────────────────────────────────────────────
# Structure per minor:
#   name:           display name
#   offered_by:     which pillar administers this minor
#   open_to:        which pillars can take this minor (None = all)
#   description:    brief description
#   mandatory:      list of course code groups — all must be completed.
#                   Each group is a list because some positions allow choice.
#   min_mandatory:  how many mandatory groups must be satisfied
#   electives:      approved elective pool course codes
#   min_elective_credits: minimum credits from elective pool required

MINOR_PROGRAMMES = {

    "MINOR_AI": {
        "name":        "Minor in Artificial Intelligence",
        "offered_by":  "ISTD",
        "open_to":     ["ESD", "EPD", "DAI"],
        "description": "Foundation, theory, and applications of AI technology.",
        "mandatory": [
            ["50.003", "50.004"],   # Elements of Software Construction OR Algorithms
            ["50.007", "40.319"],   # Machine Learning (choose one)
        ],
        "min_mandatory": 2,  # both groups required
        "electives": [
            "50.021", "50.035", "50.038", "50.039", "50.040",
            "50.045", "50.047", "50.050", "50.055",
            "01.116", "01.117", "30.100", "30.119", "30.202",
            "40.002", "40.016",
        ],
        "min_electives": 3,
    },

    "MINOR_CS": {
        "name":        "Minor in Computer Science",
        "offered_by":  "ISTD",
        "open_to":     ["ESD", "EPD", "DAI"],
        "description": "Technical depth in computing, mathematical grounding, and algorithmic thinking.",
        "mandatory": [],
        "min_mandatory": 0,
        "electives": [
            "50.001", "50.002", "50.003", "50.004", "50.005",
            "50.007", "50.012", "50.020", "50.021", "50.034",
            "50.035", "50.037", "50.038", "50.039", "50.040",
            "50.041", "50.042", "50.043", "50.044", "50.045",
            "50.046", "50.047", "50.050", "50.051", "50.053",
        ],
        "min_electives": 5,
    },

    "MINOR_DAI": {
        "name":        "Minor in Design and Artificial Intelligence",
        "offered_by":  "ISTD",
        "open_to":     ["ESD", "EPD", "ISTD"],
        "description": "Combines AI applications with design thinking and studio practice.",
        "mandatory": [
            ["50.007", "40.319", "50.021", "50.038", "50.039",
             "50.035", "50.040", "40.302", "40.305"],  # 1 AI application course
        ],
        "min_mandatory": 1,
        "electives": [
            "60.003", "60.004", "60.006", "60.008",
            "02.005",
        ],
        "min_electives": 1,
    },

    "MINOR_ANALYTICS_AI": {
        "name":        "Minor in Analytics and AI",
        "offered_by":  "ESD",
        "open_to":     ["ISTD", "EPD", "DAI"],
        "description": "AI analytics in engineering systems for data-driven decision making.",
        "mandatory": [
            ["40.002"],  # Optimisation — mandatory
            ["40.016"],  # The Analytics Edge — mandatory
        ],
        "min_mandatory": 2,
        "electives": [
            "30.100", "30.114", "30.115", "40.316",
            "40.319", "50.007", "50.021", "50.035",
            "50.038", "50.039", "50.040", "50.043",
            "50.045", "50.050", "50.055", "60.001", "60.002",
        ],
        "min_electives": 2,   # 24 credits = ~2 full modules
    },

    "MINOR_HEALTHCARE": {
        "name":        "Minor in Healthcare Informatics",
        "offered_by":  "EPD",
        "open_to":     ["ISTD", "ESD", "DAI"],
        "description": "Health informatics for MedTech, healthcare systems, and data science.",
        "mandatory": [
            ["01.101", "01.114"],  # Technologies for Global Health OR Serious Games
            ["50.007"],             # Machine Learning
        ],
        "min_mandatory": 2,
        "electives": [
            "30.123", "30.203", "01.116", "40.319", "50.038",
        ],
        "min_electives": 2,
    },

    "MINOR_DTS": {
        "name":        "Minor in Design, Technology and Society",
        "offered_by":  "HASS",
        "open_to":     ["ISTD", "ESD", "EPD", "DAI"],
        "description": "Interdisciplinary design and ethics for human-technology interaction.",
        "mandatory": [],
        "min_mandatory": 0,
        "electives": [
            "02.005", "02.003", "02.001",
        ],
        "min_electives": 4,
    },

    "MINOR_DH": {
        "name":        "Minor in Digital Humanities",
        "offered_by":  "HASS",
        "open_to":     ["ISTD", "ESD", "EPD", "DAI"],
        "description": "Digital skills and theory for arts, humanities, and critical thinking.",
        "mandatory": [],
        "min_mandatory": 0,
        "electives": [
            "02.137DH",
        ],
        "min_electives": 4,
    },
}


# ─────────────────────────────────────────────────────────────────────────────
# Pillar → available tracks and minors
# ─────────────────────────────────────────────────────────────────────────────

PILLAR_TRACKS = {
    "ISTD": ["ISTD_AI", "ISTD_DA", "ISTD_FT", "ISTD_IOT", "ISTD_SEC", "ISTD_SE", "ISTD_VAC"],
    "ESD":  ["ESD_AVN", "ESD_BAOR", "ESD_FS", "ESD_SCL"],
    "EPD":  ["EPD_CE", "EPD_EE", "EPD_HED", "EPD_ME", "EPD_ROB"],
    "DAI":  ["DAI_HD", "DAI_ED"],
}

PILLAR_MINORS = {
    "ISTD": ["MINOR_ANALYTICS_AI", "MINOR_HEALTHCARE", "MINOR_DTS", "MINOR_DH"],
    "ESD":  ["MINOR_AI", "MINOR_CS", "MINOR_DAI", "MINOR_HEALTHCARE", "MINOR_DTS", "MINOR_DH"],
    "EPD":  ["MINOR_AI", "MINOR_CS", "MINOR_ANALYTICS_AI", "MINOR_DTS", "MINOR_DH"],
    "DAI":  ["MINOR_AI", "MINOR_CS", "MINOR_ANALYTICS_AI", "MINOR_HEALTHCARE", "MINOR_DTS", "MINOR_DH"],
}


# ─────────────────────────────────────────────────────────────────────────────
# Helper functions
# ─────────────────────────────────────────────────────────────────────────────

def get_tracks_for_pillar(pillar: str) -> list[dict]:
    """Return list of track dicts available for a pillar."""
    track_ids = PILLAR_TRACKS.get(pillar, [])
    return [
        {"id": tid, **SPECIALISATION_TRACKS[tid]}
        for tid in track_ids
        if tid in SPECIALISATION_TRACKS
    ]


def get_minors_for_pillar(pillar: str) -> list[dict]:
    """Return list of minor dicts available for a pillar."""
    minor_ids = PILLAR_MINORS.get(pillar, [])
    return [
        {"id": mid, **MINOR_PROGRAMMES[mid]}
        for mid in minor_ids
        if mid in MINOR_PROGRAMMES
    ]


def get_all_track_codes(track_id: str) -> list[str]:
    """Return all course codes associated with a track (cores + electives)."""
    track = SPECIALISATION_TRACKS.get(track_id, {})
    codes = []
    for group in track.get("cores", []):
        codes.extend(group)
    codes.extend(track.get("electives", []))
    return list(set(codes))


def get_all_minor_codes(minor_id: str) -> list[str]:
    """Return all course codes associated with a minor (mandatory + electives)."""
    minor = MINOR_PROGRAMMES.get(minor_id, {})
    codes = []
    for group in minor.get("mandatory", []):
        codes.extend(group)
    codes.extend(minor.get("electives", []))
    return list(set(codes))


def get_minor_mandatory_codes(minor_id: str) -> list[list[str]]:
    """Return mandatory course groups for a minor."""
    return MINOR_PROGRAMMES.get(minor_id, {}).get("mandatory", [])


def get_track_progress(
    track_id: str,
    completed_codes: list[str],
) -> dict:
    """
    Compute how far a student is toward completing a track.
    Returns:
      cores_done:       number of core groups satisfied
      cores_required:   min_cores needed
      electives_done:   number of approved electives completed
      electives_required: min_electives needed
      is_complete:      True if track requirements are fully met
      missing_cores:    core groups not yet satisfied
      missing_electives: how many more electives needed
    """
    track = SPECIALISATION_TRACKS.get(track_id, {})
    completed = set(completed_codes)

    # Check core groups
    cores_done = 0
    missing_cores = []
    for group in track.get("cores", []):
        if any(code in completed for code in group):
            cores_done += 1
        else:
            missing_cores.append(group)

    # Check electives
    approved_electives = set(track.get("electives", []))
    electives_done = len(completed & approved_electives)
    electives_required = track.get("min_electives", 0)

    is_complete = (
        cores_done >= track.get("min_cores", 0)
        and electives_done >= electives_required
    )

    return {
        "track_id":            track_id,
        "track_name":          track.get("name", ""),
        "cores_done":          cores_done,
        "cores_required":      track.get("min_cores", 0),
        "electives_done":      electives_done,
        "electives_required":  electives_required,
        "is_complete":         is_complete,
        "missing_cores":       missing_cores,
        "missing_electives":   max(0, electives_required - electives_done),
    }


def get_minor_progress(
    minor_id: str,
    completed_codes: list[str],
) -> dict:
    """
    Compute how far a student is toward completing a minor.
    Returns mandatory and elective completion status.
    """
    minor = MINOR_PROGRAMMES.get(minor_id, {})
    completed = set(completed_codes)

    # Check mandatory groups
    mandatory_done = 0
    missing_mandatory = []
    for group in minor.get("mandatory", []):
        if any(code in completed for code in group):
            mandatory_done += 1
        else:
            missing_mandatory.append(group)

    # Check electives
    approved = set(minor.get("electives", []))
    electives_done = len(completed & approved)
    electives_required = minor.get("min_electives", 0)

    is_complete = (
        mandatory_done >= minor.get("min_mandatory", 0)
        and electives_done >= electives_required
    )

    return {
        "minor_id":           minor_id,
        "minor_name":         minor.get("name", ""),
        "mandatory_done":     mandatory_done,
        "mandatory_required": minor.get("min_mandatory", 0),
        "electives_done":     electives_done,
        "electives_required": electives_required,
        "is_complete":        is_complete,
        "missing_mandatory":  missing_mandatory,
        "missing_electives":  max(0, electives_required - electives_done),
    }


def score_track_for_career(
    track_id: str,
    career_essential_skills: set[str],
    career_optional_skills: set[str],
    course_to_skills: dict[str, list[str]],
) -> float:
    """
    Score a track by how well its courses cover the career's skill requirements.
    Used for track recommendation when student hasn't completed enough to show progress.
    """
    track_codes = get_all_track_codes(track_id)
    score = 0.0
    for code in track_codes:
        skills = set(course_to_skills.get(code, []))
        score += len(skills & career_essential_skills) * 3
        score += len(skills & career_optional_skills) * 1
    return score


def score_minor_for_career(
    minor_id: str,
    career_essential_skills: set[str],
    career_optional_skills: set[str],
    course_to_skills: dict[str, list[str]],
) -> float:
    """
    Score a minor by how well its required courses cover the career's skills.
    Used for minor recommendation when student is undecided.
    """
    minor_codes = get_all_minor_codes(minor_id)
    score = 0.0
    for code in minor_codes:
        skills = set(course_to_skills.get(code, []))
        score += len(skills & career_essential_skills) * 3
        score += len(skills & career_optional_skills) * 1
    return score