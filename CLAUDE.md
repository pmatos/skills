# Skills

Personal skills for agentic coding with Claude Code.

## Checks

Run the lint gate before committing (also enforced in CI by
`.github/workflows/lint.yml`):

```bash
pre-commit run --all-files
```

It covers ruff (Python), shfmt + shellcheck (shell), markdownlint-cli2 (Markdown),
actionlint + zizmor (workflows), and the SKILL.md frontmatter validator. Install
the git hook once with `pre-commit install`.

## Pull requests

**The PR title must be a Conventional Commit**, enforced by
`.github/workflows/lint-pr-title.yml`. This is a *separate* check from the
commit-message hook, and it reads the PR title only — a valid commit message
does not imply a valid PR title, so a title typed by hand at `gh pr create`
time is the usual thing that fails.

A skill name is a **scope**, not a type. The type prefix is mandatory:

```text
feat(pm-deepen): adopt the branch the caller prepared     # correct
pm-deepen: adopt the branch the caller prepared           # fails: no type
```

Allowed types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`,
`build`, `ci`, `chore`, `revert`. Fix a rejected title in place with
`gh pr edit <n> --title "..."` — the check re-runs on edit, no push needed.

## cp

Slash command `/cp` that commits and pushes changes to the current branch, running only the pre-commit checks described in the project's CLAUDE.md (or AGENTS.md) — nothing more, nothing less.

## codex-2nd-opinion

Slash command `/codex-2nd-opinion` that invokes OpenAI Codex CLI (GPT-5.4) to get an independent second opinion on any discussion, plan, or code. Presents both Claude's and Codex's perspectives with a structured, fair comparison.

## auto-merge-dependabot

Slash command `/auto-merge-dependabot` that reviews all open Dependabot PRs in the current repository, assesses each for risk (version bump type, CI status, file scope), and automatically merges safe ones while flagging those that need manual review.

## brainstorming

Skill that guides collaborative design before implementation. Explores user intent through one-at-a-time questions, proposes 2-3 approaches with trade-offs, presents the design incrementally for approval, then writes and commits a spec document. Stops at the approved spec — does not auto-trigger implementation. Forked from [obra/superpowers](https://github.com/obra/superpowers) brainstorming skill with all references to other superpowers skills removed.

## wigo

Slash command `/wigo` (What Is Going On?) that gives a comprehensive situational briefing on the current git tree: branch state, dirty files, recent session history, associated PR status (CI, reviews, mergeability), and suggests actionable next steps.

## pm-autofix-pr

Slash command `/pm-autofix-pr` that iteratively fixes CI failures and addresses reviewer feedback on a GitHub PR from the local CLI. Fetches CI and review state, evaluates each feedback item on its merits, fixes valid issues, replies with no-change rationale for invalid or out-of-scope feedback, auto-resolves merge conflicts with the base branch, runs local pre-commit checks, commits, pushes, and loops until CI is green, the PR has no merge conflicts, and all feedback has an outcome reply.

## rebase-pr

Slash command `/rebase-pr` that rebases a PR branch onto its base branch, resolves conflicts file by file, re-runs the project's detected quality gate, and force-pushes through a `--force-with-lease` armed with an anchor captured *before* the rebase — so a concurrent writer is protected instead of clobbered. `gh` CLI only. Bundles `scripts/capture-lease.sh` (anchor capture plus ahead/behind/diverged classification) and `scripts/safe-force-push.sh` (re-inspect, stand down, or push).

## pm-plan

Skill `/pm-plan` that performs deep, multi-phase implementation planning before writing any code. Dispatches parallel `Explore` subagents (via the native `Agent`/`Task` tool) for codebase exploration, plus a one-shot Haiku call for plan-name generation. Small tasks (which include trivial ones) skip subagents and adversarial review; Medium and Large tasks get an adversarial review from the advisor, else a read-only `Plan` subagent. Safe to run headlessly: it never blocks on a question, recording guesses under `## Assumptions`. Produces a structured plan at `.ultraplan/<plan-name>.md`.

## pm-cr

Slash command `/pm-cr` that reviews the current diff, or a PR/branch/path target, for correctness bugs, conventions and cleanups. It takes no level argument: the sibling `pm-risk` skill rates the change's merge risk, which sets the starting depth (low/medium/high, with `critical` mapped to xhigh); without pm-risk it starts at high. Applicable repository instructions can require a deeper review. Low is one cheap hunk-only pass. Medium and above fan out across up to 7 parallel finder angles plus `pm-simplify --report`, which supplies the cleanup angles without editing, and verifies each candidate (3-state at medium, recall-biased above it). xhigh adds a gap-sweep pass. Runs on the latest Opus at `high` reasoning effort via frontmatter. From medium up, every finder gets a reviewer brief (the author's stated intent plus `CLAUDE.md`/`AGENTS.md`/`REVIEW.md` rules, read from the base when the diff edits them). Findings are ranked security > correctness > performance > cleanup and filtered through a shared never-report list. A review can add one `scope` finding that suggests a split, and it ends with a short assessment. `--fix` applies the findings directly, `--comment` posts them as inline PR comments, plus the assessment as one general comment, and pm-risk posts its risk report on the PR. `scripts/scope.py` resolves the base and the scope. Mechanics live in `references/angles.md`, `references/review-depth.md`, and `references/flags.md` (read only when a flag is passed). Run the scope script's tests with `uv run --with pytest pytest pm-cr/tests`.

