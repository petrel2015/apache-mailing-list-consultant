---
name: apache-mailing-list-consultant
description: Turn any Apache Software Foundation mailing-list archive (.mbox) into a polished monthly technical intelligence report. Pre-configured for Spark, Kafka, Flink, Hadoop, Iceberg, Hudi; add more in lists.yaml. Use whenever the user wants to process an Apache mailing list, summarize a dev/user list, produce a monthly digest, or understand what happened on a project's list in a given month. Triggers on phrases like "总结邮件列表", "邮件月报", "apache 邮件", "Kafka 月报", "Flink 内参", "Hadoop 动态", "summarize mailing list", "mailing list digest", "what happened on the dev list", "monthly digest of", or whenever an Apache .mbox needs to be turned into a report. Downloads the mbox automatically from lists.apache.org given just a project name and a month.
license: MIT
compatibility: Requires Python 3.10+ with mailbox, dateutil, click, rich, pyyaml, markdown (see requirements.txt). Phase 0 downloads from lists.apache.org (network access needed). Optionally uses WebFetch to pull release notes and design docs.
---

# Apache Mailing List Consultant · 顾问

Turn any Apache mailing-list `.mbox` archive into a polished monthly technical intelligence report. The pipeline runs in five phases: **fetch → parse → classify → summarize → compose**. Each phase produces a numbered JSON artifact so progress is transparent and resumable.

## ⚠️ Output Language — READ FIRST

**The report's language MUST follow the language of the user's request.** This is the single most important rule in this skill.

| If the user asks in... | Write the entire report in... |
| :--- | :--- |
| 中文 | 中文（Chinese, Simplified） |
| English | English |
| 日本語 | 日本語（Japanese） |
| 한국어 | 한국어（Korean） |
| Français / Deutsch / Español / ... | that same language |

**Rules:**
1. Detect the user's language from their request message — not from the mbox (which is always English, since Apache lists are English).
2. Apply that language to **every piece of output**: the report title, section headings, every summary field, the `编者按 / Editor's note`, the conversation reply, and the HTML file.
3. **Always keep technical terms in English**, regardless of the report language: Shuffle, Catalyst, Tungsten, Codegen, Kubernetes, SPIP, KIP, FLIP, PR, CVE, HPA, CRD, JIRA, Connector, Streams, etc. These lose precision when translated.
4. **Keep section heading names bilingual-safe**: if writing in Chinese, use the canonical Chinese chapter names (航向追踪 / 前线研讨 / 方案思辨 / 生态拓扑, see references/report-template.md). If writing in English or another language, translate them appropriately (e.g. Releases / Discussions / Proposals / Ecosystem).
5. When in doubt, match the user's language exactly — even if the source emails are English.

## The Pipeline at a Glance

```
<project> <YYYY-M> ──▶ (download .mbox from lists.apache.org) ──▶ input/<list>_<domain>_<YYYY-M>.mbox
                                                                            │
.mbox ──▶ step1_threads.json        (parse + thread)
       └─▶ step2_threads_filtered.json  (filter noise)
              └─▶ step3_threads_classified.json  (bucket into 4 categories)
                     ├─▶ step4_release_summary.json   ┐
                     ├─▶ step5_discuss_summary.json   ├─▶ Report_<project>_<YYYY>_<MM>.md  ──▶ .html (optional)
                     └─▶ step6_proposal_summary.json  ┘
```

All artifacts land in `output/<project>/<YYYY-MM>/`. The `YYYY-MM` is derived from the first email's date in the mbox. Scoping by project prevents different projects in the same month from overwriting each other.

## Phase 0 — Fetch (the project key)

The user gives a **project name** (e.g. `spark`, `kafka`) and a **month** (e.g. `2026-5`). Look up the project in `lists.yaml` to get its `list`, `domain`, and `proposal_keywords`. Then run the CLI, which fetches the mbox from Apache Pony Mail and runs Phases 1-2 in one shot:

```bash
python3 main.py --list <project> --month <YYYY-M>
```

This downloads `input/<list>_<domain_slug>_<YYYY-M>.mbox` and produces `step1_threads.json` + `step2_threads_filtered.json` + `step3_threads_classified.json` in `output/<project>/<YYYY-MM>/`.

