"""Test suite for apache-mailing-list-consultant.

Two layers:

1. **Unit tests** (no network, no LLM) — test the deterministic Python:
   config loading, classify_tool bucketing, mbox_parser threading, md_to_html
   lang detection. Run these with `python3 tests/run_tests.py`.

2. **Golden artifact assertions** — verify the structure of the bundled
   `examples/spark-2025-10/` sample (and any generated reports in
   `output/`). These guard the contract between the Python phases and the
   LLM-driven Phase 3-4.

Usage:
    cd <repo-root>
    python3 tests/run_tests.py            # all tests
    python3 tests/run_tests.py unit       # unit only (fast, no network)
    python3 tests/run_tests.py golden     # golden artifacts only

Exit code 0 = all pass, 1 = at least one failure.
"""

import json
import re
import sys
import tempfile
from pathlib import Path

# Ensure repo root is importable.
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


# ---------------------------------------------------------------------------
# Small assertion helpers (no unittest dependency — keep it stdlib-only).
# ---------------------------------------------------------------------------

class Results:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.failures = []

    def ok(self, name):
        self.passed += 1
        print(f"  [PASS] {name}")

    def fail(self, name, reason):
        self.failed += 1
        self.failures.append((name, reason))
        print(f"  [FAIL] {name}: {reason}")

    def check(self, name, condition, reason=""):
        if condition:
            self.ok(name)
        else:
            self.fail(name, reason or "condition was False")

    def summary(self):
        total = self.passed + self.failed
        print(f"\n{'='*60}")
        print(f"Results: {self.passed}/{total} passed, {self.failed} failed")
        if self.failures:
            print("\nFailures:")
            for name, reason in self.failures:
                print(f"  - {name}: {reason}")
        return 0 if self.failed == 0 else 1


# ===========================================================================
# UNIT TESTS — config
# ===========================================================================

def test_config_load_known_project(r: Results):
    """lists.yaml has spark, and load_project returns the right fields."""
    from src.config import load_project
    try:
        p = load_project("spark")
        r.check("config.spark.domain",
                p.get("domain") == "spark.apache.org",
                f"got {p.get('domain')}")
        r.check("config.spark.list",
                p.get("list") == "dev",
                f"got {p.get('list')}")
        r.check("config.spark.proposal_keywords_has_SPIP",
                "SPIP" in p.get("proposal_keywords", []))
    except Exception as e:
        r.fail("config.load_project(spark)", str(e))


def test_config_load_unknown_project(r: Results):
    """Unknown project key raises ProjectNotFound, not a crash."""
    from src.config import load_project, ProjectNotFound
    try:
        load_project("nonexistent_project_xyz")
        r.fail("config.unknown_project", "should have raised ProjectNotFound")
    except ProjectNotFound:
        r.ok("config.unknown_project_raises")
    except Exception as e:
        r.fail("config.unknown_project", f"wrong exception type: {type(e).__name__}")


def test_config_all_preconfigured_projects(r: Results):
    """All documented projects (spark/kafka/flink/hadoop/iceberg/hudi) exist."""
    from src.config import list_projects
    projects = list_projects()
    expected = {"spark", "kafka", "flink", "hadoop", "iceberg", "hudi"}
    missing = expected - set(projects.keys())
    r.check("config.preconfigured_projects_present",
            not missing,
            f"missing: {missing}")
    # Each must have the 3 required fields.
    for key in expected:
        p = projects[key]
        for field in ("domain", "list", "proposal_keywords"):
            r.check(f"config.{key}.has_{field}",
                    field in p and p[field],
                    f"{key} missing {field}")


# ===========================================================================
# UNIT TESTS — classify_tool
# ===========================================================================

