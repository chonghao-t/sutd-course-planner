"""
scraper.py
Scrapes the SUTD undergraduate course catalog.
Run once per term to refresh course data.

Usage:
    python scraper.py
Output:
    data/sutd_courses.json
"""

import requests
from bs4 import BeautifulSoup
import json
import time
import re
from pathlib import Path

# ─────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────

BASE_URL    = "https://www.sutd.edu.sg"
LISTING_URL = BASE_URL + "/education/undergraduate/courses/"
DATA_DIR    = Path(__file__).parent / "data"
OUTPUT_FILE = DATA_DIR / "sutd_courses.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 Chrome/120 Safari/537.36"
    )
}

CRAWL_DELAY = 1.0

# CSS class → pillar code
PILLAR_CLASS_MAP = {
    "category-courses-asd":  "ASD",
    "category-courses-dai":  "DAI",
    "category-courses-epd":  "EPD",
    "category-courses-esd":  "ESD",
    "category-courses-hass": "HASS",
    "category-courses-istd": "ISTD",
    "category-courses-smt":  "SMT",
}

# CSS class → course type
COURSE_TYPE_CLASS_MAP = {
    "category-freshmore-core-courses":      "freshmore_core",
    "category-freshmore-elective-courses":  "freshmore_elective",
    "category-core-courses":                "core",
    "category-core-elective-courses":       "core_elective",
    "category-elective-courses":            "elective",
    "category-capstone-courses":            "capstone",
    "category-track-core-courses":          "track_core",
}


# ─────────────────────────────────────────────
# Step 1: Collect all course URLs
# ─────────────────────────────────────────────

def get_soup(url: str) -> BeautifulSoup:
    """Fetch a URL and return parsed BeautifulSoup."""
    response = requests.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()
    return BeautifulSoup(response.text, "html.parser")


def collect_course_urls() -> list[str]:
    """
    Scrape listing pages 1-21 (22-23 are empty server-side).
    Return a deduplicated sorted list of course detail page URLs.
    """
    course_urls = set()

    for page_num in range(1, 22):
        print(f"  Listing page {page_num}/21 ...", end=" ", flush=True)
        try:
            url = f"{LISTING_URL}?paged={page_num}#general-listing"
            soup = get_soup(url)

            links = soup.find_all("a", href=re.compile(r"/course/"))
            found = 0
            for link in links:
                href = link.get("href", "").split("?")[0].split("#")[0]
                if href.startswith("/"):
                    href = BASE_URL + href
                if not href.endswith("/"):
                    href += "/"

                # Exclude known non-course pages
                excluded = [
                    "short-course", "sctp", "computer-networks",
                    "digital-transform", "programme-outline",
                    "course-fees", "instructor"
                ]
                if any(ex in href for ex in excluded):
                    continue

                if href not in course_urls:
                    course_urls.add(href)
                    found += 1

            print(f"{found} URLs found")

        except Exception as e:
            print(f"ERROR — {e}")

        time.sleep(CRAWL_DELAY)

    return sorted(course_urls)


# ─────────────────────────────────────────────
# Step 2: Section extraction helpers
# ─────────────────────────────────────────────

def get_section_content(content, heading_text: str) -> list[str]:
    """
    Find an <h5><strong> heading whose text matches heading_text,
    then collect all <li> items from the list that follows it.
    Also handles cases where prerequisites appear in <p><strong> format.
    """
    items = []

    # Primary: look for <h5> with <strong> inside (SUTD's actual heading format)
    for h5 in content.find_all("h5"):
        strong = h5.find("strong")
        if strong and heading_text.lower() in strong.get_text(strip=True).lower():
            # Walk forward siblings until next heading
            for sibling in h5.find_next_siblings():
                if sibling.name == "h5":
                    break
                if sibling.name in ["ul", "ol"]:
                    for li in sibling.find_all("li"):
                        text = li.get_text(" ", strip=True)
                        if text:
                            items.append(text)
                elif sibling.name == "p":
                    text = sibling.get_text(" ", strip=True)
                    if text:
                        items.append(text)
            break

    # Fallback: look for <p><strong> format (used for exchange student prereqs)
    if not items:
        for p in content.find_all("p"):
            strong = p.find("strong")
            if strong and heading_text.lower() in strong.get_text(strip=True).lower():
                text = p.get_text(" ", strip=True)
                if text:
                    items.append(text)

    return items


