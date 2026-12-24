#!/bin/sh
# SPDX-License-Identifier: MIT
# The integration tier (QUAL-5): the real `forge` script with a real container
# runtime, against the host contract (docs/interfaces/host.md §6). Start it
# with `./forge test --integration`, which names the runtime.
# req: ENV-9, ENV-5, ARCH-8, QUAL-4, PAPER-7, REPRO-6
#
# It runs on the host, since containers can't start containers (decision
# 0025). In a copy of the repo, probe.py takes the place of forge's package:
# it compares the container it's in with what's expected here. The papers and
# their exhibits are the repo's own, so the TeX container compiles a real one.
set -eu

runtime=$1
repo=$(cd -P -- "$(dirname -- "$0")/../.." && pwd -P)
work=$(mktemp -d "${TMPDIR:-/tmp}/forge-integration.XXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
work=$(cd -P -- "$work" && pwd -P)
output=$work/output
failed=0

copy=$work/repo
mkdir -p "$copy/env" "$copy/src/forge_yade" "$copy/case"
mkdir "$work/store" "$work/cache" "$work/other results"
cp "$repo/forge" "$copy/forge"
cp "$repo/env/images.lock" "$copy/env/images.lock"
cp "$repo/tests/integration/probe.py" "$copy/src/forge_yade/__main__.py"
: >"$copy/src/forge_yade/__init__.py"
for paper in "$repo"/papers/*/; do
  name=$(basename "$paper")
  mkdir -p "$copy/papers/$name"
  for part in "$paper"*; do
    [ "$(basename "$part")" = build ] || cp -R "$part" "$copy/papers/$name/"
  done
done

settings() {
  printf '%s\n' "FORGE_RUNTIME=$runtime" "$@" >"$copy/forge.local.env"
}

# What the script should choose on this machine, worked out apart from it.
case $(uname -m) in
  x86_64) arch=amd64 ;;
  *) arch=arm64 ;;
esac
reference() {
  sed -n "s/^$1 $arch \([^ ]*\).*/\1/p" "$repo/env/images.lock"
}
environment=$(reference environment)
dev=$(reference dev)
for image in "$environment" "$dev"; do
  "$runtime" image inspect "$image" >/dev/null 2>&1 || "$runtime" pull -q "$image" >/dev/null
done
variables_of() {
  "$runtime" image inspect --format '{{range .Config.Env}}{{println .}}{{end}}' "$1" |
    sed -n 's/=.*//p' | tr '\n' ' '
}

passed() {
  echo "ok: $1"
}
wrong() {
  failed=$((failed + 1))
  echo "FAILED: $1"
  sed 's/^/  /' "$output"
}

# Each file the containers wrote belongs to the host user, and is removed.
owned() {
  find "$copy" "$work/store" "$work/cache" ! -user "$(id -u)" >"$output"
  if [ -s "$output" ]; then
    wrong "$1: files of another user"
    return 1
  fi
  find "$copy" "$work/store" "$work/cache" -name written-by-the-probe -exec rm {} +
}

# Tell the probe what to expect: the image's markers, the mounts, the exit code
# it should end with, and forge's arguments.
expect() {
  markers=$1
  code=$2
  mounts=$3
  shift 3
  image=$environment
  [ "$markers" = environment ] || image=$dev
  {
    echo "image=$markers"
    echo "image_variables=$(variables_of "$image")"
    echo "environment_id=${environment##*@}"
    echo "arch=$arch"
    echo "user=$(id -u):$(id -g)"
    echo "mounts=$mounts"
    echo "exit_code=$code"
  } >"$copy/case/expected"
  printf '%s\n' "$@" >"$copy/case/arguments"
}

# Run the script. A variable of the host's must not reach the container: only
# TERM does.
run() {
  found=0
  FORGE_LEAKED=yes TERM=dumb "$copy/forge" "$@" </dev/null >"$output" 2>&1 || found=$?
}

# try <what> <the image's markers> <exit code> <mounts> <forge's arguments>…
try() {
  what=$1
  shift
  expect "$@"
  shift 3
  run "$@"
  if [ "$found" -ne "$code" ]; then
    wrong "$what: exit code $found, not $code"
  elif owned "$what"; then
    passed "$what"
  fi
}

own='/forge/repo:rw /tmp:rw'
store="$own /forge/store:rw"
settings "FORGE_DATA_STORE=$work/store"

echo "== the forge script with $("$runtime" --version)"
# shellcheck disable=SC2016 # the container must get this argument as it is
try "a command, and its arguments unchanged" environment 0 "$store" \
  check 'two words' '*' '' "it's" '$HOME'
for code in 1 2 130; do
  try "exit code $code" environment "$code" "$store" plan study
done
try "forge test: the dev image, without the data store" "dev environment" 0 "$own" \
  test --quick
try "forge paper check: without the data store" environment 0 "$own" paper check demo
try "forge compare: the other results, read-only" environment 0 \
  "$store /forge/against:ro" compare study --against "$work/other results"
settings "FORGE_DATA_STORE=$work/store" "FORGE_INDEX_CACHE=$work/cache"
try "the index cache" environment 0 "$store /forge/cache:rw" plan study

echo "== manuscripts in the TeX container"
settings "FORGE_DATA_STORE=$work/store"
pdf=$copy/papers/demo/build/manuscript.pdf
try "forge paper build" environment 0 "$store" paper build demo
if [ -s "$pdf" ]; then
  passed "it made the PDF"
else
  echo "no $pdf" >"$output"
  wrong "it made the PDF"
fi
# shellcheck disable=SC2016 # LaTeX's own dollar signs
printf '%s\n' '\documentclass{article}\begin{document}\nosuchcommand\end{document}' \
  >"$copy/papers/demo/manuscript.tex"
expect environment 0 "$store" paper build demo
run paper build demo
if [ "$found" -eq 1 ] && grep -q "^forge: demo's manuscript wasn't compiled" "$output"; then
  passed "a manuscript LaTeX refuses fails the build"
else
  wrong "a manuscript LaTeX refuses fails the build: exit code $found"
fi

if [ "$failed" -gt 0 ]; then
  echo "forge: the integration tier failed: $failed of its checks" >&2
  exit 1
fi
echo "forge: the integration tier passed"
