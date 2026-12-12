# Feature Backlog

Backlog for the "Are the Campaigns Working?" challenge. It breaks the agent, evaluator, and
submission work into small features that follow the coding workflow in [AGENTS.md](./AGENTS.md):
one feature branch per item, focused tests passing before an atomic Conventional Commit, then a
rebase onto `main` and a synchronized merge.

Statuses: `todo`, `in progress`, `done`. Update the status when the feature's branch merges into
`main`. Suggested branch names use the repository's existing `type/short-topic` style.

## Epic 1 — Data access layer

Read-only accessors over the files in [dataset/](./dataset). Every later feature builds on these,
so each accessor ships with focused tests against the real dataset files.

| # | Feature | Branch | Status |
| --- | --- | --- | --- |
| 1.1 | Request loader: parse `marketing_requests.csv` and `sample_marketing_requests.csv` into typed request records (`case_id`, `campaign_id`, `question`, `as_of`, `decision_deadline`, `budget_usd`, objective and secondary-limit fields) | `feat/request-loader` | done |
| 1.2 | Campaign brief loader: resolve `campaign_id` to its Markdown brief in `dataset/campaign_briefs/` and extract goal, audience, qualifying outcome, budget, and deadline | `feat/brief-loader` | done |
| 1.3 | Scope accessor: query `case_scopes.sqlite` by `case_id`, exposing eligibility, `max_spend_usd`, and delivery dimensions per `scope_id` | `feat/scope-accessor` | done |
| 1.4 | Ad catalog accessor: query `ads.sqlite` for campaign and peer ads (`ad_source`), copy, CTA, brand, and `media_path` | `feat/ad-catalog-accessor` | done |
| 1.5 | Ad limits accessor: query `ad_limits.sqlite` by scope and ad, honoring `effective_on`/`reported_on` against the request cutoff | `feat/ad-limits-accessor` | done |
| 1.6 | Delivery accessor: query `delivery_report.sqlite` by scope and ad with date filtering (impressions, clicks, interactions, video starts, spend) | `feat/delivery-accessor` | done |
| 1.7 | Outcome accessor: query `outcome_reports.sqlite` by `delivery_id`, separating funnel vs outcome stages and respecting `reported_on`/`settles_on` | `feat/outcome-accessor` | done |
| 1.8 | Secondary metrics accessor: query `secondary_reports.sqlite` (numerator, denominator, window) with settlement-aware filtering | `feat/secondary-accessor` | done |
| 1.9 | A/B test accessor: query `ab_tests.sqlite` for comparison arms, changed element, held-fixed factors, and arm delivery IDs | `feat/ab-test-accessor` | done |
| 1.10 | Video segment accessor: query `video_segment_metrics.sqlite` for segment windows, playback retention, and CTA clicks | `feat/video-segment-accessor` | done |
| 1.11 | Media resolver: map `media_path` to files under `dataset/media/` and classify image vs video for creative inspection | `feat/media-resolver` | done |

## Epic 2 — Evidence and cutoff rules

| # | Feature | Branch | Status |
| --- | --- | --- | --- |
| 2.1 | `as_of` cutoff filter: a single shared rule that excludes reports published after the cutoff and treats unsettled records (`settles_on` after cutoff, NULL counts) as pending | `feat/as-of-cutoff` | done |
| 2.2 | Evidence ledger: collect every report, comparison, and creative ID the agent uses, with a note on what each supports, to back `evidence_refs_json` | `feat/evidence-ledger` | in progress |
| 2.3 | Peer benchmark gate: allow peer-ad performance as a benchmark only when goal, audience, and measurement window are comparable | `feat/peer-benchmark-gate` | in progress |

## Epic 3 — Metrics engine

| # | Feature | Branch | Status |
| --- | --- | --- | --- |
| 3.1 | Funnel metrics: compute CTR, cost per confirmed outcome, and stage counts per ad × scope from deliveries joined to outcome reports | `feat/funnel-metrics` | done |
| 3.2 | Secondary limit check: compute the secondary metric from numerator/denominator records and evaluate it against the request's operator and limit | `feat/secondary-limit-check` | done |
| 3.3 | Net-value objective: support signed contribution per qualifying unit (e.g. request-supplied per-unit values, returns and credits already reflected) | `feat/net-value-metric` | todo |
| 3.4 | Completed-comparison analysis: for a relevant `comparison_id`, compute both arms' primary and secondary movement and whether the result changes the recommendation | `feat/comparison-analysis` | in progress |
| 3.5 | Video segment analysis: retention drop-off and CTA engagement per segment window, cited by timestamps from the linked original video | `feat/video-segment-analysis` | done |

Item 3.3 is split to keep the arithmetic independently testable; it remains incomplete until
dated, ad-specific terms can be retrieved and applied by the agent.

| # | Feature | Branch | Status |
| --- | --- | --- | --- |
| 3.3a | Calculate net contribution from confirmed counts, explicit per-unit terms, and spend | `feat/net-value-metric` | done |
| 3.3b | Project whole qualifying outcomes for a full reservation and calculate net value using explicit terms | `feat/projected-reservation-value` | done |

Items 2.2 and 2.3 have standalone utilities but still require integration into the agent.
The 3.4 arm-metric tool handles cost and outcome objectives and cites the underlying records;
net-value comparisons, causal interpretation, and recommendation changes remain outstanding.

## Epic 4 — Agent and planning

