# Data-store contract: what makes a folder a store

- **Between:** every command that uses a data store, through `store/`
  (§5.2), and the folder that `FORGE_DATA_STORE` names on each machine
  (DATA-2)
- **Requirements:** DATA-1, DATA-2, DATA-3, DATA-4, DATA-8, DATA-15,
  ARCH-7, ARCH-10, ARCH-11
- **Made by:** decision 0010
- **Amended by:** decision 0013
- **Version:** `store.json` names the layout's version:
  `"format": "data-store/1"`. Readers refuse versions they don't know
  (ARCH-11). Version 1 stopped being a draft on 2026-12-22, when M1's pilot
  wrote the first real runs to a store (decision 0016).
- **Schema:** `src/forge_yade/schemas/data_store.py`, with example files in
  `tests/examples/data-store/1/`; the code is `src/forge_yade/store/layout.py`

A data store is the folder outside git where a machine keeps packings, runs,
results and lab data that can't go into git (§7.1). It holds the runs that
committed exhibits name (REPRO-8), and until a paper's archive is released
it's their only copy. This contract says what makes a folder a store, so
that forge never writes into a folder that isn't one. What goes inside run
and packing directories is the run-directory contract's.

## 1. Layout

```text
<store>/
├── store.json             # marks the folder as a store, and names its version (§2)
├── packings/<packing-id>/ # the run-directory contract
├── runs/<run-id>/         # the run-directory contract
├── results/<study>/<results-id>/  # DATA-7, decision 0013
└── lab/<dataset>/         # DATA-9
```

- forge writes nothing else at the top level, and ignores entries it doesn't
  know, hidden ones included (such as macOS's `.DS_Store`).
- A later version may add an entry, such as DATA-8's run index, with no new
  version: readers of version 1 ignore it. Moving or renaming one of the
  layout's entries needs a new version (ARCH-11).
- A command that writes into one of the layout's folders creates it if it's
  missing.
- The store's version covers only this top level. Each run and packing
  directory names its own, `run-directory/<n>` (decision 0008), and a store
  holds directories of every version forge reads. Each results folder names
  its own, `results/<n>`, and is rebuilt rather than read when its version
  is old (decision 0013).

## 2. `store.json`

JSON (§7.3), written once by `forge store init`. No command of this version
changes it. How stores move to a later version is decided with that
version.

```json
{
  "format": "data-store/1",
  "created": "2026-12-19T16:05:00Z"
}
```

| Key | Meaning |
|---|---|
| `format` | the layout's version, `data-store/<n>` |
| `created` | when the store was made: UTC, ISO 8601, to the second. For people; nothing reads it |

Readers refuse unknown keys and wrong types (EXP-1), so a new key needs a
new version.

## 3. Making a store

The one-time machine setup makes the store:

1. Choose its place (§5).
2. Create the folder on the host, for example `mkdir -p ~/data/forge-yade`.
   No command creates it (`host.md` §4).
3. Set `FORGE_DATA_STORE` to its absolute path in `forge.local.env`
   (`host.md` §1).
4. Run `./forge store init`.

`forge store init` runs in the environment container, with the access every
command has (`host.md` §3 and §4). What it does depends on what the folder
holds:

| The folder holds | `forge store init` | Exit code |
|---|---|---|
| nothing but hidden entries and empty folders of the layout | creates the layout's missing folders, then writes `store.json` | 0 |
| a valid `store.json` of a version forge knows | changes nothing, and says the folder is already a store | 0 |
| an invalid `store.json`, or one of a version forge doesn't know | changes nothing, and names the problem | 1 |
| anything else | changes nothing, and names one entry it found | 1 |

It writes `store.json` last: to a hidden temporary file, then renamed into
place. A store therefore exists only once it's complete, and an
interrupted `init` can simply be run again.

## 4. Using a store

Every command that mounts the store (`host.md` §3) reads `store.json` in
`store/` before it reads or writes anything else in the store. `forge store
init` is the only exception. The command stops with exit code 1 if:

- `store.json` is missing. The message says to run `./forge store init`;
- `store.json` isn't valid;
- it names a version forge doesn't know (ARCH-11).

The container sees the store only at `/forge/store`, not at its path on the
host, so the messages name the setting instead: "the folder that
`FORGE_DATA_STORE` names". The script itself checks only that the folder
exists: it holds no logic (ARCH-7).

## 5. Where a store may be

- **On a local disk,** or **on a network drive**, with the run index kept
  in a local folder that `FORGE_INDEX_CACHE` names (DATA-8).
- **Not inside a git repo,** this one included (DATA-1).
- **Not in a folder that a sync service manages:** iCloud Drive (on a Mac,
  also Desktop and Documents when they're synced to iCloud), Dropbox,
  OneDrive and Google Drive. These services replace files' contents with
  placeholders fetched on demand. When two machines sync one folder, each
  claims runs on its own copy, and conflicting writes come back as extra
  files inside directories that must never change (DATA-3).
- **Somewhere the container runtime can mount.** Docker Desktop on a Mac
  shares `/Users` with its virtual machine by default. A folder elsewhere
  must be added to its file-sharing settings.

forge can't check the place, since the container sees only
`/forge/store`. The rules are verified by reviewing the documented setup
(DATA-15).

The Mac's store is `~/data/forge-yade` (decision 0010). Where it's backed up
is still open (§7.8, DATA-14).

## 6. Tests

- **Unit tests** (quick tier), on temporary folders:
  - a command refuses a folder with no `store.json`, an invalid one, one
    with an unknown key, and one of an unknown version, before it reads or
    writes anything else;
  - `init` makes a store in an empty folder, and in one that holds only
    hidden entries;
  - `init` refuses a folder with any other entry, and changes nothing in
    it;
  - `init` on an existing store changes nothing and exits 0;
  - `init` interrupted before `store.json` leaves no store, and a second
    `init` completes it.
- Tests make their temporary stores (§5.4) with the same code as `init`.
- **Review**, at the gate: the documented setup puts the store outside git
  repos and synced folders (§5).
