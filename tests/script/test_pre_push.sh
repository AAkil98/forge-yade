#!/bin/sh
# req: QUAL-12
# The pre-push hook refuses pushes to main and lets other refs through.
set -eu

hook="$(dirname "$0")/../../tools/hooks/pre-push"
zero=0000000000000000000000000000000000000000
sha=1111111111111111111111111111111111111111

if printf 'refs/heads/main %s refs/heads/main %s\n' "$sha" "$zero" | sh "$hook" 2>/dev/null; then
  echo "FAIL: push to main was allowed" >&2
  exit 1
fi

if ! printf 'refs/heads/m1/x %s refs/heads/m1/x %s\nrefs/tags/spec-v2 %s refs/tags/spec-v2 %s\n' \
  "$sha" "$zero" "$sha" "$zero" | sh "$hook"; then
  echo "FAIL: push of a branch and a tag was refused" >&2
  exit 1
fi

echo "ok: pre-push hook"