| # | Feature | Branch | Status |
| --- | --- | --- | --- |
| 4.1 | Agent tool layer: expose the brief, performance, creative, comparison, and limit accessors as callable agent tools | `feat/agent-tools` | in progress |
| 4.2 | Creative inspection: extract decision-relevant details from ad copy, images, and video (openings, offers, CTAs) with exact line, image-detail, or timestamp citations | `feat/creative-inspection` | todo |
| 4.3 | Allocation planner: choose ads and scopes, split `budget_usd` within scope eligibility, scope `max_spend_usd`, and ad limits, and compute `unallocated_budget_usd` from rollout allocations alone | `feat/allocation-planner` | in progress |
| 4.4 | Creative recommendations: keep/edit/make recommendations with the creative element and supporting evidence; include a usable creative brief when a new creative is requested | `feat/creative-recommendations` | todo |
| 4.5 | Proposed A/B designs: state arms, changed element, held-fixed factors, and the decision threshold; when the request gives test prices or a result-use date, estimate arm costs, one-time fees, remaining budget, and delivery-plus-reporting time | `feat/proposed-ab-design` | in progress |
| 4.6 | Rationale generation: a brief explanation tying the plan to the client's goal, budget, and secondary limit, grounded in the evidence ledger (no hardcoded case answers) | `feat/rationale-generation` | todo |

The 4.5 calculator and case-linked, source-cited proposal tool are implemented. The caller
must still author and verify the design; evidence-grounded generation and integration with
a running agent remain outstanding.
The 4.1 tools batch client and peer records and track citations, but creative inspection
and integration into a running agent remain outstanding.
Peer evidence retrieval and a conservative secondary-rate gate are available, but item 2.3
remains in progress until primary benchmarking and the agent use the comparability policy.
The 4.3 allocation checker validates caller-selected placements and declared capacity
projections conservatively. Ranking, evidence-derived forecasts, and the complete planner
remain outstanding.

## Epic 5 — Output contract

| # | Feature | Branch | Status |
| --- | --- | --- | --- |
| 5.1 | Output writer: emit `output.csv` at the repository root with the exact published header and one row per scored request | `feat/output-writer` | done |
| 5.2 | JSON field serializers: each `_json` column as an array of objects per [dataset/output_json.md](./dataset/output_json.md), `[]` when empty, with optional forecast/uncertainty/test-feasibility fields when requested | `feat/json-serializers` | done |
| 5.3 | Contract validator: deterministic check of header, full `case_id` coverage, JSON parseability, and budget arithmetic before a run is called complete | `feat/output-validator` | done |
| 5.4 | Full-run driver: run all 500 scored requests through the agent API with batching, caching, and resume-on-failure | `feat/full-run-driver` | todo |

## Epic 6 — Evaluator

| # | Feature | Branch | Status |
| --- | --- | --- | --- |
| 6.1 | Evaluator harness: iterate scored cases and produce one verdict per `case_id` in [code/evaluation/evaluation.md](./code/evaluation/evaluation.md) | `feat/evaluator-harness` | todo |
| 6.2 | Evidence checks: verify the agent retrieved the right brief and records from the correct scope and used only evidence available at `as_of` | `feat/eval-evidence-checks` | todo |
| 6.3 | Reasoning checks: verify metric calculations, creative claims, and that proposed tests answer the client's question and address cost and timing when specified | `feat/eval-reasoning-checks` | todo |
| 6.4 | Decision checks: verify the plan follows the objective and respects eligibility, budget, and the secondary limit | `feat/eval-decision-checks` | todo |
| 6.5 | Sample calibration: run the evaluator against `sample_marketing_requests.csv` and `sample_output.csv` to tune the checks before the scored run | `test/eval-sample-calibration` | todo |

## Epic 7 — Reporting and submission

| # | Feature | Branch | Status |
| --- | --- | --- | --- |
| 7.1 | Usage tracker: record provider, model, call counts, and input/output tokens for every model call during a run | `feat/usage-tracker` | todo |
| 7.2 | Usage report: generate [code/evaluation/usage_report.md](./code/evaluation/usage_report.md) from the final full run — totals, per-request averages, estimated costs, and per-model breakdowns | `feat/usage-report` | todo |
| 7.3 | Submission packaging: assemble `code.zip` (code, evaluation verdicts, scored traces, usage report) and verify no secrets or untracked artifacts leak in, per [SUBMISSION.md](./SUBMISSION.md) | `chore/submission-packaging` | todo |

## Maintenance — Python modularization

Keep behavior and the documented `python3 code/main.py` entry point unchanged. Each refactor
updates dependent imports and runs the existing tests against the real dataset.

| # | Task | Branch | Status |
| --- | --- | --- | --- |
| M.1 | Group cutoff, evidence ledger, and peer benchmark policy in an evidence package | `refactor/evidence-package` | done |
| M.2 | Group dataset loaders, accessors, and media resolver in a data-access package; preserve dataset paths | `refactor/data-access-package` | done |
| M.3 | Move tests into a dedicated test package and document the test command | `refactor/test-layout` | done |

## Dependency order

1. Epic 1 accessors unblock everything; 1.1–1.4 first, then the report accessors.
2. Epic 2 (cutoff and ledger) before Epic 3 metrics, since every metric must be cutoff-aware.
3. Epic 3 before Epic 4 planning; 4.3 (allocation) before 5.1–5.3 (output contract).
4. Epic 6 evaluator can start from the sample data (6.5) in parallel once 5.1–5.2 exist.
5. Epic 7 lands last, after the final full run (5.4) that produces the submitted `output.csv`.
6. Complete maintenance tasks M.1–M.3 in order before further feature development.

## Working agreement reminders

- One backlog item per branch; split an item further if its tests can't pass independently.
- A feature is done only when its focused tests pass and the relevant business requirement from
  [problem_statement.md](./problem_statement.md) is met.
- No hardcoded case labels or file-specific answers; decisions must come from retrieved evidence.
- Keep `log.txt`, staged traces, and generated submission files out of version control.