- **Capture `YYYY-MM` from stdout** — every later phase needs it.
- To see which projects are configured: `python3 main.py --show-projects`.
- To add a project not in lists.yaml: edit `lists.yaml` (append under `projects:`) — no code change needed. The Pony Mail endpoint `https://lists.apache.org/api/mbox.lua?list=<list>&domain=<domain>&d=<YYYY-M>` works for any Apache list.
- If the user already has a `.mbox` file: skip Phase 0, use `--mbox <path>` instead.

## Phase 1 — Parse & Filter

Already done by the `main.py` invocation above (`--list --month` runs fetch + parse + filter + classify in one shot). If you need to re-run just the parse step on an existing mbox:

```bash
python3 main.py --mbox <mbox_path>
```

## Phase 2 — Classify

Already done by `main.py`. It reads `proposal_keywords` from `lists.yaml` (e.g. SPIP for Spark, KIP for Kafka, FLIP for Flink) and buckets filtered threads into 4 categories. Output structure (`step3_threads_classified.json`):

```json
{
  "discuss":  [ ... full thread objects ... ],
  "release":  [ ... ],
  "proposal": [ ... ],
  "others":   [ ... ]
}
```

Each thread object gains two fields: `doc_links` (Google Doc / design-doc URLs found in the body) and `doc_content` (empty placeholder for Phase 3).

The classification rules (priority: release > proposal > discuss > others) are defined in **[references/classification-rules.md](references/classification-rules.md)**. Read that file if a thread's category is ambiguous or the user asks why something was bucketed a certain way.

## Phase 3 — Summarize (parallel)

Generate three independent summaries from the classified threads. These have **no dependencies on each other**, so run them concurrently — either with three parallel `Agent` subagent calls (preferred when available) or sequentially.

For each category, read `step3_threads_classified.json`, extract only that category's array, and produce the corresponding summary file. The exact output schema, scoring rubrics, and per-field guidance are in **[references/summary-schemas.md](references/summary-schemas.md)**.

| Category | Output | Reference section |
|----------|--------|-------------------|
| release  | `step4_release_summary.json`   | "Release Summarizer" |
| discuss  | `step5_discuss_summary.json`   | "Discuss Summarizer" |
| proposal | `step6_proposal_summary.json`  | "Proposal Summarizer" |

**Why parallel:** the three summaries are the most token-heavy work in the pipeline. Running them as subagents keeps each one's context focused on a single category and cuts total wall time.

### Parallel subagent pattern

If `Agent` tool is available, dispatch all three in **one message** (they run concurrently):

```
Agent (release):  "Read output/<project>/<YYYY-MM>/step3_threads_classified.json, process only the 'release' array per references/summary-schemas.md §Release Summarizer, write step4_release_summary.json, return the path + top highlight. Output language: <user's language>."
Agent (discuss):  "Read output/<project>/<YYYY-MM>/step3_threads_classified.json, process only the 'discuss' array per references/summary-schemas.md §Discuss Summarizer, write step5_discuss_summary.json, return the path + top highlight. Output language: <user's language>."
Agent (proposal): "Read output/<project>/<YYYY-MM>/step3_threads_classified.json, process only the 'proposal' array per references/summary-schemas.md §Proposal Summarizer, write step6_proposal_summary.json, return the path + top highlight. Output language: <user's language>."
```

**Pass the user's language to each subagent explicitly** — subagents don't see the original request.

### WebFetch usage (release & proposal only)

- **Release**: if a thread links to release notes (`<project>.apache.org/releases/...`, `github.com/.../releases/tag/...`), use `WebFetch` to pull the actual changelog.
- **Proposal**: if `doc_links` contains a design doc (Google Doc, project wiki, GitHub issue), use `WebFetch` to fetch it. The email often omits the full design; the doc has it, plus comments that feed the `community_discussion` section.
- **Discuss**: rarely needs WebFetch — the email thread is usually self-contained.

## Phase 4 — Compose the Report

Read the three summary JSONs and synthesize the final report. You are a **senior architect of `<project>`** and a **master technical writer** in one role: translate, polish, and add editorial insight.

**Read [references/report-template.md](references/report-template.md)** for the exact per-section format with literal examples. That file is authoritative for output structure.

### Output format — decide based on the user's request

| User said | What to produce |
|-----------|-----------------|
| "生成报告" / "出月报" / "generate report" / "produce a digest" | Write the `.md` file to `output/<project>/<YYYY-MM>/`. Report the path. |
| "HTML" / "网页版" / "邮件版" / "HTML version" / "email-friendly" | After the `.md`, run `python3 src/md_to_html.py <report.md>` to produce a `.html` with inline CSS. The `lang` attribute auto-detects from the report language. |
| "有什么重点" / "快速摘要" / "quick summary" / "what happened" / "tldr" | **Do not write a file.** Output a concise structured summary directly in the conversation, in the user's language. |
| Ambiguous | Default: write `.md`, then give a 2-3 sentence headline summary in the conversation. |

