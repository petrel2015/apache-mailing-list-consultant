"""Classify filtered conversation threads into four buckets.

The four buckets are generic for any Apache project:

    release   - official release announcements (subject contains "announce")
    proposal  - project improvement proposals; keyword comes from the project
                config (SPIP for Spark, KIP for Kafka, FLIP for Flink, ...)
    discuss   - questions, [DISCUSS], help requests
    others    - everything else (JIRA noise, build notifications, ...)

Priority order (first match wins): release > proposal > discuss > others.
"""

import json
import re
import sys
from pathlib import Path


def classify_threads(
    input_path: str,
    output_path: str,
    proposal_keywords: list[str] | None = None,
) -> dict[str, int]:
    """Classify threads and write the bucketed JSON.

    Args:
        input_path: Path to step2_threads_filtered.json.
        output_path: Where to write step3_threads_classified.json.
        proposal_keywords: List of keywords (any case) that mark a Proposal
            thread, e.g. ``["SPIP"]`` for Spark or ``["KIP"]`` for Kafka.
            Defaults to ``["SPIP"]`` for backward compatibility.

    Returns:
        A dict mapping bucket name -> count, e.g.
        ``{"release": 3, "proposal": 2, "discuss": 10, "others": 5}``.
    """
    if proposal_keywords is None:
        proposal_keywords = ["SPIP"]

    print(f"Reading input from: {input_path}")
    try:
        with open(input_path, "r", encoding="utf-8") as f:
            threads = json.load(f)
    except FileNotFoundError:
        print(f"Error: Input file not found at {input_path}")
        sys.exit(1)

    # Lowercase the proposal keywords once for case-insensitive matching.
    proposal_kw_lower = [k.lower() for k in proposal_keywords]

    classified: dict[str, list] = {
        "discuss": [],
        "release": [],
        "proposal": [],
        "others": [],
    }

    for thread in threads:
        subject = thread.get("subject", "").strip()
        # Safely get body.
        root = thread.get("root", {})
        body = root.get("body", "") if root else ""

        subject_lower = subject.lower()
        body_lower = body.lower()

        category = "others"

        # 1. Proposal Check - keyword comes from project config.
        is_proposal = any(kw in subject_lower for kw in proposal_kw_lower)

        # 2. Release Check (STRICT) - subject MUST contain "announce".
        is_release = "announce" in subject_lower

        # 3. Discuss Check - generic heuristics for any Apache list.
        is_discuss = False
        if "[discuss]" in subject_lower:
            is_discuss = True
        elif subject.endswith("?"):
            is_discuss = True
        elif any(x in subject_lower for x in ["question", "how to", "help"]):
            is_discuss = True
        # Body asks for feedback/questions, but suppress automated tags that
        # most Apache lists share.
        elif "?" in body_lower or "feedback" in body_lower or "question" in body_lower:
            if not any(
                tag in subject_lower
                for tag in ["[fyi]", "[jira]", "[post-commit]"]
            ):
                is_discuss = True

        # Extraction Logic: Find Google Doc links (design docs for proposals).
        doc_links = list(
            set(re.findall(r"https?://docs\.google\.com/document/d/[a-zA-Z0-9_-]+", body))
        )
        thread["doc_links"] = doc_links
        thread["doc_content"] = ""

        # Decision Logic (Priority: release > proposal > discuss > others).
        if is_release:
            category = "release"
        elif is_proposal:
            category = "proposal"
        elif is_discuss:
            category = "discuss"
        else:
            category = "others"

        classified[category].append(thread)

    # Save
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(classified, f, indent=2, ensure_ascii=False)

    counts = {cat: len(items) for cat, items in classified.items()}
    print("Classification complete.")
    print(f"Output saved to: {output_path}")
    print("Summary:")
    for cat, n in counts.items():
        print(f"  {cat}: {n}")
    return counts


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python src/classify_tool.py <input_json> <output_json> [proposal_kw,...]")
        print("  e.g. python src/classify_tool.py step2.json step3.json SPIP")
        print("       python src/classify_tool.py step2.json step3.json KIP")
        sys.exit(1)
    kws = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    classify_threads(sys.argv[1], sys.argv[2], kws)
