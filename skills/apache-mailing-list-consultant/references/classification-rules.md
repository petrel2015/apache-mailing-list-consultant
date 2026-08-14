# Classification Rules

Phase 2 buckets each filtered thread into exactly one of four categories. The `src/classify_tool.py` script implements these rules; this document explains them so ambiguous cases can be reasoned about.

The four buckets are **generic for any Apache project**. The only project-specific part is the Proposal keyword, which comes from `lists.yaml` (`proposal_keywords`): SPIP for Spark, KIP for Kafka, FLIP for Flink, etc.

## Priority Order

Check in this order - first match wins:

```
release > proposal > discuss > others
```

A thread that matches both `release` and `proposal` criteria goes to `release`. This prevents a release announcement that mentions a proposal from being misfiled.

## Category: release

**Hard rule**: the subject MUST contain the string `announce` (case-insensitive).

- Match: `[ANNOUNCE] Apache Spark 3.5.7 released`, `Kafka 4.0 announcement`, `[ANNOUNCE] Apache Flink 2.0.0`
- No match: a subject that only says "release" or mentions a version number but lacks `announce`

Why so strict? Apache dev lists have many threads that *discuss* releases (planning, voting, retrospective) without being the official announcement. Only official announcements belong in the "航向追踪 / Releases" report section. This rule is uniform across Apache projects.

## Category: proposal

Subject contains any of the project's `proposal_keywords` from `lists.yaml` (case-insensitive).

| Project | Keyword | What it stands for |
|---------|---------|-------------------|
| Spark | `SPIP` | Spark Project Improvement Proposal |
| Kafka | `KIP` | Kafka Improvement Proposal |
| Flink | `FLIP` | Flink Improvement Proposal |
| Hadoop | `HADOOP` | Hadoop JIRA convention (HADOOP-xxxxx) |
| Iceberg | `Iceberg Spec` | Iceberg spec evolution |
| Hudi | `HUDI` | Hudi RFC / JIRA convention |

Body typically links to:
- Design docs (Google Docs, project wikis, GitHub Discussions)
- GitHub Issues / PRs
- JIRA tickets (`issues.apache.org/jira/browse/<PROJECT>-xxxxx`)

To add a project with a different proposal convention, set its `proposal_keywords` in `lists.yaml`.

## Category: discuss

Matches if **any** of these hold:

1. Subject contains `[DISCUSS]` (case-insensitive)
2. Subject ends with a question mark `?`
3. Subject contains `question`, `how to`, or `help` (case-insensitive)
4. The body asks for feedback or poses a question, AND the subject does NOT contain a suppressive tag: `[FYI]`, `[JIRA]`, `[post-commit]`

Rule 4 exists because Apache lists get automated `[JIRA]` notifications whose body text may contain a question mark but aren't human discussions. These suppression tags are shared across Apache projects.

## Category: others

Everything that doesn't match above. Typical contents: `[JIRA]` updates, `[VOTE]` leftovers that survived filtering, build notifications, meeting minutes, CI bot output.

## Fields Added by the Classifier

Each thread object in the output gains:

- `doc_links`: array of Google Doc URLs found in the root email body, via regex `https?://docs\.google\.com/document/d/[a-zA-Z0-9_-]+`. Deduplicated. (For projects that host design docs elsewhere — Kafka wiki, GitHub Discussions — the Phase 3 summarizer can extract those links itself.)
- `doc_content`: empty string `""` - a placeholder. The Proposal Summarizer in Phase 3 may fill it with content fetched via WebFetch.

## Critical Constraint

Classification **groups** threads; it does **not** summarize or truncate them. Every thread object - including `body`, `replies`, all nested content - is preserved verbatim in its bucket. The `classify_tool.py` script already enforces this; do not strip fields if hand-editing.

## Verification Checklist

After running the classifier:

1. All four keys (`discuss`, `release`, `proposal`, `others`) exist in the output.
2. Total thread count across all buckets equals the input thread count - no threads lost.
3. Every thread object has `doc_links` and `doc_content` fields.