### Report skeleton (Chinese example — adapt chapter names per language)

```markdown
# <项目>核心内参：<YYYY>年<MM>月：<Headline>

### 航向追踪
<Core releases — from step4 where summary tags [Core]>

---

### 前线研讨
<Discussions — from step5>

---

### 方案思辨
<Proposals — from step6>

---

### 生态拓扑
<Ecosystem releases — from step4 where summary tags [Ecosystem]>
```

### Writing rules

1. **OUTPUT LANGUAGE FOLLOWS THE USER'S REQUEST.** (See the "Output Language" section above.) This overrides everything else.
2. **Keep technical terms in English** (Shuffle, Catalyst, Tungsten, Codegen, Kubernetes, SPIP, KIP, FLIP, PR, CVE, HPA, CRD).
3. **Star conversion**: `score.value` (1-5) → that many ⭐; `score.total` (3-15) → `round(total/15*5)` stars. Never show raw numbers like `(10/15)`.
4. **Curate**: split releases into Core vs Ecosystem using the `[Core]`/`[Ecosystem]` tag the Release Summarizer appended to each `summary` field.
5. **Editor's note**: every item ends with one — take the `summary` field and weave in architectural insight specific to `<project>`.
6. **No data loss**: every release, discussion, and proposal from the summary JSONs must appear in the report.

Save to `output/<project>/<YYYY-MM>/Report_<project>_<YYYY>_<MM>.md`.

## When the User Gives Only a Partial Task

Not every invocation runs the full pipeline. Detect which phase the user wants:

| User says | Run |
|-----------|-----|
| "总结 spark 2026-5" / "kafka 月报" / "digest flink 2026-4" | Full pipeline (Phases 0-4) |
| "处理这个 mbox" / 已有 mbox 文件 | Phases 1-4 (skip download) |
| "下载 spark 邮件" / "fetch mbox" | Phase 0 only |
| "分类线程" / "classify threads" | Phase 2 only (needs step2 input) |
| "写报告" / "compose the report" | Phase 4 only (needs step4-6) |

When resuming mid-pipeline, check which `stepN_*.json` files already exist in `output/<project>/<YYYY-MM>/` and skip the phases whose outputs are present and non-empty — don't redo work.

## Input

| Parameter | Description | Example |
|-----------|-------------|---------|
| `project` | Key in lists.yaml | `spark`, `kafka`, `flink`, `hadoop` |
| `month` | YYYY-M to download from lists.apache.org | `2026-5`, `2025-10` |
| `mbox_path` | Path to an existing `.mbox` (alternative to `project`+`month`) | `input/dev_spark_apache_org_2025-10.mbox` |

## Output

Final deliverable: `output/<project>/<YYYY-MM>/Report_<project>_<YYYY>_<MM>.md` (and optional `.html`).
Intermediate artifacts: `step1_threads.json` through `step6_proposal_summary.json` in the same directory.

## Error Handling

- **Phase 0 download fails**: usually a network issue or the month has no archives yet. Check the URL `https://lists.apache.org/api/mbox.lua?list=<list>&domain=<domain>&d=<YYYY-M>` in a browser.
- **Project not in lists.yaml**: tell the user the available keys (`python3 main.py --show-projects`), and offer to add their project to lists.yaml if they give you the list@domain.
- **Phase 1 fails**: usually a dependency gap (`pip install -r requirements.txt`) or malformed mbox. Don't proceed.
- **Phase 3 subagent fails**: the other two are independent — finish what you can, report which category failed.
- **Phase 4 fails but Phase 3 succeeded**: tell the user the JSON summaries are ready and Phase 4 can be retried alone.

## Reference Files

- **[references/classification-rules.md](references/classification-rules.md)** — Phase 2 rules: priority order, per-category matching criteria, edge cases. Read when a thread's category is ambiguous.
- **[references/summary-schemas.md](references/summary-schemas.md)** — Phase 3 schemas: output fields, scoring rubrics, WebFetch guidance for each of the three summarizers.
- **[references/report-template.md](references/report-template.md)** — Phase 4 format: per-section templates with literal examples, star conversion, Core/Ecosystem split, multilingual chapter names.
