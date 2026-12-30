# forge-yade: instructions for AI agents

forge-yade runs numerical experiments on material specimens with YADE (DEM)
and turns their results into evidence that papers can cite. Cellular concrete
is the first material.

**The specification is the source of truth:** `docs/spec/project.md`,
agreed as `spec-v1`. Read §1 (purpose), §2 (concepts and glossary) and §5
(architecture) before any work. Then read the sections your unit touches,
and Appendix A for how each of their requirements is verified. Use the
glossary's terms with its meanings (CONCEPT-1).

## Sessions (AGENT-2, decision 0002)

- **Opening, read-only, before anything else:**
  1. read this file and `docs/handoff.md`;
  2. check the handoff against the repo: `git fetch --prune`, `git status`,
     the branches, `gh pr list`, and
     `git log --oneline <handoff's main hash>..origin/main`. Flag anything
     that changed outside a session instead of assuming it;
  3. run the quick tier: `./forge test --quick`, about half a minute;
  4. report in about five lines: where things stand, any drift, and the
     proposed next unit. Then wait for approval.
- **Closing** (when asked, or proposed when a session runs long), and before
  any handoff mid-session, for example when context is about to compact:
  1. leave no uncommitted work: finish the unit, or park it as a pushed
     work-in-progress commit on its branch;
  2. rewrite `docs/handoff.md` with the hashes as they are now, and only those
     that a fresh clone has (a test checks, but only a fresh clone from GitHub can
     fail it: run the quick tier in one). Record only what git doesn't
     show: decisions taken in conversation, approaches dropped, surprises;
  3. document the session's lessons in the repo, next to what they explain;
     propose copying to the knowledge base those that apply across projects
     (decision 0004);
  4. push, and end with a short message giving the hashes and the next
     step.
- The handoff travels on the active unit branch and merges with its pull
  request.

## How to work (AGENT-1)

- One unit at a time. Before acting, propose the unit: what changes, which
  requirements it serves, and how they'll be verified. Wait for approval.
- If a change would contradict the spec, stop and propose a spec change
  instead (ROAD-3).
- Finish each unit with the quick tier passing (QUAL-5), then report plainly,
  failures included. No trailing summaries.
- Only one agent changes the repo at a time. Helper agents may only read.

## Git (QUAL-12, decision 0001)

- Never commit or push to `main`. Each unit gets a branch cut from `main`,
  named `<milestone>/<unit>`, for example `m1/claude-md`.
- Commit and push work in progress often: machines can crash. A hook runs the
  quick tier before each commit and refuses it on a failure (QUAL-5). Skip it
  with `--no-verify` only to save unfinished work on a branch.
- Stage explicit paths. Never `git add -A` or `git add .`: untracked scratch
  files must stay out of commits.
- There's no CI (decision 0040): the checks run on the project lead's Mac. Before a
  pull request is merged, on its last commit:
  1. rebase the branch if `main` has moved on, since GitHub no longer asks for it;
  2. run the full tier, `./forge test`, and `tools/app-tests.sh`. For a branch that
     changes only documents (`docs/`, and the Markdown files at the top of the
     repo), the quick tier is enough;
  3. write in the pull request what ran, on which commit, and how each ended.
- Open a pull request whose title is a conventional commit message. The project
  lead squash-merges it once those checks have passed.
- GitHub enforces this on `main` (ruleset `main`, no bypass, set 2026-12-21):
  changes only through pull requests, and squash merges only. Merged branches
  delete themselves.
- Squash merges leave a merged branch's commits out of `main`, so
  `git branch -d` calls it unmerged. Before deleting one with `-D`, check
  that its tip is the head of its merged pull request.
- One-time setup on each clone: `git config core.hooksPath tools/hooks`.

## Changing the spec (ROAD-3)

After `spec-v1`, a change to a requirement, its verification method or an
interface needs a decision record in `docs/decisions/` (QUAL-10), which the
project lead approves. The spec cites the record. Changes in wording only
need none: call them editorial in the commit message (a test looks for it).

Check the spec after every edit:

    python3 -I tools/check_spec.py docs/spec/project.md \
        docs/spec/graphical-interface.md --tests tests app/tests .github/workflows

## Code

- Everything runs in containers through `./forge` (ARCH-7, ENV-9). Never
  install packages on the host or run YADE outside the image. The app is the one
  exception, since a window needs the computer's own screen: `app/` has a
  virtual environment of its own, `app/.venv` (`app/README.md`).
- The app imports none of forge's code, and names nothing of the catalog
  (APP-29, APP-8). `tools/app-tests.sh` runs its tests.
- Only `src/forge_yade/sim/` imports YADE (ARCH-1). Components import each
  other only along §5.2's arrows (ARCH-9).
- Formats are defined in `schemas/` before the code that uses them (ARCH-10).
- Every test cites the requirements it checks: `@pytest.mark.req("EXP-6")`
  in Python, `# req: EXP-6` elsewhere (QUAL-11).
- Fix findings; don't silence them. Silencing one line needs a comment that
  says why; turning off a rule needs a decision record (QUAL-6).

## Never without the project lead's explicit approval

- set or change targets, tolerances, margins or reference values;
- accept a material, change the environment, or switch a Choice to its
  fallback (draft a decision record instead);
- submit cluster jobs, delete data or files you didn't create, release a
  paper, or make anything public.

## Never, even with approval

- edit exhibits or run outputs by hand;
- weaken a test or check to make it pass;
- type a result into a manuscript (PAPER-2). Edit manuscript text only when
  asked (NG5).
