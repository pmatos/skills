---
name: pm-fix
description: This skill should be used when the user asks to "fix issue #N and review it", "investigate and review", "fix and review issue #N", or wants a GitHub issue taken to an open PR that has then been reviewed and fixed in one run. Also triggered by the /pm-fix command.
argument-hint: "[issue-number] [--worker] [--review-before-push] [--mark-ready]"
user-invocable: true
---

# Fix Issue

Take a GitHub issue to a reviewed PR. Invoke `/investigate`, `/pm-cr` and
`/cp` through the Skill tool when the steps below call for them.

## Steps

1. Use `/investigate`'s Phase 1 resolver and error handling to find issue N
   from the positional argument or current branch. Then look for an open PR
   of yours that closes it:

   ```bash
   gh pr list --author "@me" --state open --json number,closingIssuesReferences \
     --jq '.[] | select(any(.closingIssuesReferences[]; .number == N)) | .number'
   ```

   If there is one, check it out with `gh pr checkout <PR>` and use the
   published PR review path in step 2. In worker mode recover its validation
   plan and previous evidence from the repository instructions and handoff.
   For an issue with no open PR, run `/investigate N`, passing `--worker`
   if selected. A brief can select `--review-before-push` for unpublished
   work. Pass that flag to run local review before the first commit and
   push. If `/investigate` returns a reviewed PR, go to step 4. If it
   returns no PR, report why and stop.
2. Run `/pm-cr --fix --comment <PR>`, including for standalone resumes of
   existing PRs. In worker mode reuse a prior review only when its handoff
   establishes the same PR, current head and required depth and there is no
   outstanding review. Perform any repository-required additional review.
3. If review applied fixes, verify the resulting patch. In standalone mode
   re-run the project's tests and linters, then run `/cp` with a commit message
   that says the commit applies review fixes. In worker mode use the
   validation plan from `/investigate`. Refresh it if the fixes bring new
   repository instructions into scope. Recheck affected inputs and run
   uncovered checks due before publication. If the push could auto-admit
   the PR, confirm the orchestrator has held it using the repository's
   staging procedure before publishing any fixes. Apply `/investigate`'s
   branch, commit and push guards and keep the hooks enabled.
4. Confirm the PR head is the final reviewed commit. In standalone mode
   wait for checks to start, then run `gh pr checks <PR> --watch` with a
   long timeout, repeating until every check has finished. In worker mode
   use the shared plan to run or wait on uncovered checks due at this stage.
   Report a blocker if a required earlier gate lacks evidence and the
   repository's procedure cannot recover it. Hand off any gates that can
   start only after the orchestrator marks the PR ready or the queue admits
   it. Stay on the same in-progress checks across waits.
   Recheck the PR head before handing off results.
5. With `--mark-ready` (worker mode, when the brief says the repository's
   queue tests the combined revision and admits a PR once it is ready):
   once the live head is the reviewed head and the PR's own pre-admission
   checks passed, run `gh pr ready <PR>`, then push nothing more. Skip it for
   a PR that the repository lets only a human admit, and say so. Without the
   flag, leave readiness changes and queue admission to the orchestrator.
6. Report the PR URL, reviewed head, check results, review findings fixed
   or skipped, and whether the PR is now ready. For a worker, return the
   validation plan and its evidence or blocker.

A failed step stops the run. Report the step that failed and leave the branch
as it is. A failing check is a result to report in step 6.
