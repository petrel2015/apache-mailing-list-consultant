# Report Template

Phase 4 composes the final report. This document is **authoritative** for output structure - follow it exactly. Every section below has a literal example.

## ⚠️ Language Adaptation

**The report language follows the user's request language.** This document shows Chinese examples (the canonical form), but every chapter heading and field label must be translated to match the user's language:

| Chapter (Chinese) | English | Japanese |
|-------------------|---------|----------|
| 航向追踪 (Releases - Core) | Releases | リリース |
| 前线研讨 (Discussions) | Discussions | 議論 |
| 方案思辨 (Proposals) | Proposals | 提案 |
| 生态拓扑 (Releases - Ecosystem) | Ecosystem | エコシステム |

| Field label (Chinese) | English |
|-----------------------|---------|
| 重要指数 | Impact |
| 关键更新 | Key updates |
| 主要影响 | Impact |
| 相关链接 | Links |
| 编者按 | Editor's note |
| 综合指数 | Overall rating |
| 问题现象 | Phenomenon |
| 问题痛点 | Pain point |
| 预期和目标 | Expectation |
| 各方观点 | Opinions |
| 核心动机 | Motivation |
| 关键设计 | Key design |
| 影响价值 | Impact |
| 社区探讨 | Community |
| 赞成观点 / 反对观点 / 其他观点 | Pros / Cons / Questions |

For languages not listed, translate appropriately and keep the same structure. **Always keep technical terms in English** regardless of report language.

## Star Conversion

Two different score types appear in the summary JSONs; convert them differently:

- **Release `score.value`** (1-5): direct star count. `3` -> `⭐⭐⭐`, `4` -> `⭐⭐⭐⭐`, `5` -> `⭐⭐⭐⭐⭐`.
- **Discuss `score.total`** (3-15): convert to a 5-star scale via `round(total / 15 * 5)`. `10` -> `round(3.33)` -> `⭐⭐⭐`. `12` -> `round(4.0)` -> `⭐⭐⭐⭐`.

Never display raw score numbers like `(10/15)` in the final report - stars only.

## Title Format

```markdown
# <项目>核心内参：<YYYY>年<MM>月：<Headline>
```

`<Headline>` is a 1-2 sentence editorial hook you curate from the month's most impactful content. In English: `# <Project> Digest: <Month> <YYYY>: <Headline>`.

Example (Chinese):
```markdown
# Apache Spark 核心内参：2025年10月：Spark 4.1 预览版三发布，迈向 Java 21 与语义化引擎的新纪元
```

Example (English):
```markdown
# Apache Kafka Digest: May 2026: KRaft GA, 4.0 RC, and the Queue semantics debate
```

## Report Skeleton

```markdown
# <Title>

### <Releases - Core chapter>

<Core Release items, one block each>

---

### <Discussions chapter>

<Discuss items, one block each>

---

### <Proposals chapter>

<Proposal items, one block each>

---

### <Ecosystem chapter>

<Ecosystem Release items, one block each>
```

