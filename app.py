"""
app.py
SUTD Course Planner — Streamlit Frontend

Run with:
    streamlit run app.py
"""

import streamlit as st
from recommender import recommend, get_all_courses, get_careers_by_pillar
from curriculum import (
    FRESHMORE_FIXED,
    FRESHMORE_CODES,
    PILLAR_MANDATORY,
    TERM3_FIXED_CORES,
    TERM3_FIXED_CODES,
    TERM3_ELECTIVES,
    get_mandatory_for_remaining_terms,
    DAI_STUDIO_OPTIONS
)
from tracks_and_minors import (
    get_tracks_for_pillar,
    get_minors_for_pillar,
    score_track_for_career,
    score_minor_for_career,
    get_track_progress,
    get_minor_progress,
)

# ─────────────────────────────────────────────
# Page config
# ─────────────────────────────────────────────

st.set_page_config(
    page_title="SUTD Course Planner",
    page_icon="🎓",
    layout="wide",
)

# ─────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────

PILLAR_NAMES = {
    "DAI":  "Design and Artificial Intelligence",
    "EPD":  "Engineering Product Development",
    "ESD":  "Engineering Systems and Design",
    "ISTD": "Information Systems Technology and Design",
}

COURSE_TYPE_LABELS = {
    "freshmore_core":     ("🔴", "Freshmore Core"),
    "freshmore_elective": ("🟠", "Freshmore Elective"),
    "core":               ("🔴", "Pillar Core"),
    "track_core":         ("🟠", "Track Core"),
    "core_elective":      ("🟡", "Core Elective"),
    "capstone":           ("🟣", "Capstone"),
    "elective":           ("🟢", "Elective"),
}


# ─────────────────────────────────────────────
# Cached data loaders
# ─────────────────────────────────────────────

@st.cache_data
def load_all_courses():
    """Load all courses once and cache for the session."""
    return get_all_courses()


def load_careers(pillar: str):
    """Load careers for a pillar."""
    return get_careers_by_pillar(pillar)


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def format_explanation(exp: dict) -> None:
    """Render one module explanation in the UI."""
    essential = [s for s in exp["skills"] if s["importance"] == "essential"]
    optional  = [s for s in exp["skills"] if s["importance"] == "optional"]

    st.markdown(f"### {exp['code']} — {exp['name']}")

    col1, col2 = st.columns(2)
    with col1:
        if essential:
            st.markdown("**🎯 Essential skills for your career goal:**")
            for s in essential:
                st.markdown(f"  - {s['skill']}")
        if optional:
            st.markdown("**✨ Optional skills:**")
            for s in optional:
                st.markdown(f"  - {s['skill']}")

    with col2:
        if exp["met_prereqs"]:
            st.markdown("**✅ Prerequisites completed:**")
            for p in exp["met_prereqs"]:
                st.markdown(f"  - {p}")
        if exp["unmet_prereqs"]:
            st.markdown("**⚠️ Prerequisites still needed:**")
            for p in exp["unmet_prereqs"]:
                st.markdown(f"  - {p}")
        if not exp["met_prereqs"] and not exp["unmet_prereqs"]:
            st.markdown("**✅ No prerequisites required**")

    type_icon, type_label = COURSE_TYPE_LABELS.get(
        exp.get("course_type", "elective"), ("⚪", "Elective")
    )
    terms_str = (
        f"Term {', '.join(map(str, exp['terms']))}"
        if exp.get("terms") else "Term TBC"
    )
    st.caption(
        f"{type_icon} {type_label} &nbsp;|&nbsp; "
        f"📅 {terms_str} &nbsp;|&nbsp; "
        f"📚 {exp.get('credits', 12)} credits"
    )
    if exp.get("description"):
        st.caption(exp["description"][:200] + "...")
    st.divider()