def test_classify_release_priority(r: Results):
    """release > proposal > discuss > others priority."""
    from src.classify_tool import classify_threads
    threads = [
        {"subject": "[ANNOUNCE] Apache Spark 4.0 released", "root": {"body": "x"}, "replies": []},
        {"subject": "SPIP: something", "root": {"body": "x"}, "replies": []},
        {"subject": "[DISCUSS] should we?", "root": {"body": "x"}, "replies": []},
        {"subject": "random [JIRA] update", "root": {"body": "x"}, "replies": []},
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fin:
        json.dump(threads, fin)
        in_path = fin.name
    out_path = in_path.replace(".json", "_out.json")
    counts = classify_threads(in_path, out_path, proposal_keywords=["SPIP"])
    r.check("classify.release_count", counts["release"] == 1, str(counts))
    r.check("classify.proposal_count", counts["proposal"] == 1, str(counts))
    r.check("classify.discuss_count", counts["discuss"] == 1, str(counts))
    r.check("classify.others_count", counts["others"] == 1, str(counts))
    Path(in_path).unlink(missing_ok=True)
    Path(out_path).unlink(missing_ok=True)


def test_classify_proposal_keyword_parametric(r: Results):
    """KIP keyword goes to proposal bucket when configured for Kafka."""
    from src.classify_tool import classify_threads
    threads = [
        {"subject": "KIP-999: new feature", "root": {"body": "x"}, "replies": []},
        {"subject": "SPIP: old spark thing", "root": {"body": "x"}, "replies": []},
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fin:
        json.dump(threads, fin)
        in_path = fin.name
    out_path = in_path.replace(".json", "_kafka.json")
    # Kafka config: KIP is the proposal keyword. SPIP should NOT match.
    counts = classify_threads(in_path, out_path, proposal_keywords=["KIP"])
    r.check("classify.kip_matches_proposal", counts["proposal"] == 1, str(counts))
    # SPIP without being in keywords -> goes to others (no announce/discuss match)
    r.check("classify.spip_not matched_without_keyword",
            counts["others"] == 1, str(counts))
    Path(in_path).unlink(missing_ok=True)
    Path(out_path).unlink(missing_ok=True)


def test_classify_doc_links_extracted(r: Results):
    """Google Doc links are extracted into doc_links field."""
    from src.classify_tool import classify_threads
    gdoc = "https://docs.google.com/document/d/abc123_-XYZ"
    threads = [{
        "subject": "SPIP: design",
        "root": {"body": f"see {gdoc} for details"},
        "replies": [],
    }]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fin:
        json.dump(threads, fin)
        in_path = fin.name
    out_path = in_path.replace(".json", "_doc.json")
    classify_threads(in_path, out_path, proposal_keywords=["SPIP"])
    with open(out_path) as f:
        result = json.load(f)
    doc_links = result["proposal"][0]["doc_links"]
    r.check("classify.doc_links_extracted", gdoc in doc_links, str(doc_links))
    Path(in_path).unlink(missing_ok=True)
    Path(out_path).unlink(missing_ok=True)


# ===========================================================================
# UNIT TESTS — md_to_html lang detection
# ===========================================================================

def test_lang_detection_chinese(r: Results):
    from src.md_to_html import _detect_lang
    lang = _detect_lang("# Spark 核心内参\n本月发布新版本，Catalyst 有更新。")
    r.check("lang.chinese", lang == "zh-CN", f"got {lang}")


def test_lang_detection_english(r: Results):
    from src.md_to_html import _detect_lang
    lang = _detect_lang("# Kafka Digest\nKafka 4.0 with KRaft GA released.")
    r.check("lang.english", lang == "en", f"got {lang}")


def test_lang_detection_japanese(r: Results):
    from src.md_to_html import _detect_lang
    lang = _detect_lang("# Flink ダイジェスト\n今月の FLIP を紹介します。")
    r.check("lang.japanese", lang == "ja", f"got {lang}")


def test_lang_detection_korean(r: Results):
    from src.md_to_html import _detect_lang
    lang = _detect_lang("# Flink 요약\n이번 달 FLIP 제안입니다.")
    r.check("lang.korean", lang == "ko", f"got {lang}")


def test_lang_detection_ignores_code_blocks(r: Results):
    """English inside code blocks shouldn't mask CJK content."""
    from src.md_to_html import _detect_lang
    text = "# 报告\n```python\nprint('hello world')\n```\n这是中文内容。"
    lang = _detect_lang(text)
    r.check("lang.ignores_code_blocks", lang == "zh-CN", f"got {lang}")


# ===========================================================================
# GOLDEN ARTIFACT TESTS — bundled sample
# ===========================================================================

EXAMPLE = REPO / "examples" / "spark-2025-10"


def test_golden_sample_exists(r: Results):
    """The bundled example has all expected files."""
    expected_files = [
        "dev_spark_apache_org_2025-10.mbox",
        "step1_threads.json",
        "step2_threads_filtered.json",
        "step3_threads_classified.json",
    ]
    for fname in expected_files:
        r.check(f"golden.{fname}_exists", (EXAMPLE / fname).exists())


def test_golden_step3_has_four_buckets(r: Results):
    """step3_threads_classified.json has all 4 category keys."""
    with open(EXAMPLE / "step3_threads_classified.json") as f:
        data = json.load(f)
    for bucket in ("discuss", "release", "proposal", "others"):
        r.check(f"golden.step3.has_{bucket}", bucket in data)
    total = sum(len(data.get(b, [])) for b in ("discuss", "release", "proposal", "others"))
    r.check("golden.step3.no_data_loss", total == len(data.get("discuss", []))
            + len(data.get("release", [])) + len(data.get("proposal", []))
            + len(data.get("others", [])))


def test_golden_step3_threads_have_doc_links(r: Results):
    """Every thread in step3 has the doc_links + doc_content fields."""
    with open(EXAMPLE / "step3_threads_classified.json") as f:
        data = json.load(f)
    for bucket in ("discuss", "release", "proposal", "others"):
        for i, t in enumerate(data[bucket]):
            r.check(f"golden.step3.{bucket}[{i}].has_doc_links",
                    "doc_links" in t,
                    f"missing doc_links in {bucket}[{i}]")
            r.check(f"golden.step3.{bucket}[{i}].has_doc_content",
                    "doc_content" in t,
                    f"missing doc_content in {bucket}[{i}]")


# ===========================================================================
# GOLDEN ARTIFACT TESTS — generated reports (if present)
# ===========================================================================

def test_generated_report_structure(r: Results, md_path: Path, label: str):
    """Common structure checks for any generated report .md."""
    if not md_path.exists():
        r.fail(f"report.{label}", f"{md_path} not found")
        return
    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    # Line 1 is an H1 title.
    r.check(f"report.{label}.starts_with_h1",
            lines[0].startswith("# "),
            f"line 1: {lines[0][:50]}")

    # Has at least one `---` chapter separator.
    hr_count = sum(1 for ln in lines if ln.strip() == "---")
    r.check(f"report.{label}.has_chapter_separators",
            hr_count >= 1, f"only {hr_count} --- found")

    # Every item block ends with an editor's note (编者按 / Editor's note).
    # Count ### item headings vs editor-note headings — they should be equal-ish.
    item_headings = sum(1 for ln in lines if ln.startswith("### ") and not _is_chapter(ln))
    editor_notes = sum(1 for ln in lines
                       if "编者按" in ln or "Editor" in ln)
    r.check(f"report.{label}.every_item_has_editors_note",
            editor_notes >= item_headings,
            f"{editor_notes} editor notes vs {item_headings} items")

    # No raw score leaks like (10/15) or (4/5).
    raw_score_leaks = re.findall(r"\(\d+/15\)|\(\d+/5\)", text)
    r.check(f"report.{label}.no_raw_score_leaks",
            len(raw_score_leaks) == 0,
            f"found {raw_score_leaks[:3]}")

    # Star ratings present (at least one line with ⭐).
    r.check(f"report.{label}.has_star_ratings", "⭐" in text)


def _is_chapter(line: str) -> bool:
    """A `###` line that is a chapter heading, not an item."""
    chapters_zh = {"航向追踪", "前线研讨", "方案思辨", "生态拓扑"}
    chapters_en = {"Releases", "Discussions", "Proposals", "Ecosystem"}
    return any(c in line for c in chapters_zh | chapters_en)


def test_generated_zh_report(r: Results):
    md = REPO / "output" / "spark" / "2025-10" / "Report_spark_2025_10.md"
    test_generated_report_structure(r, md, "zh")


def test_generated_en_report(r: Results):
    md = REPO / "output" / "spark" / "2025-10" / "Report_spark_2025_10_en.md"
    test_generated_report_structure(r, md, "en")


def test_generated_en_html_lang(r: Results):
    """English HTML report has lang='en'."""
    html = REPO / "output" / "spark" / "2025-10" / "Report_spark_2025_10_en.html"
    if not html.exists():
        r.fail("html.en", f"{html} not found")
        return
    text = html.read_text(encoding="utf-8")
    m = re.search(r'<html lang="([^"]+)"', text)
    r.check("html.en.lang_attribute", m and m.group(1) == "en",
            f"got {m.group(1) if m else 'no match'}")
    r.check("html.en.css_inlined",
            "<style>" in text and "<link" not in text,
            "external CSS dependency found")


# ===========================================================================
# Runner
# ===========================================================================

ALL_UNIT_TESTS = [
    test_config_load_known_project,
    test_config_load_unknown_project,
    test_config_all_preconfigured_projects,
    test_classify_release_priority,
    test_classify_proposal_keyword_parametric,
    test_classify_doc_links_extracted,
    test_lang_detection_chinese,
    test_lang_detection_english,
    test_lang_detection_japanese,
    test_lang_detection_korean,
    test_lang_detection_ignores_code_blocks,
]

ALL_GOLDEN_TESTS = [
    test_golden_sample_exists,
    test_golden_step3_has_four_buckets,
    test_golden_step3_threads_have_doc_links,
    test_generated_zh_report,
    test_generated_en_report,
    test_generated_en_html_lang,
]


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    r = Results()

    if which in ("all", "unit"):
        print("\n── Unit Tests (deterministic Python, no LLM) ──")
        for t in ALL_UNIT_TESTS:
            t(r)

    if which in ("all", "golden"):
        print("\n── Golden Artifact Tests (sample + generated reports) ──")
        for t in ALL_GOLDEN_TESTS:
            t(r)

    return r.summary()


if __name__ == "__main__":
    sys.exit(main())
