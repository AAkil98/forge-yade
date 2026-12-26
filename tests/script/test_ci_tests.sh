#!/bin/sh
# req: QUAL-5, QUAL-8
# CI leaves out the tests that run YADE only for a branch that differs from main
# in documents alone (decision 0030).
set -eu

script="$(cd "$(dirname "$0")/../.." && pwd)/tools/ci-tests.sh"
repo=$(mktemp -d)
trap 'rm -rf "$repo"' EXIT
cd "$repo"

save() {
  git add -A
  git -c user.name=test -c user.email=test@example.com commit -q -m "$1"
}

# A made-up repo, whose forge script only says which tier it was asked for.
git init -q -b main
mkdir -p docs/spec src/docs
printf '#!/bin/sh\necho "tier: $*"\n' > forge
chmod +x forge
for file in README.md docs/spec/project.md src/code.py src/notes.md src/docs/a.md; do
  echo one > "$file"
done
save "main"
git update-ref refs/remotes/origin/main HEAD

# branch NAME: start a branch from main as it was when the tests started.
base=$(git rev-parse HEAD)
branch() {
  git checkout -q -f -B "$1" "$base"
}

# expect TIER WHAT [EVENT] [REF]: check which tier runs, by default for a push of
# a branch.
expect() {
  said=$(GITHUB_EVENT_NAME="${3-push}" GITHUB_REF="${4-refs/heads/m2/x}" sh "$script" 2>/dev/null)
  case "$1" in
    quick) wanted="tier: test --quick" ;;
    full) wanted="tier: test" ;;
  esac
  if [ "$(printf '%s\n' "$said" | tail -n 1)" != "$wanted" ]; then
    echo "FAIL: $2: expected the $1 tier, and it said: $said" >&2
    exit 1
  fi
}

branch documents
echo two > docs/spec/project.md
echo two > README.md
echo new > docs/new.md
save "documents"
expect quick "documents only"
expect full "documents, on main" push refs/heads/main
expect full "documents, on a tag" push refs/tags/v1.0.0
expect full "documents, from a fork" pull_request refs/pull/1/merge
expect full "documents, started by hand" workflow_dispatch
expect full "documents, outside CI" "" ""

echo two > src/code.py
save "code"
expect full "documents, then code"
git checkout -q HEAD~1 -- src/code.py
save "the code put back"
expect quick "code changed, then put back"

branch markdown
echo two > src/notes.md
save "Markdown outside docs/"
expect full "Markdown outside docs/ and the top"

branch inner
echo two > src/docs/a.md
save "another docs folder"
expect full "a docs folder that isn't at the top"

branch moved
git mv src/code.py docs/code.py
save "code moved into docs/"
expect full "code moved into docs/"

# Main moves on after the branch left it: only the branch's own changes count.
branch main
echo two > src/code.py
save "code on main"
git update-ref refs/remotes/origin/main HEAD
git checkout -q documents
git reset -q --hard HEAD~2
expect quick "documents, while main's code moved on"

git update-ref -d refs/remotes/origin/main
expect full "nothing to compare with"

# The tier's failure is CI's.
printf '#!/bin/sh\nexit 3\n' > forge
if GITHUB_EVENT_NAME=push GITHUB_REF=refs/heads/m2/x sh "$script" >/dev/null 2>&1; then
  echo "FAIL: a failing tier passed" >&2
  exit 1
fi

echo "ok: CI's choice of tests"
