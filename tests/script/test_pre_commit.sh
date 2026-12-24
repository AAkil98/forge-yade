#!/bin/sh
# req: QUAL-5
# The pre-commit hook refuses a commit while the quick tier fails. A stand-in
# plays the forge script, in a repo made for the test.
set -eu

hooks="$(cd "$(dirname "$0")/../../tools/hooks" && pwd)"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"

git init -q .
git config user.name test
git config user.email test@example.org
git config core.hooksPath "$hooks"

# It runs only for `test --quick`, and passes unless there's a file `broken`.
cat > forge <<'END'
#!/bin/sh
[ "$*" = "test --quick" ] || { echo "unexpected command: $*"; exit 2; }
echo "the quick tier's output"
[ ! -e broken ]
END
chmod +x forge
git add forge

if ! git commit -q -m "passing" 2> passing.log; then
  echo "FAIL: a commit was refused though the quick tier passes" >&2
  exit 1
fi
if grep -q "the quick tier's output" passing.log; then
  echo "FAIL: the quick tier's output was shown though it passes" >&2
  exit 1
fi

touch broken
git add broken
if git commit -q -m "failing" 2> failing.log; then
  echo "FAIL: a commit was allowed though the quick tier fails" >&2
  exit 1
fi
if ! grep -q "the quick tier's output" failing.log; then
  echo "FAIL: the failing quick tier's output wasn't shown" >&2
  exit 1
fi

if ! git commit -q --no-verify -m "unfinished work" 2> unfinished.log; then
  echo "FAIL: unfinished work couldn't be saved with --no-verify" >&2
  exit 1
fi

echo "ok: pre-commit hook"
