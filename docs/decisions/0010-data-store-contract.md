# 0010. The data store contract: what makes a folder a store

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-19
- **Changes:** the spec: a new requirement, DATA-15, in §7.7, with its
  verification (Appendix A); §7.7's title and commands; §7.2's layout;
  §5.2's and §5.5's tables; §12.1's list; §7.8's question 1, answered for
  the Mac, and §13.2's rows. A new contract,
  `docs/interfaces/data-store.md` (ROAD-3, ARCH-10)

## Context

The spec says what goes inside a data store: its layout (§7.2), directories
named by ID that never change (DATA-3), no deletion on forge's own
(DATA-4), and how runs are claimed and completed (the run-directory
contract). It doesn't say what a store is. forge knows a store only by the
path in `forge.local.env` (DATA-2), and the `forge` script checks only that
the path is a folder. Two things follow:

1. **A wrong path is written into silently.** If the path names some other
   existing folder (a typo, a subfolder of the store, a folder of other
   files), the first run writes `packings/` and `runs/` into it.
2. **The layout has no version.** ARCH-11 versions every format forge writes
   that can outlive its code. Each run directory names `run-directory/1`
   (decision 0008), but the level above it, which folders a store holds and
   where, names none. A later change there couldn't be told from the
   current layout.

The store matters more than the spec gives it. It holds the runs that
committed exhibits name (REPRO-8), and until a paper's archive is released
(M5) it's their only copy. Lab data in it can't be made again (DATA-14).

No store holds any data yet, and the runner, a later M1 unit, writes the
first. A contract costs least now. The lead chose the Mac's store on
2026-12-19: `~/data/forge-yade`.

## Decision

1. **A store is a folder with `store.json` at its root.** forge writes it
   once, when it makes the store, and no command of this version changes
   it. It holds the
   layout's version, `"format": "data-store/1"`, and `"created"`, the UTC
   time it was made, for people. Its schema is in `schemas/` (ARCH-10).
2. **`forge store init` makes a store** in the folder that
   `FORGE_DATA_STORE` names. It writes `store.json` and the layout's
   folders: `packings/`, `runs/`, `results/` and `lab/`.
   - It refuses a folder that holds anything but hidden entries (names
     starting with `.`, such as the `.DS_Store` that macOS's Finder leaves)
     and empty folders of the layout.
   - It writes `store.json` last, through a renamed temporary file, so an
     interrupted `init` leaves no store and can be run again.
   - On a store whose version it knows, it changes nothing and says so,
     with exit code 0. The setup can be run twice.
   - It doesn't create the folder: no command does (`host.md` §4). People
     create it in the one-time machine setup.
3. **Every other command that mounts the store reads `store.json` first.**
   It stops with exit code 1, naming the folder, if the file is missing
   (and says to run `./forge store init`), isn't valid, or names a version
   it doesn't know (ARCH-11). The check is in `store/`, inside the
   container: the script holds no logic (ARCH-7). The container doesn't
   see the store's path on the host, so messages name `FORGE_DATA_STORE`.
4. **The top level holds only what the layout names.** forge writes nothing
   else there, and ignores entries it doesn't know. A later version can then
   add an entry, such as DATA-8's run index, without readers of version 1
   misreading the store, so without a new version (ARCH-11). Moving or
   renaming one of the layout's entries needs a new version.
5. **A store's version and its run directories' are separate.**
   `data-store/N` covers the top level. Each run and packing directory keeps
   naming its own `run-directory/N`, and a store holds directories of every
   version forge reads.
6. **`data-store/1` is a draft** until the first real run is written to a
   store, as `run-directory/1` is (decision 0008). Until then it may change
   without a new version.
7. **Where a store may be.** On a local disk, or on a network drive with the
   run index kept elsewhere (DATA-8). Not inside a git repo (DATA-1). Not in
   a folder that a sync service manages: iCloud Drive, which on a Mac can
   include Desktop and Documents; Dropbox; OneDrive; Google Drive. These
   replace files' contents with placeholders fetched on demand. When two
   machines sync one folder, each claims runs on its own copy, and
   conflicting writes come back as extra files inside directories that must
   not change (DATA-3). forge can't check this, since the container sees
   only `/forge/store`. The contract states the rule, and the setup
   documents it.
8. **The Mac's store is `~/data/forge-yade`,** outside `~/code` because it
   isn't a repo. This answers §7.8's question 1 for the Mac. Where it's
   backed up stays open: §13.2 lists it with the cluster's backups, before
   M3, where DATA-14's backups are built.

A new requirement, DATA-15, states the rule. It goes in §7.7, after
DATA-14, so the numbers stay in order, and §7.7 becomes "Moving, backing up
and making stores"; §7.2 points to it. It's verified by test and by
inspection (Appendix A): unit tests of the refusals and of `init`, and a
review that the documented setup puts the store outside repos and synced
folders.

## Alternatives considered

- **The path alone, as now:** nothing stops a wrong path, and nothing
  versions the layout.
- **Make the store on first write,** as many tools do: the easiest setup,
  but a wrong path is written into silently, which is the error this record
  prevents. The script refuses a missing folder for the same reason.
- **An empty marker file,** such as `.forge-store`: it can't hold a version
  (ARCH-11), and it's hidden, so people can't see what the folder is.
- **The version in `forge.local.env`:** that file describes the machine,
  not the data. A store on an external disk moves between machines with its
  `store.json`.
- **A store ID,** a random UUID in `store.json`: nothing needs one yet.
  `forge pull` and `forge push` (M3) might, and their record can add one.
- **Check the location in the script:** it would need each system's sync
  services, which is logic the script mustn't hold (ARCH-7).

## Consequences

- The one-time machine setup gains two steps after `FORGE_DATA_STORE` is
  set: create the folder, then run `./forge store init`. M1's criterion 1
  counts them as setup.
- `forge check` needs a store too, until it stops needing one (a question
  still waiting on the lead).
- Tests make their temporary stores (§5.4) with the same code as
  `forge store init`.
- Not decided here, each for its own record:
  - backups (DATA-14);
  - how M1's amd64 runs reach `forge compare` (§12.1, criterion 4), and
    which architecture's runs a study's results use (§7.8, question 4).
- The archive contract (M5) decides whether an archive's data folder is a
  store of this format. If it is, `--from-archive` reads it with the same
  code.
