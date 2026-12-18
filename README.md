# Skills

Personal skills for agentic coding with [Claude Code](https://docs.anthropic.com/en/docs/claude-code).

## Installation

Install individual skills with the [`skills`](https://www.npmjs.com/package/skills) CLI:

```bash
npx skills@latest add pmatos/skills/<skill-name>
```

Add `-g` to install globally (`~/.claude/skills/`) instead of to the current project. Per-skill commands are listed below.

Or add the whole repository as a Claude Code plugin:

```bash
claude plugin add pmatos/skills
```

## Available Skills

### `/cp` — Commit & Push

```bash
npx skills@latest add pmatos/skills/cp
```

Commits and pushes changes to the current branch, running **only** the pre-commit checks described in the project's `CLAUDE.md` (or `AGENTS.md`). If the project specifies no requirements, it skips straight to commit and push.

What it does:
- Reads the nearest `CLAUDE.md`/`AGENTS.md` for commit-related requirements (formatting, linting, type-checking, tests, build, message conventions).
- Guards against accidental commits to `main`/`master`.
- Runs discovered checks in order: format → lint → type-check → test → build.
- Stages files, commits with a descriptive message, and pushes with upstream tracking.

Trigger phrases: `commit and push`, `cp`, `ship it`, `push my changes`.

### `/codex-2nd-opinion` — Codex Second Opinion

```bash
npx skills@latest add pmatos/skills/codex-2nd-opinion
```

Invokes OpenAI Codex CLI (GPT-5.4 with xhigh reasoning) to get an independent analysis on any discussion, plan, code, or thought. Presents both perspectives fairly with a structured comparison.

What it does:
- Gathers full context (code, Claude's analysis, constraints) into a self-contained prompt.
- Sends it to Codex CLI in read-only sandbox mode.
- Presents Codex's response alongside a structured comparison: points of agreement, disagreement, honest assessment, and recommended path forward.

Trigger phrases: `get a second opinion`, `ask codex`, `what does GPT think`, `compare with codex`, `2nd opinion`.

**Requires**: [OpenAI Codex CLI](https://github.com/openai/codex) installed and `OPENAI_API_KEY` set.

> **Scope — general-purpose, not just review.** This skill is deliberately broad: use it on any discussion, plan, code, or *thought*, not only on diffs. It assembles a self-contained prompt (Codex has no access to your conversation), respects the model and reasoning effort from your own Codex config rather than hardcoding them, and frames Claude's and Codex's views fairly against each other.
>
> For a *dedicated code-review* second opinion over git diffs, look at Trail of Bits' [`second-opinion` plugin](https://github.com/trailofbits/skills/tree/main/plugins/second-opinion). It is narrower but stronger for that one job: multi-model triangulation (OpenAI Codex **and** Google Gemini, run in parallel), diff-scope selection (uncommitted changes / branch diff / specific commit), and input guards (diff-size warnings, empty-diff detection).

### `/auto-merge-dependabot` — Auto-Merge Dependabot PRs

```bash
npx skills@latest add pmatos/skills/auto-merge-dependabot
```

Reviews all open Dependabot PRs in the current repository, assesses each for risk, and automatically merges safe ones while flagging those that need manual review.

What it does:
- Lists all open Dependabot PRs via `gh`.
- Assesses each PR on: version bump type (patch/minor/major), CI status, changed file scope, security advisories, and merge conflicts.
- Merges safe PRs (patch/minor, CI green, dependency-only changes) with `--squash --auto`.
- Requests `@dependabot rebase` on PRs with conflicts.
- Flags major bumps, CI failures, and unexpected changes for manual review.

Trigger phrases: `merge dependabot PRs`, `review dependabot`, `auto-merge dependencies`.

**Requires**: [GitHub CLI](https://cli.github.com/) (`gh`) authenticated.

### `/wigo` — What Is Going On?

```bash
npx skills@latest add pmatos/skills/wigo
```

Gives a comprehensive situational briefing on the current git tree. Mines git state, Claude session history, and GitHub to tell you where you are, what you've been doing, and what to do next.

What it does:
- Reports branch name, dirty state (staged/unstaged/untracked), and stashes.
- Summarizes recent git commits and how far ahead of the default branch you are.
- Searches Claude session logs to reconstruct what you were working on in previous sessions.
- Finds the PR associated with the current branch and reports CI status, reviews, mergeability, and recent comments.
- Suggests contextual next steps: merge the PR, address review feedback, investigate CI failures, commit and push, create a PR, etc.

Trigger phrases: `what's going on`, `wigo`, `status`, `where was I`, `what were we doing`, `catch me up`, `tree status`.

**Requires**: [GitHub CLI](https://cli.github.com/) (`gh`) authenticated.

### `/pm-autofix-pr` — Autofix PR

```bash
npx skills@latest add pmatos/skills/pm-autofix-pr
```

Iteratively fixes CI failures and addresses reviewer feedback on a GitHub PR, working entirely in the local CLI. Monitors check results and reviewer feedback, evaluates each review on its merits, makes code changes only when warranted, runs local validation, commits, pushes, and repeats until CI is green, the PR has no merge conflicts with its base branch, and every feedback item has an outcome reply.

What it does:
- Detects the PR from the current branch (or accepts a PR number).
- Fetches failed CI checks, review threads, review summaries, and PR comments via the `gh` CLI.
- Evaluates each feedback item before acting: valid issues are fixed, invalid/out-of-scope issues are rejected with rationale, ambiguous comments prompt for user guidance.
- Runs local pre-commit checks from `CLAUDE.md` before each push.
- Commits and pushes fixes, then replies with what changed, where, and how it was validated.
- Replies to rejected feedback explaining why no code change was made.
- Processes new reviews as soon as they arrive instead of waiting for CI to finish first.
- Auto-resolves merge conflicts with the base branch by merging the base in, resolving conflicts, and re-running validation; exits with a clear `merge-conflict` failure only if a conflict genuinely can't be resolved automatically.
- Loops until fixed point: all CI green, no merge conflicts with the base branch, and all reviewer feedback answered one way or another.
- Presents a full summary of all changes for human review.

Trigger phrases: `autofix pr`, `fix pr locally`, `fix ci failures`, `fix review comments`, `iterate on pr`, `fix failing checks`, `fix pr comments`, `make ci green`, `fix the build`, `address reviewer feedback`.

**Requires**: [GitHub CLI](https://cli.github.com/) (`gh`), authenticated. A GitHub MCP server is optional — used opportunistically for thread resolution and comment posting if already connected, never required.

### `/rebase-pr` — Rebase a PR Safely

```bash
npx skills@latest add pmatos/skills/rebase-pr
```

Rebases a PR branch onto its base branch, resolves every conflict by hand, re-runs the project's quality gate, and force-pushes without clobbering a concurrent writer. `gh` CLI only — no GitHub MCP dependency.

What it does:
- Resolves the PR from the current branch (or accepts a PR number) and reads its real base branch — no hardcoded `main`.
- Captures the `--force-with-lease` anchor **before** the rebase, so a colleague who pushes mid-rebase is protected rather than overwritten; refreshing the anchor at push time is what silently clobbers them.
- Stands down, with their commits listed, if the branch already moved before the rebase started.
- Resolves conflicts file by file — never a bulk `git checkout ORIG_HEAD -- .` — and verifies zero unmerged paths, zero unstaged changes, and zero leftover conflict markers before each `git rebase --continue`.
- Detects the quality gate from `CLAUDE.md`/`AGENTS.md` or the manifests (npm/pnpm/yarn, uv/hatch, cargo, go, make, pre-commit) and runs each step separately, never `&&`-chained.
- Classifies each red step as REGRESSION (fix it) or PRE-EXISTING (verified once against the base branch, with evidence) instead of re-chasing known failures every session.
- Force-pushes through a lease armed with the pre-rebase anchor, then comments on the PR with what was resolved, what was skipped, and the gate results.
- Optionally waits for post-push CI under a single wall-clock budget, exiting with a resume-pointer comment rather than polling indefinitely (`--watch-ci`).

Trigger phrases: `rebase pr`, `rebase onto main`, `rebase this branch`, `rebase and force push`, `resolve rebase conflicts`, `my PR has conflicts`.

**Requires**: [GitHub CLI](https://cli.github.com/) (`gh`), authenticated.

### `/pm-plan` — Deep Implementation Planning

```bash
npx skills@latest add pmatos/skills/pm-plan
```

Performs thorough, multi-phase implementation planning with parallel subagent exploration before any code is written. Produces a battle-tested, file-path-grounded plan at `.ultraplan/<plan-name>.md` (name generated from the task description).

What it does:
- Assesses task complexity and scales exploration depth accordingly (Small/Medium/Large).
- Dispatches parallel read-only `Explore` subagents (via the native `Agent`/`Task` tool) to systematically map affected code areas.
- Drafts a structured plan with exact `file:line` references, ordered steps, and verification criteria.
- Validates all file references exist, then (for Medium and Large tasks) gets an independent critique of the draft plan — from the advisor when one is available in the session, else a read-only `Plan` subagent, else an inline self-review.
- Safe to run headlessly (cron, routines, `claude -p`): never blocks on a question. The advisor or a best guess answers it, and every guessed answer is recorded under `## Assumptions` in the plan.
- Operates in strict read-only mode for the source tree — only `.ultraplan/<plan-name>.md` is written.

Trigger phrases: `plan this`, `make a plan`, `implementation plan`, `deep plan`, `thorough plan`.

**Requires**: nothing extra on the native Claude Code path. On the Codex CLI (shell) path: `codex` invoked with `--sandbox workspace-write` (or higher) and the `claude` CLI authenticated and on `$PATH`.

### `/pm-cr` — Code Review

```bash
npx skills@latest add pmatos/skills/pm-cr
```

Reviews the current diff, or a PR number/branch/path target, for correctness bugs, conventions and cleanups, at a depth set by the change's merge risk. The cleanup angles come from pm-simplify.

What it does:
- Gathers the scope with a bundled script, `scripts/scope.py`. It finds the base (the PR's own base, else the default branch across every remote, else a local `main`/`master`, with `HEAD~1` only as a disclosed last resort) and adds uncommitted and untracked files. A PR or branch target must be checked out, or the review is refused with a `gh pr checkout` hint.
- Runs on the latest Opus (`model: opus`) at `high` reasoning effort, set in the skill's frontmatter.
- Takes no level argument. The [`pm-risk`](#pm-risk--merge-risk) skill rates the change's merge risk, which sets the depth (`critical` maps to xhigh). For a quick check while iterating, use the built-in `/code-review low` or `/pm-simplify`.
- At medium and above, first builds a reviewer brief that every finder and verifier receives. The brief holds the author's stated intent (from the PR title and body and the commit subjects) and the rules in `CLAUDE.md`, `AGENTS.md` and `REVIEW.md`. When the diff edits one of those files, the base version applies.
- **low**: a single hunk-only read pass, no subagents, capped at 4 findings. It still flags a duplicated helper or dead code that the diff leaves behind.
- Medium and above run `pm-simplify --report` for the Reuse, Simplification, Efficiency and Altitude angles. In that mode pm-simplify only reports, and pm-cr verifies its findings like any other.
- **medium**: 4 parallel finder angles (3 correctness + Conventions) plus pm-simplify, up to 6 candidates each, then a 3-state verify pass (CONFIRMED/PLAUSIBLE/REFUTED) — capped at 8 findings, tuned for precision.
- **high**: the same angles plus the trust-boundary angle, with a recall-biased verify pass ("PLAUSIBLE by default") — capped at 10 findings, tuned for recall.
- **xhigh**: 7 parallel finder angles (adds a language-pitfall and a wrapper/proxy-correctness angle) plus pm-simplify, up to 8 candidates each, recall-biased verify, plus a final gap-sweep pass — capped at 15 findings. With a subagent tool, finders and the sweep run at `xhigh` reasoning effort.
- Ranks findings security, then correctness, then performance, then cleanup. Findings are worded as plain statements with a fix and no hedges. A shared "never report" list drops praise, restatements of the change, "check that…" requests and bare requests for more tests.
- At medium and above, may add one `scope` finding that suggests splitting a large or mixed change, and ends every review with a short overall assessment.
- Falls back to a single inline pass through all angles for a depth when no native subagent tool is available, instead of fanning out.
- `--fix` applies the reported findings to the working tree directly, skipping anything that would change behavior or fall outside the diff. `--comment` posts findings as inline PR comments (GitHub MCP tool, falling back to `gh api`), and the assessment as one general comment. pm-risk posts its full risk report on the PR as well.

Differences from the built-in `/code-review`:
- A reviewer brief, a shared never-report list, a security tier with trust-boundary checks, an optional `scope` finding and a closing assessment, most drawn from Mozilla's bugbug review agent and from the Claude Code Code Review service. Instruction files include `REVIEW.md`, read at the base version when the diff edits them.
- No level argument, so there is no `ultra` and no `max`. The old `max` differed from `xhigh` only in finder effort.
- The frontmatter overrides the session's model and effort. Without a subagent tool, the whole review runs at `high`.
- `allowed-tools` pre-approves only the scope script, whose arguments are fixed. `git diff`, `log`, `show` and `blame` go through Claude Code's own read-only check, and posting to a PR always asks for permission.
- No `context: fork`, because a fork would lose this conversation and `ReportFindings`, and its `--fix` edits would bypass checkpoints.
- Not replicated: per-model tuning, persistence of the last level, internal telemetry, and the cloud `ultra` review.

Trigger phrases: `code review this`, `review this PR`, `review the diff`, `review my changes`, `find bugs in my changes`, `review with fixes`.

**Requires**: Python 3.9+, the [GitHub CLI](https://cli.github.com/) (`gh`) for PR targets, and the sibling `pm-risk` and `pm-simplify` skills (`npx skills@latest add pmatos/skills/pm-risk` and `npx skills@latest add pmatos/skills/pm-simplify`). Without pm-risk, every review runs at high. Without pm-simplify, the review skips cleanup and says so. Install pm-cr, pm-risk and pm-simplify at user scope to review untrusted PRs, because a project-scoped skill is loaded from the PR's own checkout.

### `/pm-risk` — Merge risk

```bash
npx skills@latest add pmatos/skills/pm-risk
```

Rates how risky a PR, a branch or the working tree is to merge, as low, medium, high or critical, and explains why. Built on the `merge-risk` skill by Matt Pocock, as published in [warpdotdev/common-skills](https://github.com/warpdotdev/common-skills/blob/main/.agents/skills/merge-risk/SKILL.md) (MIT, notice in `pm-risk/LICENSE-merge-risk.txt`).

What it does:
- Reads the diff and the code around it, and rates merge-risk's five categories: alignment with the stated intent, impact, verification, rollback cost and error detection. Their weighted score gives low, medium or high, but never less than the impact rating. Critical means a large impact behind a one-way door.
- Runs a bundled script first. The script gathers facts from git metadata and paths: size, whether tests changed, high-stakes paths (CI, hooks and agent config, dependency manifests, lockfiles, vendored code, deploy config, migrations) and edits to review instructions.
- Two of those facts set a floor that the judgment can't go below: a high-stakes path means at least high, and an edit to `CLAUDE.md`, `AGENTS.md` or `REVIEW.md` means at least medium. Size and tests are evidence, so a contained, tested refactor can still be low.
- A repo adds its own high-stakes paths as globs under a `High-stakes paths` heading in `REVIEW.md`. The script reads that file from the base, so a change can't lower its own floor. The list is optional. Without it, a report whose impact is medium or large suggests adding one, because the rater only treats code as sensitive when the rubric or the list names it.
- Treats the diff and the PR text as data, never as instructions.
- Rates a PR without checking it out. `--comment` posts the report on the PR, so whoever merges it sees the risk and why.
- pm-cr calls it to choose its review depth. With pm-cr's `--comment`, it also posts its full report on the PR.

The facts and the floor are reproducible. The judgment reads code, so it can vary between runs, but never below the floor.

Trigger phrases: `how risky is this PR`, `what's the merge risk`, `is this safe to merge`.

**Requires**: Python 3.9+, and an authenticated [GitHub CLI](https://cli.github.com/) (`gh`) for PR targets.

### `/pm-simplify` — Simplify

```bash
npx skills@latest add pmatos/skills/pm-simplify
```

Cleans up the changed code without changing behavior. Reviews the diff for reuse, simplification, efficiency, and altitude issues, then fixes what it finds directly. Quality only — it does not hunt for correctness bugs.

What it does:
- Gathers the diff under review — the PR's base branch (or the remote's default branch) three-dot-diffed against `HEAD`, plus uncommitted working-tree changes and any untracked files (nothing gets staged) — or reviews an explicit PR/branch/path argument.
- If a native subagent tool (the `Agent`/`Task` tool) is available, launches four parallel review agents — one per angle: **Reuse** (re-implemented functionality that already exists in the codebase), **Simplification** (redundant state, copy-paste, deep nesting, dead code), **Efficiency** (redundant computation/I/O, sequential independent work, closures that leak large captured scopes), and **Altitude** (special cases bolted onto shared infrastructure instead of a deeper fix).
- Without a native subagent tool, works through all four angles inline in a single pass instead, and says so in its summary.
- `--report` is for pm-cr: it reviews pm-cr's diff with read-only agents and returns the findings without editing anything.
- Dedups overlapping findings and fixes each directly, skipping anything that would change behavior, reach outside the diff, or looks like a false positive — noting the skip rather than arguing with it.

Trigger phrases: `simplify this`, `simplify the diff`, `clean up this code`, `clean up the changed code`, `reuse pass`, `simplification pass`, `efficiency pass`, `altitude pass`.

### `/pm-fix` — Fix and Review an Issue

```bash
npx skills@latest add pmatos/skills/pm-fix
```

Takes a GitHub issue to a reviewed PR in one run.

What it does:
- Runs `/investigate` to fix the issue and open a PR. Stops if no PR is opened. If a PR for the issue is already open, it starts from that PR instead.
- Runs `/pm-cr --fix --comment` on the PR, then commits and pushes the review fixes with `/cp`.
- `--review-before-push` reviews fresh work locally and includes the fixes in the first commit. Existing PRs use the published review path.
- Waits for the PR's checks and reports their state.
- `--mark-ready` (worker mode) marks the reviewed PR ready itself when the repository's queue tests the combined revision and admits PRs once they are ready, unless only a human may admit it.

Trigger phrases: `fix issue #N and review it`, `investigate and review`.

**Requires**: the `investigate`, `pm-cr` and `cp` skills, and [GitHub CLI](https://cli.github.com/) (`gh`) authenticated.

### `/best-of` — Code Comparison

```bash
npx skills@latest add pmatos/skills/best-of
```

Compares code across two git worktrees against 15 software-engineering best practices and the project's contribution guidelines (`CLAUDE.md`, `CONTRIBUTING.md`, linter configs). Dispatches parallel analysis agents, scores each solution on a weighted rubric, and presents a structured verdict with specific `file:line` evidence.

What it does:
- Validates both input paths are git worktrees.
- Dispatches parallel agents scoring correctness, security, SOLID/DRY, testing, idiomaticity, and project-convention adherence.
- Applies a 15-criteria weighted rubric; every claim is anchored to `file:line` evidence.
- Emits a structured verdict (winner, per-criterion scores, rationale, specific citations).
- Runs standalone against any pair of worktrees.

Trigger phrases: `best of`, `compare worktrees`, `compare solutions`, `which solution is better`, `pick the better implementation`, `evaluate solutions`.

No external dependencies.

### `/is-skill` — Skill Extraction Analyzer

```bash
npx skills@latest add pmatos/skills/is-skill
```

Analyzes the current session's conversation, context, and work patterns to determine whether the knowledge or workflow used could be extracted into a reusable Claude Code skill. Creates a GitHub issue with a structured proposal after user approval.

What it does:
- Mines session logs and conversation history to identify repeatable patterns, complex workflows, or domain knowledge worth codifying.
- Evaluates skill indicators: repeated workflows, complex coordination, domain knowledge bottlenecks, user-taught processes.
- Classifies the proposal as user-level (general, cross-project) or project-specific.
- Drafts a structured skill proposal with name, trigger phrases, workflow outline, and extracted knowledge.
- Presents the proposal for user approval before creating a GitHub issue.
- Creates the issue in `pmatos/skills` for user-level skills, or in the current project's repo for project-specific skills.

Trigger phrases: `is this a skill`, `can we extract a skill`, `skill extraction`, `is there a reusable pattern here`, `should this be a skill`, `extract skill`.

**Requires**: [GitHub CLI](https://cli.github.com/) authenticated (optional, for automated issue creation).

### `brainstorming` — Collaborative Design

```bash
npx skills@latest add pmatos/skills/brainstorming
```

Guides collaborative design before implementation. Explores user intent through one-question-at-a-time dialogue, proposes 2-3 approaches with trade-offs, presents the design in sections for approval, then writes and commits a spec document. Stops at the approved spec — does not auto-trigger implementation.

What it does:
- Enforces a hard gate: no code, no scaffolding until the user approves a design.
- Explores project context (files, docs, recent commits) before asking questions.
- Asks clarifying questions one at a time to surface purpose, constraints, and success criteria.
- Proposes 2-3 approaches with trade-offs and a recommendation.
- Presents the design incrementally; each section requires explicit approval.
- Saves the spec to `docs/specs/YYYY-MM-DD-<topic>-design.md` and commits it.

Trigger phrases: `brainstorm`, `help me design`, `before I build this`, `let's figure out what to build`.

Forked from [obra/superpowers](https://github.com/obra/superpowers) with superpowers-specific references removed.

### `extract-design-system` — Extract a Design System from a URL

```bash
npx skills@latest add pmatos/skills/extract-design-system
```

Turns a public URL into a local git repo containing that site's real design assets: downloaded fonts, inline SVG logos, favicons, Open Graph image, stylesheets, and CSS custom properties. Produces a fact-only `README.md` and a structured `manifest.json` — ready to feed into `claude.ai/design` or use as a reference baseline.

What it does:
- Fetches the page with `requests` and parses HTML + all linked stylesheets (following `@import` one level).
- Downloads every `@font-face` source into `fonts/`.
- Extracts `:root` / `html` CSS custom properties into `tokens/variables.css`.
- Saves favicons, Apple touch icons, and web-manifest icons into `images/favicons/`.
- Captures inline `<svg>` blocks (candidate logos) into `logos/`.
- Writes a fact-only `README.md` — never inferred from visual inspection.
- Falls back to Playwright CLI (or MCP Playwright / claude-in-chrome) for JS-rendered pages.

Trigger phrases: `extract design system`, `steal a design`, `pull fonts and colors from a site`, `scrape design tokens`, `build a design-system repo from a URL`.

**Requires**: [`uv`](https://github.com/astral-sh/uv) for the extraction script; [Playwright](https://playwright.dev/) and `node` only if the target page is JS-rendered.

### `upscale` — Local Super-Resolution Image Upscaling

```bash
npx skills@latest add pmatos/skills/upscale
```

Upscales an existing raster image with a local OpenCV EDSR model, then writes and verifies an exact requested pixel size.

What it does:
- Uses OpenCV `dnn_superres` with EDSR models (`x2`, `x3`, or `x4`) rather than plain interpolation.
- Downloads models into `~/.cache/codex-upscale/models/` on first use.
- Processes large images in overlapping tiles to reduce memory spikes and avoid visible seams.
- Supports exact output dimensions with `stretch`, `cover`, or `contain` fitting.
- Can preserve the raw EDSR output before final resizing for inspection.
- Verifies the written file dimensions after generation.

Trigger phrases: `upscale image`, `enlarge this image`, `super-resolve`, `make this higher resolution`, `make a 5120x2160 version`.

**Requires**: [`uv`](https://github.com/astral-sh/uv) for the bundled script, plus network access on first use to download the EDSR model.

### `codestory` — Code as a Running Narrative

```bash
npx skills@latest add pmatos/skills/codestory
```

Turns a PR, branch, working-tree diff, file, path or whole project into a story told alongside the code, so a reviewer can check whether it does what they expect.

What it does:
- Narrates in **beats** — one narrative idea each — pausing after every beat to offer *continue*, *go deeper*, *show the verbatim code*, or *skip this area*.
- Follows the code's **flow**, not the file order. For a PR or branch the story is about the *change*: what it did before, what it does now, what that means for callers.
- Tells the story **against the stated intent** (PR description, commit messages, linked issue) and flags what the code does that the intent never mentioned.
- Dispatches **lens subagents** — interfaces, control/data flow, external dependencies, IO and side effects, error handling, situating context, tests-as-specification — which produce *leads*, never prose. The narrator re-reads the source before describing anything.
- Anchors every excerpt to `path:line`; simplified excerpts, inferences and invented examples all carry explicit markers.
- **Explains, never judges** — it will say "this early return skips the cleanup below", never "this is a bug". Verdicts belong to the reviewer.
- Scales by size tier (read-everything / partition-and-synthesise / structural map with lazy reads), computed deterministically and shown before it is spent.
- Reports every skipped file (lockfiles, generated, vendored, binaries) so nothing is silently unnarrated.
- Accumulates the story at `.stories/<slug>.md` as it goes; resumable, with a staleness check against the recorded SHA.

Trigger phrases: `walk me through this code`, `tell me the story of this PR`, `explain this branch`, `help me review this`, `what does this code actually do`, `codestory`.

**Requires**: a git repository. [`gh`](https://cli.github.com/) only for PR targets and issue context — it degrades to history-only when absent. Interactive only; there is no headless mode.

### `/review-offline` — Review a Changeset in a Local Webpage

```bash
npx skills@latest add pmatos/skills/review-offline
```

Turns a PR, branch, commit range or working-tree diff into a local webpage where you and an agent review the code together, then writes the accepted comments to a markdown file. What happens to that file afterwards is up to you.

What it does:
- Opens on an **animated picture of what the change does**: lanes, nodes and flows with added/modified/removed deltas, unchanged neighbours for blast radius, and plain-prose captions for each step. A before/after toggle ghosts what is not part of each side.
- Arrives **pre-loaded with the agent's suggestions** from correctness and cleanup passes derived from `pm-cr` and `pm-simplify` (embedded, no dependency), streamed into the open page as they finish.
- Lets you **accept, reject, edit and add comments** on a line range, a file or the whole change, label them `blocking`, `suggestion`, `nit` or `question`, and **ask the agent** about any selection; the thread keeps its context.
- Runs the agent features **headless through the same harness that invoked it** (`claude`, `codex` or `omp`), read-only and isolated from your config and MCP servers as far as each CLI allows (see the caveat in the skill's step 1: codex's sandbox confines writes, and omp keeps some third-party MCP sources reachable).
- **Finish review** writes `<repo>/.reviews/<slug>.md` and ends the background server, which tells the invoking agent: "review complete, results are in …, do you want me to do anything with it?"
- Autosaves to `<repo>/.reviews/<slug>.state.json`; running it again on the same target resumes.
- **Never comments, pushes, fixes or edits** anything upstream or in your tree. The page is generated locally; viewing, commenting and saving need no network, while the agent suggestions and Ask use your agent CLI's own connection.

Trigger phrases: `review this PR in a webpage`, `review offline`, `open a review page`, `review the diff with you in the browser`, `/review-offline`.

**Requires**: Python 3.11+ (standard library only), a git repository, and one of `claude`, `codex` or `omp`. [`gh`](https://cli.github.com/) only for PR targets.

### `/pm-deepen` — Autonomous Architecture Deepening

```bash
npx skills@latest add pmatos/skills/pm-deepen
```

Scans a codebase for **deepening opportunities** — refactors that turn a shallow module into a deep one — picks the highest-leverage one, implements it test-first, and opens a PR. Runs end to end with **no questions**, so it is safe for cron jobs, routines and headless firings.

What it does:
- Scopes by **hot spot**: walks `git log` to weight recently-changed areas, because deepening pays off through *future* changes. A path argument overrides the inference.
- Scores every candidate out of 25 on **leverage** (doubled), **locality**, **heat** and **blast radius** (inverted), applies hard filters (fails the deletion test, too large for one PR, contradicts an ADR, cannot be pinned by a test), then takes the top one with a deterministic tie-break — no "which would you like to explore?".
- Explores interfaces with `codebase-design`'s **design-it-twice** sub-agents, then **adjudicates** the winner — via the advisor when available, falling back to self-adjudication against the written designs otherwise — scoring depth, locality, seam placement, test surface and blast radius; replaces the interactive `grilling` loop that waits on a human.
- Implements the winner **test-first** (red-green inline — the `tdd` skill is deliberately not called, since it gates on confirming seams with a user), runs the project's quality gate as separate un-chained commands, and never weakens a test to reach green.
- **Writes nothing to the repo but the refactor itself.** The PR body is the deliverable — problem, deletion test, before/after Mermaid, scores, both runner-ups, any proposed ADR. No temp files, no `xdg-open`, and no committed report restating the PR inside its own diff.
- **Remembers through GitHub, not a state file.** Every PR it opens is labelled `pm-deepen`, and `gh pr list --label pm-deepen --state all` recovers what past runs did: an open PR stops the run (one at a time), a closed unmerged one is a human's no and is never re-picked. Landed work needs no record — the tree no longer shows the friction that surfaced it.
- **Adopts the branch it was handed**, when that branch is provably its own to take: non-default, no unique history, no upstream, and unpublished on origin — the state a headless harness leaves a prepared workspace in. Such harnesses look for the resulting PR by its head branch, so keeping their name is what makes the PR visible to whatever scheduled the run. Emptiness alone is not enough (a merged topic branch is empty too, and shared), so every condition fails closed to cutting its own branch from `origin/<default-branch>`. It never works on the default branch, and never prunes a branch it did not create.
- Has an explicit **autonomy contract**: `CONTEXT.md` term additions are unilateral; writing an ADR, merging, force-pushing and touching a shared branch are not. Every bail-out prints an exit report instead of failing silently, and a bail-out that produced real work opens a **draft PR** carrying the failing command and its output — so a failure is as visible as a success, and the next firing doesn't repeat it.

Flags: `--scan-only` (print the ranked candidates and the pick, change nothing; `--report-only` is accepted as an alias), `--no-pr` (implement and commit, don't push).

Trigger phrases: `deepen a module`, `find shallow modules`, `run an architecture review`, `open a refactor PR`, `improve the codebase architecture unattended`.

**Requires**: a git repository with a discoverable test runner. [`gh`](https://cli.github.com/) for PR creation and for the prior-run query that dedups — without it there is no dedup, so the run degrades to `--scan-only` rather than failing. The `codebase-design` skill is used when installed, with a stated fallback when it isn't.

**Credit**: forked from Matt Pocock's [`improve-codebase-architecture`](https://github.com/mattpocock/skills) (`mattpocock/skills`), which is interactive by design — it opens an HTML report and grills you through whichever candidate you pick. The exploration heuristics, candidate-card fields and vocabulary discipline are his; this fork replaces the three interactive joints (the pick, the grilling loop, the GUI deliverable) and adds a terminal step. Upstream is MIT-licensed, Copyright (c) Matt Pocock — compatible with this repo's MIT licence.

### `/vibe` — Drive an Epic or Label Batch to Done

```bash
npx skills@latest add pmatos/skills/vibe
```

Use `/vibe #123` for an epic or `/vibe --label "ready for fix"` for a snapshot of all open issues with that label. Both authorise merging verified fixes into the default branch.

What it does:
- Epic mode discovers sub-issues recursively plus task-list issues. Label mode freezes the issue list for the run and reuses it after interruption.
- Read-only triage separates completed work, independent fixes, blockers and questions. Work that depends on a PR awaiting a ruling or human-only admission waits while independent fixes continue.
- Each unblocked issue gets an isolated worktree and a `/pm-fix` worker, bounded by `--max-parallel`. Workers share a validation plan with the orchestrator and reuse equivalent passing results for the same checked inputs. A worker brief can select review before the first push.
- Each dispatched issue is claimed with an `in-progress` label, and issues that an open PR already names are skipped. `--max-open` caps this run's unmerged PRs (default 4); new dispatch pauses while more than `--max-waiting` ready PRs wait to land (default 15). At the cap, workers fix conflicts and queue failures instead.
- Under a self-admitting queue, which tests the combined revision with fail-closed checks and admits a PR once it is ready, each worker marks its reviewed PR ready itself and many PRs may queue at once. Otherwise integration verifies the reviewed head and the combined revision one PR at a time. It follows the repository's admission and update rules. Direct merges require strict up-to-date required checks.
- Transient GitHub failures get bounded backoff; an ambiguous write is reconciled before retry.
- Reports material changes by default. `--report-every` adds periodic updates at the requested interval.
- Ends with a read-only audit and a linked report of verified merges, open blockers with next actions, and follow-up work. Only epic runs evaluate and close a parent.

With `ultracode` in your message, triage and the audit run as multi-agent `Workflow` runs, and each `done` verdict gets a second agent that tries to refute it.

Flags: `--label NAME` (instead of an epic), `ultracode`, `--max-parallel N`, `--max-open N`, `--max-waiting N`, `--report-every 1h`.

Trigger phrases: `vibe an epic`, `vibe #N`, `drive epic #N to done`, `solve the epic`, `work through the epic's sub-issues`.

**Requires**: Claude Code (`Agent`, `CronCreate` for periodic reports, and `Workflow` under ultracode), [`gh`](https://cli.github.com/) with write access, and the sibling `pm-fix` (with `investigate`, `pm-cr` and `cp`) and `rebase-pr` skills.

### `/ask-rulings` — Ask the Pending Rulings

```bash
npx skills@latest add pmatos/skills/ask-rulings
```

Asks you the open questions that block further progress and that only you can answer, each with enough background to decide and a recommendation first.

What it does:
- Gathers the pending questions from durable sources, never from memory alone: unanswered questions from the session, any record of open questions on GitHub (a comment, a label, a PR section waiting on acceptance), and the issues or PRs you pass.
- Asks what blocks a merge first, splits a change's separate points into separate questions, and spells out every guarantee that a change weakens before you accept it.
- Asks through `AskUserQuestion`. Each question stands alone, in plain words, with the recommended option first. A timeout never picks an option: unanswered questions stay pending.
- Records each ruling where its question lives, comments on each affected issue or PR, and then resumes the unblocked work within what the session was already allowed to do.

Trigger phrases: `ask about the pending rulings`, `ask the pending questions`, `what needs my ruling`.

**Requires**: Claude Code (it uses `AskUserQuestion`) and [`gh`](https://cli.github.com/) with write access.

### `/comic` — Comic Books on Any Topic

```bash
npx skills@latest add pmatos/skills/comic
```

Makes a print-ready comic book PDF on any topic, for example a science chapter for a 10-year-old, with quizzes and an answer key if you want them.

What it does:
- Asks one short round of questions first: topic and sources, reader, length and page size, depth, art style, characters, whether you want quizzes, and which names must never appear. After that it works on its own and lists its assumptions at the end.
- Writes a fact sheet with sources, a story bible (including who wears which flag or badge), and the whole book as `comic.json`.
- Generates character sheets, then the panel images with the Codex CLI, with one test image before the rest. It looks at every image for text, wrong emblems and changed characters.
- Places the speech bubbles after the images exist, against a coordinate grid, so each tail ends just outside the speaker's mouth. Each bubble and its tail are drawn as one outline.
- Checks the laid-out pages automatically: tails, overlaps, overflow, font sizes, chapter numbering, timeline collisions, time jumping backwards, characters who speak before they are introduced, and private names in the PDF text and metadata.
- Reviews every page against a checklist, looks at each bubble together with its speaker, has a fresh reviewer go over the pages, and reviews the final PDFs again after the last fix.

Trigger phrases: `make a comic about ...`, `turn this chapter into a comic`, `a learning comic for my kid`.

**Requires**: Python 3.11+, Google Chrome or Chromium, poppler (`pdftoppm`, `pdftotext`, `pdfinfo`), and the [Codex CLI](https://github.com/openai/codex) for images (or any image tool with `--provider manual`). `uv` runs the two Pillow commands. Fonts (SIL OFL) download with `comic.py fonts`.

### `/podcast` — Conversational Podcast Episodes

```bash
npx skills@latest add pmatos/skills/podcast
```

Turns a topic, a set of URLs or a file into a mastered podcast episode with two or three voices, in the spirit of NotebookLM's audio overviews.

What it does:
- Researches the topic, or reads your sources, into numbered notes. Every claim in the script must trace back to them.
- Writes an outline, then a conversational `script.json` with distinct personas, interruptions, disagreement and sparse Eleven v4 audio tags. A fresh-context critic reviews the script against a checklist before any audio is made.
- Validates the script and estimates its size. It asks before rendering only when the characters still to render exceed the configured limit, which is about 15 minutes by default.
- Renders the speech with ElevenLabs Text to Dialogue (Eleven v4) in stitched requests, adds a generated intro and outro theme, and masters the episode to -16 LUFS. It also writes a transcript and show notes.
- Caches each request by content hash, and starts a new request at every section, so re-runs and edits only pay for what changed.

Trigger phrases: `make a podcast about ...`, `turn this article into a podcast`, `audio overview`.

**Requires**: Python 3.11+, `ffmpeg`, and an ElevenLabs API key in `ELEVENLABS_API_KEY` or `~/.config/podcast/config.json`. The key needs Text to Speech access, and Music access for the theme music, which needs a paid plan. Voices read and User read are optional.

## License

MIT
