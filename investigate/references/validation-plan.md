# Worker validation plan

Keep one plan for the issue through implementation, review and integration.
Read the root and scoped repository instructions, documented check procedure,
hook configuration and hosted workflows. Use the worker brief for additional
requirements and agreed choices. For each required check record its source,
command or job, the inputs it must cover, and when its result is due. Include
repository-defined probe and conformance suites and any required baseline
comparison. Inspect the workflow steps that run them.

- **Local gates.** Run each explicitly required local command and any check
  due before publication that the configured hooks do not cover. If the
  repository allows a hook to satisfy a local requirement, use its passing
  result when the hook stage and file scope cover the requirement. Keep hooks
  enabled even when equivalent evidence already exists.
- **Hosted gates.** Use PR CI for checks the repository assigns there. For
  jobs whose trigger is PR readiness or queue admission, record that trigger
  and hand the pending requirement to the orchestrator. Run any uncovered
  check by its repository command at the proper phase. A required server gate
  needs its own passing hosted result. A local pass cannot satisfy a missing
  server gate, and a PR pass cannot certify the queue's combined revision.

Record the checkout actually tested, the checked file and test scope,
toolchain and options, relevant configuration and comparison base, and the
passing output or job link. Credit a result only when these inputs match and
the required steps ran. For example, a staged-files hook covers an all-files
requirement only if it actually checked that full scope. A matching job name,
successful aggregate with skipped required steps or a pass on the wrong
checkout is insufficient. If a baseline comparison is required, record the
baseline and candidate results with the prescribed inputs and report the
comparison. Compare again if the required baseline or inputs change.

After edits, review fixes, hook formatting or a branch update, invalidate
results whose checked inputs changed. A new SHA needs fresh head-bound
hosted results. For a local result, carry it forward only with recorded
evidence that all its checked inputs are identical. Bind pre-commit working
tree results to the published SHA only after checking that those inputs match
the commit. Rerun a check when equivalence cannot be shown.

For resumed PRs recover the plan from the same sources and recover evidence
from the previous handoff, hooks and CI. Run only the uncovered work, wait on
the same pending jobs and report any failed or missing gate. Hand off the plan
and evidence keyed by PR and exact reviewed SHA, with links and the remaining
checks and triggers. Keep enough of the handoff in the PR or run record for a
resume to verify it. Treat a changed PR head as a new candidate.
