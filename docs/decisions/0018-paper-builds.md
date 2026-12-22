# 0018. How `forge paper build` turns runs into a PDF

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-22
- **Changes:** fills gaps in the host contract, `docs/interfaces/host.md`:
  the TeX container's mount and command. Nothing in the spec

## Context

PAPER-7 says that `forge paper build <paper>` checks the paper's studies,
rebuilds every exhibit, then compiles the manuscript in the TeX container.
The host contract adds that this container sees only `papers/<paper>/`. They
leave open:

- the manuscript's file name, the command that compiles it, and where the
  PDF goes;
- who computes a study's results, when M1's first criterion allows only
  `forge run` and `forge paper build`;
- how the checks for completeness, staleness and a single environment are
  made;
- which commit committed exhibits should name. Squash merges leave a branch's
  commits out of `main` (decision 0001), so an exhibit built on a branch would
  name a commit that `main` doesn't have.

## Decision

1. **The manuscript is `papers/<paper>/manuscript.tex`.** `latexmk` compiles it
   into `papers/<paper>/build/`, which git ignores. It stops at the first
   error, so a missing figure or value fails the build (§5.5).
2. **The TeX container gets what every container gets,** except that the
   paper's folder, mounted at `/forge/paper`, is its only mount. The `forge`
   script starts it once the exhibits are built, only for a paper's name and
   no other argument.
3. **`forge paper build` computes the results it needs,** as `forge results`
   does. Results already there are used as they are (decision 0013).
4. **The checks come from each study's plan.** A plan holds the runs of the
   current environment and simulation code, so when all of them are done,
   the study is complete, its runs share one environment and none is stale.
   These checks, and the one for uncommitted changes, are made before
   anything is written, and every problem is listed.
5. **Committed exhibits are built from `main`.** A paper's sources and
   studies merge first; its exhibits follow in a pull request of their own.
   So the commits that runs, results and exhibits record are all in `main`.

## Alternatives considered

- **Mounting the whole repo in the TeX container:** one mount for every
  container, but a manuscript could then read a file outside its folder, and
  wouldn't compile for a co-author who has only that folder.
- **Leaving results to `forge results`:** one command does one thing, but it
  adds a manual step that M1's first criterion rules out, and an exhibit could
  be built from results that newer runs have outdated.
- **Exhibits in the same pull request as the paper:** one review instead of
  two, but GitHub's copy of the pull request would be the only place left
  with the commits its records name.
- **`tectonic` or a single `pdflatex` call:** the first needs the network or
  another pinned bundle; the second leaves references unresolved.

## Consequences

- A paper needs two pull requests: its sources, then its exhibits. A later
  change to `exhibits.py` or to a study needs the same two.
- **Results computed with uncommitted changes can't feed an exhibit,** and
  since their ID doesn't depend on the commit, they would block the paper
  for good. `forge paper build` never makes such results, but `forge results`
  can. forge deletes no data (DATA-4), so the error names the folder to
  remove. No exhibit can have cited it.
- The TeX image is a 2.8 GB download, once per machine.
- The PDF isn't the same file from one build to the next, since LaTeX writes
  the time into it. Nothing depends on it: only exhibits have checksums.
