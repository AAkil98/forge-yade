# 0030. CI doesn't simulate when only documents change

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-26
- **Changes:** QUAL-5's table, QUAL-8, QUAL-12 and §10.5 of the project spec,
  which it overrides until that spec is updated; decision 0001, on when a pull
  request may be approved (ROAD-3)

## Context

QUAL-5 and QUAL-8 ask for the full tier on every push, and QUAL-12 before every
merge. It takes 8 to 13 minutes, and more than half of that is one test, which
simulates a reference study again (decision 0024).

Much of the work is on documents: all of `m2/specs` was, over sixteen
pushes. The tests that run YADE read no document, so those pushes simulated the
same thing each time. The project lead asked on 2026-12-26 for a way to spend
less time on CI.

## Decision

1. **A branch that differs from `main` only in documents gets the quick tier in
   CI.** That's every check and test but those that run YADE. Documents are the
   files in `docs/`, and the Markdown files at the top of the repo.
2. **Everything else gets the full tier:** any other file, `main` itself, tags,
   pull requests from forks, runs started by hand, and whenever the comparison
   with `main` fails.
3. **The whole branch counts, not its last push.** So a branch that changed code
   gets the full tier until it's merged.
4. **`tools/ci-tests.sh` makes the choice,** and has tests of its own. Both of
   `main`'s required checks still run and still have to pass, on both
   architectures.
5. **The project lead may approve a pull request before CI ends,** and GitHub
   then merges it once the checks pass (auto-merge, turned on in the repo's
   settings on 2026-12-26). It never merges on a failure.

## Alternatives considered

- **Path filters in the workflow:** the usual way. But GitHub then doesn't run
  the checks that `main` requires, and the pull request waits for them forever.
- **A separate job for the regression test:** it would save about 2 minutes on
  changes to code, and changes the checks that `main` requires. It's worth it
  once there's a second regression study.
- **Leaving out the YADE tests whenever no file they use has changed:** it would
  cover more, but a file missing from the list would hide a failure. A short
  list of what's safe fails the other way: at worst, CI runs too much.
- **The regression test only on `main`:** faster for every pull request, but a
  change in results would be found after its merge.

## Consequences

- A push of documents should take 1 to 2 minutes instead of 8 to 13. It can only
  be measured after the merge, since this change isn't one of documents.
- Changes to code take as long as before.
- `main` gets the full tier after each merge, so a mistake in the rule would
  show there, though after the fact.
- If a test that runs YADE ever reads a document, this rule has to change.
- The app's own code (`app/`) could join the list when it exists, by another
  record: it doesn't touch the simulation either.
