#!/bin/sh
# req: QUAL-5
# The pre-commit hook refuses a commit while the quick tier fails, or the app's
# tests if it touches the app. Stand-ins play the forge script and the app's
# tests, in a repo made for the test.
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

# The app's tests run only for a commit that touches the app, and only where
# there's an environment to run them in.
git rm -q --cached broken
rm broken
mkdir app tools
cat > tools/app-tests.sh <<'END'
#!/bin/sh
echo "the app's output"
[ ! -e app/broken ]
END
chmod +x tools/app-tests.sh
touch app/broken app/one
git add tools app/one
if ! git commit -q -m "the app, without its environment" 2> without.log; then
  echo "FAIL: a commit was refused where the app's tests can't run" >&2
  exit 1
fi
if ! grep -q "leaving out the app's tests" without.log; then
  echo "FAIL: nothing said that the app's tests were left out" >&2
  exit 1
fi

mkdir app/.venv
touch elsewhere
git add elsewhere
if ! git commit -q -m "not the app" 2> /dev/null; then
  echo "FAIL: the app's tests ran for a commit that doesn't touch it" >&2
  exit 1
fi

touch app/two
git add app/two
if git commit -q -m "the app, failing" 2> app.log; then
  echo "FAIL: a commit was allowed though the app's tests fail" >&2
  exit 1
fi
if ! grep -q "the app's output" app.log; then
  echo "FAIL: the output of the app's failing tests wasn't shown" >&2
  exit 1
fi
rm app/broken
if ! git commit -q -m "the app, passing" 2> /dev/null; then
  echo "FAIL: a commit was refused though the app's tests pass" >&2
  exit 1
fi

echo "ok: pre-commit hook"
