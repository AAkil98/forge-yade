# 0019. The full tier compiles the papers

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-22
- **Changes:** the host contract, `docs/interfaces/host.md`: `forge test`
  also starts the TeX container. Nothing in the spec

## Context

PAPER-6 is verified in the full tier: the demo paper compiles without the
data store. The full tier is `forge test`, which CI runs on every push
(QUAL-5). But the host contract gives `forge test` only the dev container,
which has no LaTeX.

## Decision

After the full tier's tests pass, the `forge` script compiles the manuscript
of every paper that has built exhibits, as `forge paper build` does (decision
0018). A paper without exhibits is named and skipped: its sources merge
before its exhibits. The quick tier compiles nothing.

## Alternatives considered

- **A separate step in CI's workflow:** leaves `forge test` as it is, but then
  the full tier on a personal machine and in CI would no longer be the same.
- **LaTeX in the dev image:** one container, but the image would grow by
  several gigabytes, and papers would be tested with another LaTeX than the
  one that builds them.
- **Only the demo paper:** all that PAPER-6 asks. But any paper can break when
  its exhibits change, and compiling one takes seconds.

## Consequences

- `forge test` needs the TeX image once a paper has exhibits: a 2.8 GB
  download, once per machine but on every CI job, since CI's runners start
  empty. CI took about 4 minutes a job before this, against QUAL-5's limit of
  15.
- The full tier writes `papers/<paper>/build/`, which git ignores.
