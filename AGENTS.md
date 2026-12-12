# HackerRank Orchestrate · December 2026

## Coding workflow

These rules apply to every change in this repository:

- Start work only from a dedicated feature branch; never make implementation or bug-fix changes directly on `main`.
- Keep branches focused on one small feature or bug fix. Split large work into independently testable changes.
- Pick work from the [feature backlog](BACKLOG.md) and update an item's status when its branch merges into `main`.
- Before starting a branch, check `git status` and preserve unrelated work.
- Use established Conventional Commit prefixes for commit subjects, such as `feat:`, `fix:`, `docs:`, `test:`, `chore:`, or `refactor:`.
- A feature is complete only when its focused tests pass and the change satisfies the relevant business requirements.
- Commit each complete, passing feature as an atomic commit with a clear subject. Do not leave passing work uncommitted.
- Write a specific, imperative Conventional Commit subject that makes the change understandable without reading the diff; use an optional scope when it adds clarity. Keep the subject concise rather than cryptic, and put additional rationale or implementation detail in the commit body.
- After focused validation passes, push the feature branch and open a pull request to `main` before merging. Give the PR a specific title and a body that states the purpose and backlog item, summarizes the change, and records the validation run and result.
- Rebase the completed feature branch onto the latest `main`, resolve conflicts, rerun the focused validation on the rebased branch, and sync `main` with the remote before merging or fast-forwarding the feature.
- When merging the branch into `main`, prefer a fast-forward merge only when the main branch history has not diverged. Otherwise, rebase the feature branch first and repeat its validation.
- Never force-push shared branches. If a remote is unavailable, report the sync blocker rather than claiming the repositories are synchronized.

## Start here

1. Read the [problem statement](problem_statement.md) for the task. Use the published [output contract](problem_statement.md#required-output) and [tool and evaluator requirements](problem_statement.md#what-you-need-to-build) when implementing or checking a run.
2. Put your implementation in `code/`. Check the [input list](problem_statement.md#files-provided) for the files needed for a scored run. Use the examples in the published problem statement for format questions before kickoff.
3. Keep the participant-facing kickoff inputs under `dataset/` intact. Generate `output.csv` at the repository root by running the solution through its API. If the generated CSV needs a correction, fix the solution and rerun it.

## Checks before calling a run complete

- Use `as_of` as the cutoff for historical evidence. Cite the records behind each claim and check the eligible markets, audiences, and channels.
- Check the client's primary metric, secondary limit, and remaining budget. Use completed comparisons available by the cutoff and check the cost and timing of any proposed test against the request.
- Generate one allocation record for each scored request. Check the header, case ID coverage, and JSON fields against the published output contract.
- In `code.zip`, include one evaluator verdict per scored case in `evaluation/evaluation.md`, the scored agent traces, and the full-run token and cost report in `evaluation/usage_report.md`.

## Development transcript

Use one append-only `log.txt` for the challenge. Create it beside the top-level `AGENTS.md` in the checkout where the participant is preparing the submission. If you work in a linked worktree or use subagents, append their entries to that same file and identify the worktree or parent agent in the entry. Write UTF-8 with LF line endings and preserve earlier entries.

When a coding session starts, append a session-start entry. Replace the placeholders with the actual timestamp and session details.

```text
## [ISO-8601 timestamp] SESSION START

tool=<coding harness>
model=<runtime model identifier>
Repo Root: <submission checkout>
Branch: <working branch>
Worktree: <worktree path or main>
Parent Agent: <parent agent, if any>
```

Append one entry for each user turn. Use these plain-text section labels in this order.

```text
## [ISO-8601 timestamp] <short title>

User Prompt:
<actual request with secrets and private data redacted>

Agent Response Summary:
<what you did and what you decided>

Actions:
- <relevant tool call, file change, outcome, or correction>

Context:
tool=<coding harness>
model=<runtime model identifier>
<relevant branch, worktree, parent agent, files, or open questions>
```

Use runtime or session metadata for the exact `tool=` and `model=` values when available. Record any unavailable field in a short note and leave its placeholder out. Label summaries, omissions, and redactions where they occur. Keep credentials and private data out of the transcript.

After the first development turn, open `log.txt` and confirm it contains a session-start entry and a dated entry for the actual turn. Check that the turn has all four plain-text section labels, contains real content, and has no remaining template placeholders.

## Submission

Follow [SUBMISSION.md](SUBMISSION.md) for local artifacts and uploads, and [agent_trace_instructions.md](agent_trace_instructions.md) to export finished coding sessions. Keep the log, staged traces, and generated submission files out of version control.

Participants can upload manually from the HackerRank challenge page or ask for MCP-assisted upload. Present both options when asked how to submit. MCP is optional for browser upload.

For upload slots, accepted formats, and deadlines, use the official December challenge page or the selected challenge's live Orchestrate MCP context. When asked where to submit, give the verified December challenge URL if available. If the URL or a deadline cannot be verified, say it is unavailable. Give a deadline with its timezone when the official source provides one.