def extract_prereq_codes(items: list[str]) -> list[str]:
    """
    Extract course codes in XX.XXX format from a list of text items.
    Matches codes like 40.017, 50.001, 10.022
    """
    codes = set()
    for item in items:
        found = re.findall(r"\b\d{2}\.\d{3}\w*\b", item)
        codes.update(found)
    return sorted(codes)


# ─────────────────────────────────────────────
# Step 3: Parse each course detail page
# ─────────────────────────────────────────────

def parse_course_page(url: str) -> dict | None:
    """
    Fetch one course detail page and extract all structured fields.
    Handles two SUTD page templates:
      - Old template: #content div, metadata in CSS classes on post div
      - New template: <main> tag, metadata in #page-info chip tags
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        if response.status_code != 200:
            return None

        soup = BeautifulSoup(response.text, "html.parser")
        course = {"url": url}

        # ── Code and name from <h1>
        h1 = soup.find("h1")
        raw_title = " ".join(h1.get_text().split()) if h1 else ""
        title_match = re.match(r"^(\d+\.\d+\w*)\s+(.+)$", raw_title)
        if not title_match:
            return None
        course["code"] = title_match.group(1).strip()
        course["name"] = title_match.group(2).strip()

        # ── Detect template
        is_old_template = soup.select_one("#content") is not None

        if is_old_template:
            return _parse_old_template(soup, course)
        else:
            return _parse_new_template(soup, course)

    except Exception as e:
        print(f"    Parse error: {e}")
        return None


def _parse_old_template(soup: BeautifulSoup, course: dict) -> dict | None:
    """Parse courses using the old #content + CSS class template."""
    content = soup.select_one("#content")
    if not content:
        return None

    post_div     = content.find("div", id=re.compile(r"^post-"))
    post_classes = post_div.get("class", []) if post_div else []

    # Pillar from CSS classes
    course["pillars"] = [
        PILLAR_CLASS_MAP[c] for c in post_classes if c in PILLAR_CLASS_MAP
    ]

    # Course type from CSS classes
    course["course_type"] = "elective"
    for css_class in post_classes:
        if css_class in COURSE_TYPE_CLASS_MAP:
            course["course_type"] = COURSE_TYPE_CLASS_MAP[css_class]
            break

    # Terms from CSS classes e.g. "category-jfma-2024-term-6"
    terms = set()
    for css_class in post_classes:
        m = re.search(r"category-jfma-\d{4}-term-(\d)", css_class)
        if m:
            terms.add(int(m.group(1)))
    course["terms"] = sorted(terms)

    # All remaining fields use shared extraction
    return _extract_shared_fields(content, course)


def _parse_new_template(soup: BeautifulSoup, course: dict) -> dict | None:
    """Parse courses using the new <main> + #page-info chip template."""
    content = soup.select_one("main")
    if not content:
        return None

    # ── Pillar, course type, terms all live as chip text in #page-info
    page_info = soup.select_one("#page-info")
    chip_texts = []
    if page_info:
        chips = page_info.find_all("div", class_=re.compile(r"text-body2"))
        chip_texts = [c.get_text(strip=True) for c in chips]

    # Pillar chips: match known pillar codes
    known_pillars = set(PILLAR_CLASS_MAP.values())
    course["pillars"] = [t for t in chip_texts if t in known_pillars]

    # Course type chips: match known type labels
    type_label_map = {
        "Freshmore Core":     "freshmore_core",
        "Freshmore Elective": "freshmore_elective",
        "Track Core":         "track_core",
        "Core Elective":      "core_elective",
        "Capstone":           "capstone",
        "Core":               "core",
        "Elective":           "elective",
    }
    course["course_type"] = "elective"
    for chip in chip_texts:
        if chip in type_label_map:
            course["course_type"] = type_label_map[chip]
            break

    # Term chips: match "Term N" pattern
    terms = set()
    for chip in chip_texts:
        m = re.match(r"Term\s+(\d)", chip)
        if m:
            terms.add(int(m.group(1)))
    course["terms"] = sorted(terms)

    # All remaining fields use shared extraction
    return _extract_shared_fields(content, course)