## pm-risk

Slash command `/pm-risk` that rates how risky a PR, branch or working tree is to merge (low/medium/high/critical) and explains why. Built on the `merge-risk` skill (Matt Pocock, via warpdotdev/common-skills, MIT): the model reads the diff and surrounding code and rates five weighted categories (alignment, impact, verification, rollback cost, error detection); critical means Impact and Rollback cost are both at their worst. `scripts/score_risk.py` first gathers deterministic facts (size, test changes, high-stakes paths including globs under a `High-stakes paths` heading in the base's `REVIEW.md`, instruction-file edits), and two of them set a floor the judgment cannot go below: a high-stakes path means at least high, an instruction-file edit at least medium. A PR is rated without checking it out, and `--comment` posts the report on the PR. pm-cr calls it to choose its review depth, and with pm-cr's `--comment` it posts its report on the PR. Facts and floor live in `references/rules.md`. Run its tests with `uv run --with pytest pytest pm-risk/tests`.

## pm-simplify

Slash command `/pm-simplify` that cleans up the changed code without changing behavior. Reviews the diff for reuse, simplification, efficiency, and altitude issues via four parallel review agents (falling back to a single inline pass when no native subagent tool is available), then fixes what it finds directly. Quality only — does not hunt for correctness bugs. With `--report`, used by pm-cr, it reviews the caller's diff with read-only agents and returns the findings instead of fixing them. The diff-gathering rules live in `references/scope.md`, which only standalone runs read.

## pm-fix

Slash command `/pm-fix` that takes a GitHub issue to a reviewed PR. It runs `/investigate` or resumes from an open PR. The standalone PR path runs `/pm-cr --fix --comment`, commits and pushes review fixes with `/cp`, and waits for CI. A worker brief can select `--review-before-push` to include review fixes in the first commit for fresh work. With `--mark-ready`, a worker marks its own reviewed PR ready for a self-admitting queue. Workers carry one repository validation plan into the orchestrator handoff. pm-cr runs pm-simplify's cleanup angles itself.

## best-of

Slash command `/best-of` that compares code across two git worktrees against 15 software engineering best practices (correctness, security, SOLID, DRY, testing, etc.) and project contribution guidelines (CLAUDE.md, CONTRIBUTING.md, linter configs). Dispatches parallel analysis agents, scores each solution on a weighted rubric, and presents a structured verdict with specific file:line evidence.

## is-skill

Slash command `/is-skill` that analyzes the current session's conversation, context, and work patterns to determine whether the knowledge or workflow used could be extracted into a reusable Claude Code skill. Classifies proposals as user-level (cross-project, issue filed in `pmatos/skills`) or project-specific (issue filed in the current project's repo), then creates a GitHub issue with a structured skill proposal after user approval.

## upscale

Skill that upscales raster images with a local OpenCV EDSR super-resolution model, writes an exact requested pixel size, and verifies the final dimensions.

## codestory

Slash command `/codestory` that turns a PR, branch, working-tree diff, file, path or whole project into a flow-ordered story told beat by beat, pausing after each beat so the reader can ask for more detail or move on. Built for code review: it explains so the human can judge and never issues verdicts itself. Lens subagents (interfaces, control flow, dependencies, IO, error handling, situating context, tests-as-spec) gather leads only — the narrator re-reads the source before every beat, and every excerpt carries a `path:line` anchor. Fan-out shape follows a size tier computed by `scripts/resolve-target.sh`. The story accumulates at `.stories/<slug>.md` and is resumable.

## pm-deepen

