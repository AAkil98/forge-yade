#!/bin/sh
# Check the app's types and run its tests, at once, in its own virtual
# environment (app/README.md, decision 0034). The types are checked for each
# system that the app is for, since each lacks something that another has. The
# app's windows show up for a few seconds. The quick tier covers the rest of the
# app's checks.
set -u
cd "$(dirname "$0")/../app" || exit 1

python=.venv/bin/python
if [ ! -x "$python" ]; then
  echo "app-tests: app/.venv is missing; app/README.md says how to make it" >&2
  exit 1
fi

systems="darwin linux win32"
types=$(mktemp -d)
trap 'rm -rf "$types"' EXIT
for system in $systems; do
  {
    "$python" -m mypy --cache-dir=/dev/null --platform "$system" 2>&1
    echo "$?" >"$types/$system.code"
  } >"$types/$system" &
done
"$python" -m pytest -q
failed=$?
wait
for system in $systems; do
  echo "Types on $system: $(cat "$types/$system")"
  [ "$(cat "$types/$system.code")" = 0 ] || failed=1
done
exit "$failed"
