#!/bin/sh
# Run the tests that a push needs, in CI (QUAL-8, decision 0030).
#
# A branch that differs from main only in documents gets the quick tier: every
# check and test but those that run YADE, which read no document. Documents are
# the files in docs/, and the Markdown files at the top of the repo.
#
# Everything else gets the full tier: any other file, main itself, tags, pull
# requests from forks, runs started by hand, and a comparison that fails.
#
# It runs at the top of the repo, with origin/main fetched. GitHub sets the two
# variables.

documents_only() {
  [ "${GITHUB_EVENT_NAME:-}" = push ] || return 1
  case "${GITHUB_REF:-}" in
    refs/heads/main) return 1 ;;
    refs/heads/*) ;;
    *) return 1 ;;
  esac
  # What the branch changed since it left main. A file moved into docs/ still
  # counts where it was, since that's a change outside docs/.
  git diff --quiet origin/main...HEAD -- . ':(top,exclude)docs' ':(top,exclude,glob)*.md'
}

if documents_only; then
  echo "ci-tests: only documents differ from main, so the tests that run YADE are left out"
  exec ./forge test --quick
fi
exec ./forge test
