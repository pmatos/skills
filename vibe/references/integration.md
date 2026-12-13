# Repository merge procedure

## Identify the enforced gate

Read the target branch's effective rulesets or protections and the repository's
procedure for admission, conflicts and integration. Read the active queue
policy wherever the repository manages it. For policy or workflow files in the
repository, inspect the default branch's version. Establish who can admit a PR,
how to identify an attempt and which checks must pass on it. Verify the queue
enforces those checks on the combined revision it will land, including when
the base moves during an attempt.
If the repository enforces a queue, use that queue. If the
procedure or enforcement cannot be verified, leave the PR open. Follow the
repository's permissions. Keep its settings and protections in place and
use the ordinary admission or merge path without admin bypass.

Before acting on a candidate, verify its target, exact reviewed PR head, and
passing evidence from the shared validation plan for all gates due so far.
Recheck the live head immediately before any operation that could trigger
admission, including marking a draft ready. Where the repository runs CI on
the default tip, wait for that CI and pause integration on red. Apply the
repository's readiness rules and monitor checks triggered by readiness.
Credit them only when they pass for the right inputs. Except under a
self-admitting queue (below), reconcile any active integration attempt from
this run, including one started by a human or triggered automatically on
readiness, before choosing another candidate.

## Self-admitting queues

A queue is self-admitting when the default branch's configuration makes it
test every candidate on the combined revision it will land, with required
checks that fail closed (a missing or skipped check blocks the merge), and
makes it admit a PR as soon as the PR is marked ready. Verify this once per
run, at preflight, from the configuration on the default branch and its
rulesets. Then:

- The worker that wrote a PR marks it ready (`gh pr ready <PR>`) once the
  live head is the reviewed head and the PR's own pre-admission checks
  passed. It pushes nothing after that, so the readiness change admits
  exactly the reviewed head: that is the exclusive control of writes that
  the next section asks for. A PR that only a human may admit stays a
  draft and is recorded for that person.
- Many PRs may wait in the queue at once. Do not hold one back until
  another merges, and do not track the queue's attempts, base revisions or
  combined revisions: its enforced checks already gate the merge. Check a
  PR's state only on an event (merged, dequeued, failed, conflicting) or
  in a periodic sweep, and confirm `MERGED` with `gh pr view` afterwards.
- A conflict with the default branch or a queue failure returns the PR to
  a worker, which follows the repository's procedure for updating it
  (for example making it a draft again before pushing new code) and marks
  it ready again after review.

Hold or stage a PR through the repository's procedure before any worker or
branch update publishes a change that could trigger automatic admission.
Keep the hold until the new head is reviewed and its pre-admission gates
are ready. If the repository provides no authorized hold, keep changes local
and report the blocker.

## Enforced queues

- **Native GitHub queue.** Verify required checks are configured for
  `merge_group`. When authorized by the repository's rules, enqueue with
  `gh pr merge <PR> --match-head-commit <SHA>`. Follow the merge group
  that contains this reviewed head and its required checks.
- **External queue.** Verify the repository enforces the provider's queue
  and required checks on its combined revision. Follow the documented entry
  procedure, which may be automatic, explicit or restricted to a human.
  Follow the provider's attempt record and its associated check runs, using
  the documented integration ref, temporary PR or equivalent evidence.

Bind admission to the reviewed SHA when the provider supports it. For a
readiness change or another trigger without a SHA precondition, require a
repository-enforced review gate bound to the exact head that would enter the
queue, or verify exclusive control of writes to the candidate branch through
admission and merge. Park the PR if neither can be established.

If admission is human-only, record the PR, reviewed head and action needed,
and monitor for that person's action. Honor requirements for who can mark
the PR ready. Keep dependent work parked while the PR waits and continue
independent work. If the configuration or state leaves the required actor
unclear, treat admission as blocked until it is verified.

For either queue, tie each attempt to the exact reviewed PR head, the base
revision the queue selected, and the actual combined revision. Use the queue's
metadata and authoritative check results from the provider, CI or GitHub to
verify that all required integration checks ran and passed on that combined
revision. A check on the source PR or an attempt for a superseded head or base
cannot satisfy this gate. If the queue replaces an attempt, track the
replacement and verify its evidence.
If the head changes, stop advancing the candidate and return the new head for
review. An unexpected merge or a merge whose attempt cannot be verified goes
to the final audit as an unresolved verification gap.

While a queue tests candidates against the target base, update the source
branch only when the repository requires it, such as for an actual conflict
or a queue failure that calls for a branch update. Follow the prescribed
update method, validate the resulting head using the shared plan, and
reconfirm admission requirements before retrying. Wait for the queue result
and the required checks before counting the candidate as verified.

## Direct merges

When no queue is enforced, require **server-enforced strict up-to-date
required checks** applicable to this merge. Fetch the current default tip.
If it is outside the candidate's ancestry, update only this candidate using
the repository's prescribed method. Use `/rebase-pr` for a rebase. Review and
validate the updated head before running
`gh pr merge <PR> --<method> --match-head-commit <verified-SHA>`. If the base
moves again, refresh this candidate and park it after two stale-base retries.

For any branch update, review the new head. If the patch is demonstrably
equivalent to the reviewed patch, record that comparison and carry forward
the review evidence. If it changed or equivalence is unclear, run fresh
review and update the worker's handoff. Recheck head-bound gates and any
other affected inputs. Credit matching check results from the branch update
procedure in the existing validation plan.