def get_excluded_codes(pillar: str, current_term: int) -> set[str]:
    """
    Codes that should not appear in the manual completed modules dropdown
    because they are either auto-completed or HASS modules.
    """
    excluded = set()

    # All freshmore fixed codes
    excluded.update(FRESHMORE_CODES)

    # Term 3 fixed cores
    excluded.update(TERM3_FIXED_CODES)

    # All mandatory pillar cores for this pillar (all terms)
    pillar_mandatory = PILLAR_MANDATORY.get(pillar, {})
    for term_courses in pillar_mandatory.values():
        for c in term_courses:
            excluded.add(c["code"])

    return excluded


# ─────────────────────────────────────────────
# Main app
# ─────────────────────────────────────────────

def main():

    # ── Header
    st.title("🎓 SUTD Course Planner")
    st.caption(
        "Knowledge graph-powered course recommendations "
        "based on your career goal and completed modules."
    )

    # ── Load course data
    all_courses = load_all_courses()

    # ─────────────────────────────────────────
    # Sidebar: student profile
    # ─────────────────────────────────────────

    with st.sidebar:
        st.header("👤 Your Profile")

        pillar = st.selectbox(
            "Your Pillar",
            options=list(PILLAR_NAMES.keys()),
            format_func=lambda x: f"{x} — {PILLAR_NAMES[x]}",
        )

        current_term = st.slider(
            "Current Term",
            min_value=3,
            max_value=7,
            value=3,
            help=(
                "Your term at the START of planning. "
                "Terms 1-2 are fixed for all students. "
                "Recommendations cover terms after this."
            )
        )

        # ── Build filtered course options based on pillar and term
        excluded_codes = get_excluded_codes(pillar, current_term)
        course_options = {
            f"{c['code']} — {c['name']}": c["code"]
            for c in all_courses
            if c.get("code") and c.get("name")
            and c["code"] not in excluded_codes
            and "HASS" not in c.get("pillars", [])
        }

        # ── Fixed curriculum info
        with st.expander("📌 Fixed Curriculum (Terms 1-3)"):
            st.caption(
                "These modules are automatically included as completed "
                "based on your current term."
            )

            # Add this inside the expander, after the Term 3 electives section
            if pillar == "DAI":
                from curriculum import DAI_STUDIO_OPTIONS
                st.markdown("**DAI Terms 4 & 5 — choose 1 Design Studio per term:**")
                for c in DAI_STUDIO_OPTIONS:
                    st.markdown(f"  - {c['name']}")

            for term_num, courses in FRESHMORE_FIXED.items():
                st.markdown(f"**Term {term_num} — fixed for all students:**")
                for c in courses:
                    st.markdown(f"  - {c['name']}")

            st.markdown("**Term 3 — fixed cores:**")
            for c in TERM3_FIXED_CORES:
                st.markdown(f"  - {c['name']}")

            st.markdown(
                "**Term 3 — choose 2 electives** "
                "(select the ones you took in Completed Modules below):"
            )
            for c in TERM3_ELECTIVES:
                st.markdown(f"  - {c['name']}")

        # ── Completed modules
        st.subheader("✅ Additional Completed Modules")
        st.caption(
            "Select modules completed beyond the fixed curriculum. "
            "This includes your Term 3 electives and any "
            "pillar modules already taken."
        )
        completed_display = st.multiselect(
            "Completed modules",
            options=list(course_options.keys()),
            placeholder="Type a course code or name to search...",
        )
        completed_codes = [course_options[d] for d in completed_display]

        # ── DAI studio selection
        if pillar == "DAI":
            from curriculum import DAI_STUDIO_OPTIONS
            st.subheader("🎨 Design Studio Selection")
            st.caption(
                "DAI students choose one Design Studio per term for Terms 4 and 5. "
                "Select the studios you have taken or plan to take."
            )
            studio_options = {
                c["name"]: c["code"] for c in DAI_STUDIO_OPTIONS
            }
            selected_studios = st.multiselect(
                "Your studio choices (select up to 2)",
                options=list(studio_options.keys()),
                max_selections=2,
            )
            # Add selected studios to completed codes
            for studio_name in selected_studios:
                studio_code = studio_options[studio_name]
                if studio_code not in completed_codes:
                    completed_codes.append(studio_code)

        # ── Career goal
        st.subheader("🎯 Career Goal")
        careers = load_careers(pillar)
        if not careers:
            st.warning(
                f"No careers configured for {pillar}. "
                "Check that graph_loader.py has been run."
            )
            career_goal = None
        else:
            career_goal = st.selectbox("I want to work as a...", careers)

        # ── Credit limit
        max_credits = st.slider(
            "Max credits per term",
            min_value=12,
            max_value=60,
            value=48,
            step=12,
            help="Typical SUTD load is 48 credits (4 modules × 12 credits each)"
        )

        # ── Specialisation Track section
        st.subheader("🎯 Specialisation Track")
        st.caption(
            "Tracks are awarded automatically at graduation if you complete "
            "the requirements. No declaration needed — the planner will "
            "show your progress and boost relevant modules."
        )
        available_tracks = get_tracks_for_pillar(pillar)
        if available_tracks:
            track_names = {t["name"]: t["id"] for t in available_tracks}
            with st.expander("View available tracks for your pillar"):
                for t in available_tracks:
                    st.markdown(f"**{t['name']}**")
                    st.caption(t.get("description", ""))

        # ── Minor section
        st.subheader("📚 Minor Programme")
        st.caption(
            "Minors are declared at the Term 3/4 boundary. "
            "Selecting a minor here will prioritise its required courses in your plan."
        )
        available_minors = get_minors_for_pillar(pillar)
        minor_options    = {"No minor": None}
        minor_options.update({m["name"]: m["id"] for m in available_minors})

        selected_minor_name = st.selectbox(
            "I am pursuing a minor in...",
            options=list(minor_options.keys()),
        )
        minor_id = minor_options[selected_minor_name]

        run = st.button(
            "🚀 Generate My Plan",
            use_container_width=True,
            type="primary",
            disabled=career_goal is None,
        )

    # ─────────────────────────────────────────
    # Landing state
    # ─────────────────────────────────────────

    if not run:
        st.info("👈 Fill in your profile in the sidebar and click **Generate My Plan**")

        st.markdown("### How it works")
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("**1. Gap Analysis**")
            st.markdown(
                "The knowledge graph traces your career goal → required skills "
                "→ skills you already have → what's missing."
            )
        with c2:
            st.markdown("**2. Module Scoring**")
            st.markdown(
                "Every available module is scored by how many gap skills it "
                "covers, weighted by importance (essential = 3×, optional = 1×)."
            )
        with c3:
            st.markdown("**3. Term Planning**")
            st.markdown(
                "Modules are scheduled across your remaining terms respecting "
                "prerequisites, credit limits, and term availability."
            )
        return

    # ─────────────────────────────────────────
    # Run recommendation
    # ─────────────────────────────────────────

    if not career_goal:
        st.error("Please select a career goal.")
        return

    with st.spinner("Analysing your profile and generating recommendations..."):
        result = recommend(
            completed_codes=completed_codes,
            current_term=current_term,
            career_goal=career_goal,
            pillar=pillar,
            minor_id=minor_id,
            max_credits_per_term=max_credits,
        )

    # ── Complete status
    if result["status"] == "complete":
        st.success(result["message"])
        st.balloons()
        return

    # ─────────────────────────────────────────
    # Skill gap summary
    # ─────────────────────────────────────────

    st.subheader("📊 Skill Gap Analysis")
    gap      = result["skill_gap"]
    acquired = result["acquired_skills"]

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("🎯 Essential Skills Missing", len(gap["essential"]))
    with col2:
        st.metric("✨ Optional Skills Missing", len(gap["optional"]))
    with col3:
        st.metric("✅ Skills Already Acquired", len(acquired))

    with st.expander("See full skill breakdown"):
        c1, c2 = st.columns(2)
        with c1:
            if gap["essential"]:
                st.markdown("**Missing essential skills:**")
                for s in gap["essential"]:
                    st.markdown(f"  - ❌ {s}")
            if gap["optional"]:
                st.markdown("**Missing optional skills:**")
                for s in gap["optional"]:
                    st.markdown(f"  - ⬜ {s}")
        with c2:
            if acquired:
                st.markdown("**Skills you already have:**")
                for s in acquired[:20]:
                    st.markdown(f"  - ✅ {s}")
                if len(acquired) > 20:
                    st.caption(f"...and {len(acquired) - 20} more")

    # Show auto-completed codes for transparency
    auto_completed = result.get("auto_completed", [])
    if auto_completed:
        with st.expander("🔍 Auto-included completed modules"):
            st.caption(
                "These modules were automatically marked as completed "
                "based on your current term and pillar."
            )
            for code in sorted(auto_completed):
                st.markdown(f"  - {code}")

    st.divider()

    # ─────────────────────────────────────────
    # Term plan
    # ─────────────────────────────────────────

    st.subheader("📅 Your Recommended Term Plan")

    term_plan       = result["term_plan"]
    mandatory_ahead = result.get("mandatory_ahead", {})
    explanations    = result["explanations"]

    # Merge recommended terms and mandatory-only terms
    scheduled_terms = sorted(t for t in term_plan.keys() if isinstance(t, int))
    all_terms       = sorted(set(scheduled_terms) | set(mandatory_ahead.keys()))

    if not all_terms:
        st.warning(
            "No terms to display. This may be because:\n"
            "- All relevant modules have already been completed\n"
            "- Prerequisites cannot be satisfied within remaining terms\n\n"
            "Try reducing your current term or removing some completed modules."
        )
    else:
        for term in all_terms:
            recommended = term_plan.get(term, [])
            mandatory   = mandatory_ahead.get(term, [])
            total_credits = (
                sum(m.get("credits", 12) for m in recommended)
                + sum(12 for _ in mandatory)
            )
            module_count = len(recommended) + len(mandatory)
            is_first     = (term == all_terms[0])

            with st.expander(
                f"**Term {term}** — {module_count} module(s) · {total_credits} credits",
                expanded=is_first,
            ):

                # ── Mandatory pillar cores
                if mandatory:
                    st.markdown("🔒 **Mandatory Pillar Cores**")
                    st.caption(
                        "Required for graduation regardless of career goal."
                    )
                    for mod in mandatory:
                        st.markdown(f"**{mod['code']} — {mod['name']}**")
                        st.caption("🔴 Pillar Core &nbsp;|&nbsp; 📚 12 credits")
                        st.markdown("---")

                # ── Recommended electives
                if recommended:
                    if mandatory:
                        st.markdown("💡 **Recommended Electives**")
                    for mod in recommended:
                        code       = mod["code"]
                        type_icon, type_label = COURSE_TYPE_LABELS.get(
                            mod.get("course_type", "elective"), ("⚪", "Elective")
                        )
                        terms_offered = mod.get("terms", [])
                        terms_str = (
                            f"Term {', '.join(map(str, terms_offered))}"
                            if terms_offered else "TBC"
                        )
                        essential = mod.get("essential_skills", [])
                        optional  = mod.get("optional_skills", [])

                        st.markdown(f"**{code} — {mod['name']}**")
                        st.caption(
                            f"{type_icon} {type_label} &nbsp;|&nbsp; "
                            f"📅 {terms_str} &nbsp;|&nbsp; "
                            f"📚 {mod.get('credits', 12)} credits &nbsp;|&nbsp; "
                            f"Score: {mod.get('score', 0)}"
                        )

                        if essential or optional:
                            c1, c2 = st.columns(2)
                            with c1:
                                if essential:
                                    st.markdown("🎯 **Essential skills covered:**")
                                    for s in essential[:5]:
                                        st.markdown(f"  - {s}")
                            with c2:
                                if optional:
                                    st.markdown("✨ **Optional skills covered:**")
                                    for s in optional[:5]:
                                        st.markdown(f"  - {s}")

                        if mod.get("description"):
                            st.caption(mod["description"][:150] + "...")

                        st.markdown("---")

                elif not mandatory:
                    st.info("No modules scheduled for this term.")

                # ── HASS reminder every term
                st.info(
                    "📌 **HASS reminder:** One module per term should be "
                    "a HASS elective — choose from the HASS catalog separately."
                )

    st.divider()

    # ── Track Progress
    st.subheader("🏅 Specialisation Track Progress")
    st.caption("Based on your completed and planned modules.")

    track_progress = result.get("track_progress", [])
    if track_progress:
        for tp in track_progress:
            total_done = tp["cores_done"] + tp["electives_done"]
            total_req  = tp["cores_required"] + tp["electives_required"]
            pct        = int(total_done / total_req * 100) if total_req else 0
            status     = "✅ Complete!" if tp["is_complete"] else f"{pct}% complete"

            with st.expander(
                f"{'✅' if tp['is_complete'] else '⬜'} {tp['track_name']} — {status}"
            ):
                col1, col2 = st.columns(2)
                with col1:
                    st.metric(
                        "Core groups completed",
                        f"{tp['cores_done']}/{tp['cores_required']}"
                    )
                with col2:
                    st.metric(
                        "Electives completed",
                        f"{tp['electives_done']}/{tp['electives_required']}"
                    )

                if tp["missing_cores"]:
                    st.markdown("**Still need one of these core groups:**")
                    for group in tp["missing_cores"]:
                        st.markdown(f"  - {' or '.join(group)}")
                if tp["missing_electives"] > 0:
                    st.markdown(
                        f"**Need {tp['missing_electives']} more approved elective(s)**"
                    )

    # ── Minor Progress
    minor_progress = result.get("minor_progress")
    if minor_progress:
        st.divider()
        st.subheader(f"📚 Minor Progress — {minor_progress['minor_name']}")

        col1, col2 = st.columns(2)
        with col1:
            st.metric(
                "Mandatory requirements",
                f"{minor_progress['mandatory_done']}/{minor_progress['mandatory_required']}"
            )
        with col2:
            st.metric(
                "Electives completed",
                f"{minor_progress['electives_done']}/{minor_progress['electives_required']}"
            )

        if minor_progress["is_complete"]:
            st.success("✅ Minor requirements complete!")
        else:
            if minor_progress["missing_mandatory"]:
                st.markdown("**Still need one of these mandatory courses:**")
                for group in minor_progress["missing_mandatory"]:
                    st.markdown(f"  - {' or '.join(group)}")
            if minor_progress["missing_electives"] > 0:
                st.markdown(
                    f"**Need {minor_progress['missing_electives']} more minor elective(s)**"
                )

    # ── Unschedulable modules
    unschedulable = term_plan.get("unschedulable", [])
    if unschedulable:
        with st.expander(
            f"⚠️ {len(unschedulable)} module(s) could not be scheduled"
        ):
            st.caption(
                "These modules cover your gap skills but could not be "
                "scheduled due to unsatisfied prerequisite chains "
                "or unavailability in remaining terms."
            )
            for mod in unschedulable:
                st.markdown(
                    f"- **{mod['code']} {mod['name']}** "
                    f"(score={mod.get('score', 0)})"
                )

    st.divider()

    # ─────────────────────────────────────────
    # Explanation panel
    # ─────────────────────────────────────────

    st.subheader("💡 Why These Recommendations?")
    st.caption(
        "Each recommendation traces a path through the knowledge graph: "
        "Module → Skills → Career Goal."
    )

    all_scheduled = [
        m
        for t in scheduled_terms
        for m in term_plan.get(t, [])
    ]

    if all_scheduled:
        mod_options = {
            f"Term {t} — {m['code']} {m['name']}": m["code"]
            for t in scheduled_terms
            for m in term_plan.get(t, [])
        }
        selected_label = st.selectbox(
            "Select a module to see its explanation:",
            options=list(mod_options.keys()),
        )
        selected_code = mod_options[selected_label]

        if selected_code in explanations:
            format_explanation(explanations[selected_code])
        else:
            st.info("No explanation available for this module.")
    else:
        st.info("Generate a plan first to see explanations.")

    # ─────────────────────────────────────────
    # Raw data
    # ─────────────────────────────────────────

    with st.expander("🔍 Raw recommendation data"):
        display = {
            k: v for k, v in result.items()
            if k not in {"explanations", "top_candidates"}
        }
        st.json(display)


if __name__ == "__main__":
    main()