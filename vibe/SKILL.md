---
name: vibe
description: >-
  Drive an epic or a batch of open issues with a given label to completion: triage, run /pm-fix in isolated worktrees, and land the reviewed PRs through the repository's queue. Use for "vibe an epic", "vibe #N", "fix every issue labelled X", or /vibe. For a single non-epic issue use pm-fix.
argument-hint: "[epic-number|#N|url|--label NAME] [ultracode] [--max-parallel N] [--max-open N] [--max-waiting N] [--report-every 1h]"
user-invocable: true
---

# vibe — Drive an Epic or Label Batch to Done

Fix independent issues in parallel and land them as fast as the repository's
queue allows. Invoking `/vibe` authorises merging verified PRs; state the
repository, target branch and selected scope before dispatch.

Landing, not writing, is the bottleneck. A PR that waits goes stale and
conflicts with the default branch, and each conflict costs another fix and
review. So keep few PRs open, get each one into the queue as soon as its
review is done, and fix conflicts before starting new work.

## Arguments

- `<epic>`: an issue number, `#N`, `owner/repo#N` or a URL.
- `--label NAME`: select issues by one exact label instead of by epic. Reject
  both selectors together. Example: `/vibe --label "ready for fix" --max-parallel 3`.
- `ultracode`: run triage and the close-out audit as `Workflow` runs (below).
- `--max-parallel N`: the most fix agents at once. The default is the smaller of
  8 and half the cores (`nproc`).
- `--max-open N`: the most PRs of this run that may be open and unmerged at
  once (default 4). At the limit, dispatch no new issue; spend workers on
  this run's conflicts and queue failures instead.
- `--max-waiting N`: pause new dispatch while more than N ready PRs, from
  any author, wait to land on the default branch (default 15).
- `--report-every D`: opt in to periodic status reports at an interval such
  as `30m` or `1h`. Omit it or use `0` for material events only.

## Ultracode

Treat ultracode as on only if the user's own text contains `ultracode`, or a
system reminder says it is on. This skill's text does not count. When it is on,
load `workflow-authoring` and run triage and the close-out audit with the
`Workflow` tool. When it is off, say so in one line and run the same agents with
the `Agent` tool. Fix agents and merges always use `Agent` and the orchestrator:
they wait on CI and react to it, which a Workflow script cannot do.

## Steps

1. **Preflight.** Run `gh auth status` and confirm that you can push. Read the
   repo's allowed merge methods and prefer squash:

   ```bash
   gh api repos/{owner}/{repo} \
     --jq '{default_branch,allow_squash_merge,allow_merge_commit,allow_rebase_merge}'
   ```

   The working tree must be clean. Identify the repository's admission and
   integration gates using [the merge procedure](references/integration.md),
   once, and decide whether its queue is **self-admitting**: it tests the
   combined revision with fail-closed required checks and admits a PR
   when it is marked ready (for example Mergify with auto-queueing, or a
   native queue with auto-merge). Record which PRs only a human may admit.
   Start a status schedule only if requested.
2. **Select the issues.** For `--label`, paginate open issues (not PRs):

   ```bash
   gh api --method GET --paginate repos/{owner}/{repo}/issues -f state=open \
     -f labels="$label" -F per_page=100 | jq -s --arg label "$label" \
     '[.[][] | select(has("pull_request") | not) | select(any(.labels[]; .name == $label)) | .number] | unique'
   ```

   Use `pipefail`; never dispatch a partial result. Save the complete list
   before dispatch under `$(git rev-parse --git-common-dir)/vibe/`, keyed by a
   hash of repository and label. Write atomically and reuse the unfinished
   batch on resume; don't admit newly labelled issues mid-run. An empty list is
   a successful no-op. Label mode has no parent to audit, comment on or close.

   For an epic, find its children as follows. With neither selector, use the open issue
   labelled `epic`. If there are several, ask which one. The children are the
   epic's sub-issues, including sub-issues of sub-issues, plus the issues in its
   task list:

   ```bash
   gh api repos/{owner}/{repo}/issues/<E>/sub_issues --paginate \
     --jq '.[] | {number,title,state,sub_issues_summary}'
   ```

   In epic mode read the epic body for its gate criteria. In both modes an
   issue is unblocked when every issue that blocks it is closed
   (`gh api repos/{owner}/{repo}/issues/<N>/dependencies/blocked_by`).
3. **Triage every selected open issue, read-only.** Use one agent per group of up to
   about eight related children. For each child, the agent reads the issue and
   its comments, tests the claim against the current default branch, and
   returns `done`, `partial`, `open` or `needs-ruling`, with evidence and the
   remaining work. Triage agents never comment, close or change code.
   - Under ultracode, pipe each `done` verdict to a second read-only agent that
     tries to refute it. Without ultracode, check the evidence yourself.
   - Close each `done` child that holds up, with the evidence in a comment.
   - Record the exact question for each `needs-ruling` issue and park it;
     continue independent work without waiting for an answer.
   - `open` and `partial` children go to the fix queue, with the remaining work.