Slash command `/pm-deepen` that runs an architecture review end to end with **no questions**, so it is safe for cron jobs, routines and headless firings. Scans for deepening opportunities (shallow modules whose interface is nearly as complex as their implementation), scores each on leverage (doubled), locality, heat and inverted blast radius, auto-picks the top one, explores interfaces via `codebase-design`'s design-it-twice sub-agents, adjudicates the winner — via the advisor when one is available, falling back to self-adjudication against the written designs otherwise — instead of the interactive `grilling` loop, implements it test-first, and opens a PR. It adopts the branch it was started on when that branch is provably its own to take (non-default, no unique history, no upstream, unpublished) — the state a headless harness leaves a prepared workspace in, and what keeps the PR discoverable by its head branch — otherwise cutting its own from `origin/<default-branch>`. It writes nothing to the repo but the refactor itself: the PR body is the deliverable (problem, before/after Mermaid, scores, both runner-ups, any proposed ADR), and memory lives in GitHub — every PR is labelled `pm-deepen`, so `gh pr list --label pm-deepen --state all` tells the next run what was landed, declined, or bailed on. A bail-out that produced work opens a draft PR rather than vanishing. Forked from Matt Pocock's [`improve-codebase-architecture`](https://github.com/mattpocock/skills), which is interactive by design; the exploration heuristics, candidate-card fields and vocabulary discipline are his.

## pm-triage

Slash command `/pm-triage` that runs a per-project decision session over open GitHub issues labeled `needs-triage`, `human-needed`, or `sym:human-needed`. Parallel read-only sub-agents analyze each issue first — resolved by a merged PR, superseded, or still genuinely needing a call — and only genuine calls reach the user, one at a time via `AskUserQuestion`, with an explicit stop-for-today option on every question. Each decision is written straight back to GitHub as an issue comment plus a label removal, so the label itself is the queue and a later run naturally resumes wherever the last one stopped — no local state file.

## review-offline

Slash command `/review-offline` that turns a changeset (PR, branch, range, `HEAD`, path or working tree) into a local webpage where the user and an agent review the code together. The page opens on an animated architecture and data-flow picture (rebuilt from `show-me` and `pr-lens`, with no dependency on either), arrives pre-loaded with correctness and cleanup suggestions (embedded angles derived from `pm-cr` and `pm-simplify`), and lets the user accept, edit and add comments or ask the agent. **Finish review** writes `.reviews/<slug>.md` and the background server's exit tells the invoking agent. The agent features run headless through the invoking harness (`claude`, `codex` or `omp`), read-only and config-isolated. It never posts, comments, pushes or edits. Python stdlib only; Preact + htm are vendored with no build step. Run its tests with `uv run --with pytest pytest review-offline/tests`.

## vibe

Slash command `/vibe` that drives an epic or a snapshot of open issues selected by `--label NAME`. It triages read-only, claims each issue it dispatches and skips issues another PR already names, and runs `/pm-fix` in parallel isolated worktrees, capped by `--max-open` unmerged PRs per run and paused while more than `--max-waiting` ready PRs wait. Under a self-admitting queue (one that tests the combined revision with fail-closed checks and admits a PR once it is ready) each worker marks its own reviewed PR ready and many PRs may queue at once; other gates integrate reviewed heads one at a time. It requires an enforced native or external queue with verified integration checks, or strict up-to-date required checks for direct merges. It honors human-only admission, holds dependent work, and reconciles ambiguous GitHub writes before retrying. Reports follow material events by default. Only epic mode evaluates parent gates. With `ultracode`, triage and the audit run as `Workflow` runs.

## podcast

Skill `/podcast` that makes a conversational podcast episode with two or three voices from a topic, URLs or files. The agent writes the brief, research notes with numbered sources, an outline and `script.json`, using the writing rules in `references/craft.md`. A fresh-context critic then reviews the script. `scripts/podcast.py` is standard library only and uses ffmpeg. It validates the script and estimates its cost, then renders it with ElevenLabs Text to Dialogue (Eleven v4), in requests of at most 1,800 characters joined by request stitching. It adds an ElevenLabs Music theme, which is dropped cleanly if music generation fails, and masters the episode to -16 LUFS. Renders are cached by content hash, independent of position, and every section starts a new request, so a failed or edited run only renders the requests whose content changed. `check` reports the characters still to render. The skill asks before rendering only when the characters still to render exceed `auto_render_max_chars`. The key comes from `ELEVENLABS_API_KEY` or `~/.config/podcast/config.json`. Run its tests with `uv run --with pytest pytest podcast/tests`.

## ask-rulings

Slash command `/ask-rulings` that asks the human the open questions that block further progress and that only they may answer. It gathers them from durable sources (the session, records of open questions tied to the current work, and passed issues or PRs), asks merge blockers first through `AskUserQuestion` with standalone background and its own recommendation first, and never picks an option on a timeout. Each ruling is recorded, dated, where its question lives, and the work resumes within the session's existing permissions. No subagents or `Workflow`.

## comic

Skill `/comic` that makes a print-ready comic book PDF on any topic, with an optional generated answer key. One intake round through `AskUserQuestion` settles topic and sources, reader, length and page size, depth, art style, characters, privacy and whether quizzes are wanted; after that it asks nothing and records guesses as assumptions. It writes `facts.md`, a story bible with an emblem table, and `comic.json`, generates character sheets and then panels with the Codex CLI in its `workspace-write` sandbox (one test image before fan-out), letters the bubbles against a debug grid, and renders with headless Chrome. `scripts/comic.py` (standard library; Pillow only for `sheets` and `cutout`) draws each bubble and its tail as one SVG outline, numbers chapters and totals quiz points itself, lays out timelines without collisions, and `check` exits non-zero on tails that sit inside, stop short, cross text or leave their panel, on overlaps, overflow, small fonts, missing fonts or images, forbidden strings in the PDF text or metadata, and a missing PDF title; it also warns on chronology back-steps, characters who speak before they are introduced and reading-order breaks. The review step is mandatory: wide bubble-plus-speaker contact sheets, a page-by-page checklist (story, facts, drawings and emblems, lettering, numbering, quizzes, privacy), a fresh-context reviewer subagent, and a final pass on the shipped PDFs. Run its tests with `uv run --with pytest pytest comic/tests`.