def _extract_shared_fields(content, course: dict) -> dict:
    """
    Extract fields that use identical logic across both templates:
    description, learning objectives, measurable outcomes,
    prerequisites, co-requisites, credits.
    """
    # Description: first paragraph longer than 80 chars
    paragraphs = [
        p.get_text(strip=True)
        for p in content.find_all("p")
        if len(p.get_text(strip=True)) > 80
    ]
    course["description"] = paragraphs[0] if paragraphs else ""

    # Learning objectives
    course["learning_objectives"] = get_section_content(
        content, "learning objective"
    )

    # Measurable outcomes
    course["measurable_outcomes"] = get_section_content(
        content, "measurable outcome"
    )

    # Prerequisites
    prereq_items = get_section_content(content, "prerequisite")
    course["prerequisites_raw"]  = " | ".join(prereq_items)
    course["prerequisite_codes"] = extract_prereq_codes(prereq_items)

    # Co-requisites
    coreq_items = get_section_content(content, "co-requisite")
    if not coreq_items:
        coreq_items = get_section_content(content, "corequisite")
    course["corequisites_raw"]  = " | ".join(coreq_items)
    course["corequisite_codes"] = extract_prereq_codes(coreq_items)

    # Merged requirement codes for the planner
    course["all_requirement_codes"] = sorted(
        set(course["prerequisite_codes"]) | set(course["corequisite_codes"])
    )

    # Credits
    credits_match = re.search(
        r"Number of credits[:\s]+(\d+)", content.get_text()
    )
    course["credits"] = int(credits_match.group(1)) if credits_match else 12

    return course

# ─────────────────────────────────────────────
# Step 4: Orchestrate and save
# ─────────────────────────────────────────────

def run_scraper():
    print("=" * 60)
    print("SUTD Course Catalog Scraper")
    print("=" * 60)

    print("\nStep 1: Collecting course URLs")
    print("-" * 60)
    urls = collect_course_urls()
    print(f"\nTotal unique course URLs found: {len(urls)}")

    print("\nStep 2: Scraping individual course pages")
    print("-" * 60)
    courses = []
    failed  = []

    for i, url in enumerate(urls):
        slug = url.rstrip("/").split("/")[-1]
        print(f"[{i+1:3}/{len(urls)}] {slug}", end=" ... ", flush=True)

        course = parse_course_page(url)

        if course:
            courses.append(course)
            print(f"✓  {course['code']} — {course['name'][:45]}")
        else:
            failed.append(url)
            print("skip")

        time.sleep(CRAWL_DELAY)

    # Save
    DATA_DIR.mkdir(exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(courses, f, indent=2, ensure_ascii=False)

    # Summary
    print("\n" + "=" * 60)
    print(f"✅ Saved {len(courses)} courses to {OUTPUT_FILE}")
    print(f"   With descriptions:        {sum(1 for c in courses if c['description'])}")
    print(f"   With learning objectives: {sum(1 for c in courses if c['learning_objectives'])}")
    print(f"   With measurable outcomes: {sum(1 for c in courses if c['measurable_outcomes'])}")
    print(f"   With prerequisites:       {sum(1 for c in courses if c['prerequisite_codes'])}")
    print(f"   With co-requisites:       {sum(1 for c in courses if c['corequisite_codes'])}")
    print(f"   Failed / skipped:         {len(failed)}")
    if failed:
        print("\nFailed URLs:")
        for u in failed:
            print(f"  {u}")


if __name__ == "__main__":
    run_scraper()