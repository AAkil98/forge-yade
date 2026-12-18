#!/bin/sh
# SPDX-License-Identifier: MIT
# The code checks and tests (QUAL-6, QUAL-7), run in the dev image with the
# repo as the working directory. CI runs this on every push and pull request
# (QUAL-8); `forge test` replaces it once it exists.
set -eu

echo "== spec"
python3 -I tools/check_spec.py docs/spec/project.md --tests tests tools/ci

echo "== Python: Ruff, mypy, pytest"
ruff check .
ruff format --check .
mypy
pytest

echo "== shell"
shellcheck forge tools/hooks/pre-push tools/ci/*.sh tests/script/*.sh
for test in tests/script/*.sh; do
  sh "$test"
done

# req: QUAL-7
echo "== no secrets in the history"
gitleaks git --no-banner --log-level warn .

# req: QUAL-7
echo "== no file of 1 MB or more in git"
big=$(git ls-files | while IFS= read -r file; do
  if [ -f "$file" ] && [ "$(wc -c < "$file")" -ge 1000000 ]; then
    echo "$file"
  fi
done)
if [ -n "$big" ]; then
  echo "files of 1 MB or more (DATA-1):" >&2
  echo "$big" >&2
  exit 1
fi
echo "ok"