Separate chapters with `---` horizontal rules. Blank line before each chapter heading. Omit any chapter that has zero items (e.g. if there are no Ecosystem releases, drop that chapter entirely - don't leave an empty heading).

---

## Chapter 1: Releases — Core

**Source**: `step4_release_summary.json`, filtered to items whose `summary` ends with `[Core]`.

### Format per item

```markdown
### <software_version>
#### <Impact label>: <stars from score.value>
#### <Key updates label>:
-   <Key Update A>: <Content>
-   <Key Update B>: <Content>
#### <Impact value label>: <impact_value>
#### <Links label>:
-   [<link.type>：<link.url>](<link.url>)
#### <Editor's note label>: <summary field, weaving in architectural insight>
```

### Literal example (Chinese)

```markdown
### Apache Spark 4.1.0-preview3
#### 重要指数: ⭐⭐⭐⭐
#### 关键更新:
-   **环境现代化**: 全面支持 Java 17/21、Scala 2.13 以及 Python 3.10+。
-   **远程连接增强**: 重点优化 Spark Connect 架构，提升远程连接的稳定性和功能覆盖。
#### 主要影响: 为社区提供了对 Spark 4.1 新特性的早期测试机会，特别是 Spark Connect 和现代 Java 运行时的兼容性验证。
#### 相关链接:
-   [Official：https://spark.apache.org/docs/4.1.0-preview3/](https://spark.apache.org/docs/4.1.0-preview3/)
#### 编者按: 这是 Spark 4.1 路线图中的关键里程碑。通过拥抱 Java 21 和持续打磨 Spark Connect，Spark 正在释放出强烈的信号：未来将转向更加解耦、现代化的客户端-服务器架构。
```

### Literal example (English)

```markdown
### Apache Kafka 4.0.0
#### Impact: ⭐⭐⭐⭐⭐
#### Key updates:
-   **KRaft mode GA**: ZooKeeper fully removed; KRaft is the only metadata quorum.
-   **New Queue API**: First-class topic-queue semantics for lighter-weight messaging.
#### Impact: Mandatory migration for all deployments still on ZooKeeper; the biggest architectural shift since Kafka 0.8.
#### Links:
-   [Official：https://kafka.apache.org/40/documentation.html](https://kafka.apache.org/40/documentation.html)
#### Editor's note: Kafka 4.0 is the line in the sand for KRaft. By removing ZooKeeper entirely, the project commits to a metadata architecture that is horizontally scalable and operationally far simpler — but the migration cost means the long tail of ZK deployments will define the real adoption curve.
```

---

## Chapter 2: Discussions

**Source**: `step5_discuss_summary.json`.

### Format per item

```markdown
### <translated topic> (<original English subject>)
-   <Overall rating label>: <stars from score.total>

#### <Phenomenon label>: <phenomenon>
#### <Pain point label>: <pain_point>
#### <Expectation label>: <expectation>
#### <Opinions label>:
-   <Person A>: <Opinion>
-   <Person B>: <Opinion>
#### <Editor's note label>: <summary field, weaving in architectural insight>
```

The topic heading keeps both the translated title (in report language) and the original English subject in parentheses, so readers can find the thread.

### Literal example (Chinese)

```markdown
### GroupBy 同时使用 Count Distinct 与 Percentile 导致的复杂计划 (Unexpected behavior when using groupBy and count_distinct + percentile)
-   综合指数: ⭐⭐⭐⭐

#### 问题现象: 在执行包含 `count_distinct` 和 `percentile` 的聚合查询时，Spark Catalyst 会生成一个包含多层 ObjectHashAggregate 的复杂物理计划。
#### 问题痛点: 复杂的计划导致执行性能下降，且开发者难以理解为何简单的聚合逻辑会演变成如此厚重的计划。
#### 预期和目标: 验证该执行计划的正确性，探讨是否有优化空间。
#### 各方观点:
-   **FengYu Cao**: 提供了详尽的复现代码和物理计划图，质疑计划的合理性。
-   **Herman van Hovell**: 解释称这是为了正确处理 `count_distinct` 而触发的多步重写逻辑，是 Catalyst 优化器的既定行为。
#### 编者按: 这是对 Catalyst 聚合重写逻辑的一次深度审视。多去重或去重与复杂聚合的组合，往往会迫使优化器选择更复杂的计划以平衡内存占用和 Shuffle 数据量。
```

---

## Chapter 3: Proposals

**Source**: `step6_proposal_summary.json`.

### Format per item

```markdown
### <translated topic> (<original English subject>)

#### <Motivation label>: <motivation>
#### <Key design label>: <key_design>
#### <Impact label>: <impact_value>
#### <Links label>
-   [<link.type>：<link.url>](<link.url>)
#### <Community label>:
-   <Pros label>: <pros>
-   <Cons label>: <cons>
-   <Questions label>: <questions>
#### <Editor's note label>: <summary field, weaving in architectural insight>
```

The `Community` pros/cons/questions come from the community feedback paragraph at the end of the Proposal `summary` field. If the mailing list was quiet but the design doc had comments, those comments are the source.

### Literal example (Chinese — Spark SPIP)

```markdown
### Spark 指标与语义建模提案 (SPIP: The metrics & semantic modeling in Spark)

#### 核心动机: 弥合业务逻辑（指标）与物理数据 schema 之间的语义鸿沟。当前指标在不同工具下重复定义，导致不一致。
#### 关键设计: 在 Spark 内引入语义建模层。核心特性：1) 一次定义指标，跨维度复用；2) 语义映射逻辑名到物理列；3) 集成 Spark SQL 将逻辑查询解析为物理计划。关联 SPARK-54119。
#### 影响价值: 跨组织一致的指标产出、简化指标管理、增强 AI/LLM 数据探索能力。
#### 相关链接
-   [JIRA：https://issues.apache.org/jira/browse/SPARK-54119](https://issues.apache.org/jira/browse/SPARK-54119)
-   [Google Doc：https://docs.google.com/document/d/1xVTLijvDTJ90lZ_ujwzf9HvBJgWg0mY6cYM44Fcghl0](https://docs.google.com/document/d/1xVTLijvDTJ90lZ_ujwzf9HvBJgWg0mY6cYM44Fcghl0)
#### 社区探讨:
-   赞成观点: 认为这是 Spark 向"语义引擎"演进的关键一步。
-   反对观点: 担忧引擎职责膨胀，增加维护复杂度。
-   其他观点: 关注与现有 Catalog 体系的兼容性。
#### 编者按: 这是一个高度雄心的提案，推动 Spark 从"计算引擎"走向"语义引擎"。通过将指标定义内嵌到引擎，确保 "Revenue" 在 SQL、Scala 或 LLM agent 中语义一致。
```

### Literal example (English — Kafka KIP)

```markdown
### Queue semantics for Kafka topics (KIP-942: Queues for Kafka)

#### Motivation: Kafka's pub/sub model forces every consumer in a group to handle every message in a partition, which doesn't fit request/reply and work-queue workloads where messages should be assigned to exactly one consumer.
#### Key design: Introduce a `share` group type with server-side delivery acknowledgment and per-message (not per-partition) assignment. Consumers ACK or NACK individual messages; NACK'd messages are redelivered. Linked to KAFKA-942.
#### Impact: Enables lightweight queue-style workloads (task distribution, request/reply) without a separate system.
#### Links
-   [JIRA：https://issues.apache.org/jira/browse/KAFKA-942](https://issues.apache.org/jira/browse/KAFKA-942)
#### Community:
-   Pros: Closes the "Kafka vs RabbitMQ" gap; many users run a second broker just for queues.
-   Cons: Adds state to the broker; scalability of the share-group coordinator is unproven at scale.
-   Questions: How does this interact with transactions and exactly-once semantics?
#### Editor's note: This KIP directly attacks Kafka's longest-standing workload gap. The per-message assignment model is a real architectural shift away from partition-ownership, and its success will hinge on whether the share-coordinator scales as well as the consumer-group coordinator has.
```

---

## Chapter 4: Releases — Ecosystem

**Source**: `step4_release_summary.json`, filtered to items whose `summary` ends with `[Ecosystem]`.

Format per item is **identical to Chapter 1**. Skip this chapter entirely if there are no Ecosystem items.

---

## HTML Wrapping (optional)

When the user wants an HTML version, after writing the `.md`:

```bash
python3 src/md_to_html.py output/<project>/<YYYY-MM>/Report_<project>_<YYYY>_<MM>.md
```

This produces a self-contained `.html` with inline CSS (no external assets - email-friendly, opens in any browser). The `<html lang="...">` attribute is auto-detected from the report content (zh-CN / en / ja / ko). To override:

```bash
python3 src/md_to_html.py <report.md> <output.html> <lang>
```

Report the HTML path to the user alongside the MD path.

---

## Writing Rules (apply to all chapters)

1. **OUTPUT LANGUAGE FOLLOWS THE USER'S REQUEST.** See SKILL.md §"Output Language". This overrides everything else.
2. **Keep technical terms in English**: Shuffle, Catalyst, Tungsten, Codegen, Kubernetes, SPIP, KIP, FLIP, PR, CVE, HPA, CRD, etc. These lose precision when translated.
3. **Polish, don't machine-translate**: use mature technical-prose idioms. In Chinese: 阵痛、基石、演进、解耦、一等公民. In English: tipping point, cornerstone, decoupling, first-class citizen.
4. **Every item ends with the editor's note**: take the `summary` field and weave in your own architectural insight. Don't just copy-paste the summary.
5. **No data loss**: every item from the three summary JSONs must appear in the report. If a summary JSON has 5 releases, the report has 5 release blocks (split across Core/Ecosystem chapters).
6. **Consistent formatting**: same heading depth (`###` for items, `####` for sub-fields), same bullet style (`-   ` with two trailing spaces), same blank-line spacing.