4. **Dispatch independent workers**, up to `--max-parallel` at once. Recheck
   blockers before launch. If two fixes change the same contract, start the
   second after the first lands. Apply that ordering to work that depends on
   a PR awaiting a ruling or human-only admission, and to changes to the
   shared contracts that PR relies on. Record the blocking PR and what must
   land or be resolved. Recheck the blocker before dispatch and integration,
   and continue independent work. Skip closed issues and never launch two
   workers for one issue. On resume, reconcile merged and already queued PRs
   first, including their reviewed heads and integration evidence.
   - Look for the issue's existing closing PR and inspect `git worktree list
     --porcelain`. Reuse its clean, idle worktree or attach its existing
     branch to a fresh one. Resume a clean, identifiable prior vibe branch
     even if no PR was opened. Park ambiguous ownership, another author's PR,
     dirty worktrees or divergent local work; never reset or force checkout.
     Before dispatching work on an existing PR, confirm that edits can be
     published without triggering admission using the repository's merge
     procedure.
   - **Respect the work-in-progress limit.** Before each dispatch count this
     run's open, unmerged PRs; at `--max-open`, dispatch only conflict fixes
     and queue-failure fixes. Also pause new dispatch while more than
     `--max-waiting` ready PRs wait to land on the default branch.
   - **Claim before you start.** Skip an issue that carries the
     `in-progress` label or another claim label that the repository's
     instructions name, or that any open PR names, by a closing keyword or
     `Part of #N` in its body or by `N` as a component of its branch name
     (`issue-N`, `.../N-...`),
     unless that PR or branch is this run's to resume. When you dispatch,
     add `in-progress` to the issue (create the label if missing) and take
     off any ready-for-agent label the repository's instructions name, so
     other agents that pick up such issues skip it. When the issue's PR
     merges, take `in-progress` off; when the run parks the issue without a
     PR, also put the ready-for-agent label back.
   - For new work only, fetch `origin` and use `git worktree add -b issue-<N>
     .claude/worktrees/vibe-<N> origin/<default>`. Record created paths for cleanup.
   - Give the worker the issue, triage evidence, worktree and repository gate
     procedure. Run `/pm-fix N --worker`. If the brief selects review before
     the first push, also pass `--review-before-push`. Require the normal
     risk-based review and any deeper review the repository requires.
     Collect the PR, exact reviewed SHA and shared validation plan with
     results, check links and remaining gates, or the blocker. With a
     self-admitting queue, tell the worker to mark its own PR ready
     (`/pm-fix --mark-ready`) unless only a human may admit it; otherwise
     the worker leaves readiness to the orchestrator. Either way the worker
     stops pushing after handoff.
5. **Integrate.** Follow the repository's
   [merge procedure](references/integration.md).
   - **Self-admitting queue:** do not serialise. Any number of this run's
     PRs may sit in the queue at once; the queue orders them and tests each
     on the combined revision. React to events instead of polling: a PR that
     merged (confirm `MERGED` via `gh pr view` and issue closure via `gh issue
     view`, then release newly unblocked work), a PR that the queue dropped
     or that failed there (return it to a worker), and a PR that conflicts
     with the default branch (dispatch a worker to resolve it under the
     repository's procedure before any new issue).
   - **Any other gate** (human-only admission, a queue the orchestrator
     admits by hand, direct merges): integrate one PR at a time. Verify the
     reviewed PR head and the required checks for the actual integration
     candidate, and confirm `MERGED` and issue closure as above.

   A still-open issue goes to audit. A failed candidate stays open and
   independent candidates can proceed on a green base.
6. **Close out** when no runnable work remains. Run a read-only audit agent
   that, for each selected issue, finds the merged PRs and states which issue
   criteria (and in epic mode, which epic gates) are met, with evidence. It recommends
   close, more work, or keep open, and drafts a closing comment for each close.
   Close the children that it shows are done. A child that misses a criterion
   closes only under a decision rule the user stated, such as "close it if it
   cannot be done without a regression". In epic mode, close the epic only
   when all children are closed and its gates are met; otherwise post its gaps.
   Report **merged and verified**, **still open** (failing check, dependency or
   ruling, with the next action), and **follow-up work**, linking issues, PRs
   and evidence. List uncovered work rather than claiming it shipped.
   Stop any status schedule. Remove only clean worktrees created for completed work;
   preserve blocked work and its branch. Retire the label snapshot after the
   final report; an interrupted run keeps its snapshot.

## GitHub failures

For transient 5xx responses or transport timeouts, allow at most three retries
per operation with exponential backoff (2, 4, 8 seconds) plus jitter. Honor a longer
`Retry-After` or rate-limit reset and pause new dispatch during throttling.
After an ambiguous write, **read before retrying**: check the PR's queue or
merge state, issue closure, existing PR or matching comment as appropriate.
Retry only if the write demonstrably did not take effect and its original
preconditions still hold. If uncertain or out of retries, preserve the work
and report the operation and next check. Do not retry failed tests, denied
permissions or branch protection as network errors. Apply this policy to
workers as well as the orchestrator.

## Status reports

Report material changes such as a PR entering the queue, a merge, a gate
failure, a newly blocked or unblocked issue, or a ruling the user needs to
make. Report each transition once using verified worker, GitHub or CI state.
When nothing has changed, keep waiting on the same workers and jobs. If a
wait times out, continue observing that work without launching it again.

With an explicit nonzero `--report-every`, also create a `CronCreate` job at
an off-minute (never :00 or :30) for that interval. Keep reports under 150
words and start no work from the job. The job fires only while the session is
idle, lasts only as long as the session, and expires after seven days. Give
the user the next run time and recreate the job before it expires.

## Rules

- Never write a closing keyword (close, fix, resolve) next to the epic's
  number, even negated: GitHub would close the epic when that PR merges.
- Never change a test threshold, skip list, baseline or snapshot, or take a
  release step, to get a PR green. Ask the user.
- An agent's report is a claim. Check merges and closures with `git` and `gh`
  before relaying them.
- Never leave a reviewed PR as a draft only because the orchestrator is busy.
  If this session stops, the PRs it reviewed must already be ready or
  recorded as waiting for a human.
