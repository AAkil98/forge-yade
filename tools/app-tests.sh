#!/bin/sh
# Check the app's types and run its tests, at once, in its own virtual
# environment (app/README.md, decision 0034). Its windows show up for a few
# seconds. The quick tier covers the rest of the app's checks.
set -u
cd "$(dirname "$0")/../app" || exit 1

python=.venv/bin/python
if [ ! -x "$python" ]; then
  echo "app-tests: app/.venv is missing; app/README.md says how to make it" >&2
  exit 1
fi

types=$(mktemp)
trap 'rm -f "$types"' EXIT
"$python" -m mypy --cache-dir=/dev/null >"$types" 2>&1 &
"$python" -m pytest -q
tested=$?
wait "$!"
typed=$?
cat "$types"
[ "$tested" -eq 0 ] && [ "$typed" -eq 0 ]
