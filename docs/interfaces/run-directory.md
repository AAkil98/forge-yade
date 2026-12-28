# Run-directory contract: claims, completion and retries

- **Between:** `orchestration/` (launchers) → `sim/` (inside YADE) →
  `analysis/`, `store/` (§5.5)
- **Requirements:** ARCH-2, ARCH-11, DATA-3, DATA-4, EXP-6, EXP-7, EXP-8,
  EXP-10, EXP-11, EXP-12, REPRO-4, REPRO-7
- **Amended by:** decisions 0008, 0009, 0011, 0012, 0016, 0022, 0026, 0027,
  0032, 0033 and 0035
- **Version:** every JSON file of a run or packing directory names the
  directory's format version: `"format": "run-directory/1"` (decision 0008).
  Readers refuse versions they don't know, and forge keeps reading every
  earlier one (ARCH-11). Version 1 stopped being a draft on 2026-12-22, when
  M1's pilot wrote the first real runs to a data store. An optional setting
  added since, such as the protocol's `seating_strain`, keeps the version:
  files without it keep their meaning and their IDs (decision 0016). The
  settings that `protocol` can hold are its test's to say
  (`docs/interfaces/test-plugin.md`, decision 0032).
- **Schemas:** `src/forge_yade/schemas/run_directory.py`, with example files
  in `tests/examples/run-directory/1/`

A run directory is `<store>/runs/<run-id>/`, where `<run-id>` is the run ID
in lowercase hex SHA-256 (EXP-6, DATA-6). Packing directories,
`<store>/packings/<packing-id>/`, follow the same contract; their output is
`packing.npz`, whose two arrays, `centers` and `radii`, the schemas define
(decision 0009). Several launchers may share one data store: processes on one
machine, or jobs on a cluster's shared storage. The contract keeps them from
running the same run twice and from leaving half-written directories that
look complete. It needs no state outside the directories (EXP-10).

## 1. Contents

```text
runs/<run-id>/
├── .claim/            # present only while a launcher holds the run (§3)
├── .claim-broken-<time>/  # an abandoned claim, until the run completes (§3)
├── inputs.json        # resolved inputs: identity, execution and description parts (EXP-5, EXP-6)
├── series.csv         # outputs (REPRO-4), a row at a time (§1.2)
├── snapshots/<step>.vtp  # the specimen as it's loaded (§1.1)
├── log.txt
├── outcome.json       # how the simulation says it ended: written last, by YADE (§4)
├── checkpoint/        # reserved: no run may resume yet (EXP-12, decision 0022)
├── failure.json       # present only if the last attempt failed (§5)
├── attempts/<n>/      # earlier failed attempts, kept until `forge clean` (§5)
└── provenance.json    # written last: its presence means complete (§2)
```

The run's **outputs** are every file it writes apart from `provenance.json`,
`log.txt`, `outcome.json`, `checkpoint/`, `failure.json`, `attempts/`,
`.claim/` and broken claims (REPRO-4).

`inputs.json` has three parts (decision 0008). Its **identity** holds
everything that can change the outputs, and the run ID is the SHA-256 of its
canonical JSON (EXP-6, DATA-6). Its **execution** settings and its
**description** (the catalog names, and the sources of the material's
values) are recorded but not hashed. The launcher writes `inputs.json`, so
it isn't one of the run's outputs. A packing directory's `inputs.json` has
the same parts.

### 1.1 Snapshots

Each file is the whole specimen at one step (decision 0033). `<step>` has nine
digits, with zeros in front: `000001201.vtp`. They're in VTK's XML format for
points and lines (PolyData, zlib, raw appended data), which ParaView opens as it
is (APP-26). The schemas define what each holds:

| Where | Name | Unit | What it is |
|---|---|---|---|
| points | | m | the spheres' centres, in the order of `packing.npz` |
| point data | `radius` | m | each sphere's radius |
| point data | `damage` | 1 | the mean damage of the sphere's bonds: 0 with none |
| point data | `stress` | Pa | each sphere's mean stress: `xx`, `yy`, `zz`, `xy`, `yz`, `xz`, positive in tension |
| lines | | | the bonds: the two spheres that each joins, the lower number first, in order |
| cell data | `damage` | 1 | each bond's damage, from 0, whole, to 1, broken |
| field data | `TimeValue` | s | the simulated time, under the name that VTK looks for |
| field data | `step` | 1 | the step |

- **Numbers are exact:** 64 bits, as YADE holds them (DATA-5).
- **Which steps are kept:** the first, before the test starts, and the last,
  when it ends. In between they're evenly spaced: every 100 steps, or 200, 400
  and so on, so that a run keeps 51 to 100. A test of fewer than 5,000 steps
  has fewer.
- **While a run goes on,** files are added, and from time to time every second
  one is deleted. A file is complete as soon as it has its name.
- **A failed run** keeps the snapshots that it had when it stopped, without one
  of the end.
- **Runs from before decision 0033** have none, and are complete without them.

### 1.2 Following a run

Anyone may read a run's directory while it goes on, as the app does (decision
0035). Nothing in it says that a reader is there, and a reader writes nothing.

- **`series.csv` grows by a row at a time.** Each is in the file as soon as it's
  measured. A row is whole once its line has ended: a reader leaves out what
  comes after the last line break.
- **Snapshots** come and go as §1.1 says, so a reader lists the folder again each
  time. One that was there a moment ago may be deleted by now, the newest
  included.
- **At first there may be no curve and no snapshot,** while YADE puts the
  specimen together.
- **To tell the state (§2), look at the claim first,** then for
  `provenance.json` and `failure.json`. The claim goes last, so in the other
  order a run that ends in between looks interrupted.
- **A reader may judge the claim's age by its own clock,** since it takes nothing
  over. Launchers do as §3 says.

## 2. States, read from the directory alone

| State | What the directory holds |
|---|---|
| absent | no directory |
| running | a live claim (§3) |
| interrupted | no live claim, no `provenance.json`, no `failure.json`: the launcher stopped (crash, job time limit) |
| failed | `failure.json` and no `provenance.json` (EXP-11) |
| complete | `provenance.json`, whose output checksums match the files |

*Stale* isn't stored. `forge plan` derives it by comparing the run's code
fingerprint with the current one (EXP-7).

Every reader (results, exhibits, the run index, `forge pull` and
`forge push`) MUST treat a directory without `provenance.json` as not there.
Only complete directories are copied between data stores (DATA-3).

## 3. Claims

- A launcher **claims** a run by creating `.claim/` with `mkdir`, which
  succeeds for exactly one caller, on local disks and on NFS. If `mkdir`
  fails, someone else holds the run, and the launcher moves on.
- Inside the claim, `owner.json` records the host, process ID, SLURM job
  and array task (if any), and the time of the claim.
- While the run goes on, the launcher touches `.claim/heartbeat` every 60 s.
- A claim whose heartbeat is older than 15 minutes is **abandoned**. One
  without a heartbeat, left by a launcher that stopped right after `mkdir`,
  counts from when its folder was made. Age is measured against a temporary
  file that the checking launcher makes in the folder holding the run
  directories, so both times come from the same file system, not from two
  machines' clocks.
- To **take over** an abandoned claim (decisions 0026 and 0027), a launcher:
  1. writes an empty file, `taken-over`, into `.claim/`;
  2. renames `.claim/` to `.claim-broken-<time>/`, where `<time>` is the
     claim's last heartbeat, in nanoseconds;
  3. claims the run as usual.

  Only one launcher wins. Those that saw the same claim abandoned all choose
  the same name, and a folder can't be renamed onto one that isn't empty. So a
  late launcher's rename fails, even if `.claim/` is by then the winner's new
  claim, and it moves on. The `taken-over` it may have left there does no harm.
- Broken claims are deleted when the run completes.

## 4. Completion, in this order

1. The launcher writes `inputs.json` right after claiming. Planning itself
   (`forge plan`) writes nothing.
2. YADE runs and writes outputs and `log.txt`. Checkpoints would go in
   `checkpoint/`, once a contact model's runs may resume (EXP-12). Last, it
   writes `outcome.json`: the YADE version, the steps run and, if it failed,
   why (decision 0012).
3. YADE exits with 0, and its outcome names no failure. The launcher checks
   that the protocol's outputs are all there, and computes their checksums.
   Any other ending is a failure (§5).
4. The launcher writes `provenance.json` (REPRO-7) **atomically**: it writes
   to `provenance.json.tmp-<random>` in the same folder, flushes it to disk,
   then renames it. From that rename on, the run is complete.
5. It deletes `checkpoint/` and any broken claims, then `.claim/` (DATA-4).

After step 4, nothing in the directory changes except the removals in
step 5 (DATA-3). A crash between steps 4 and 5 leaves leftovers that the
next launcher removes. Every other file is written in step 2 or earlier.

## 5. Failure, interruption and retries

- **Failure** (EXP-11): a step limit, non-finite values, or an error. The
  reason comes from `outcome.json` or, when YADE ended without writing one,
  from how it ended: an abort after a failed `isnan` or `isinf` check in
  `log.txt` is `non-finite`, and anything else is `error` (decision 0012).
  The launcher writes `failure.json` atomically: the reason, the step, the
  times, and the same machine and code fields as a provenance record. It
  keeps every file and releases the claim. A failed run is re-run only on
  request (`forge run --retry-failed`).
- **Retry:** after claiming, the launcher moves everything except `.claim/`,
  broken claims and `attempts/` into `attempts/<n>/`, then runs from scratch.
  Attempts stay until `forge clean` (DATA-4). The run's provenance counts them.
- **Interruption:** the next launcher that finds the claim abandoned takes
  it over (§3). The attempt is moved to `attempts/`, and the run starts over
  (EXP-12). Resuming from a checkpoint, with the provenance marking the run
  as resumed, waits for a contact model that YADE saves whole (decision
  0022).

## 6. How it's tested

- **Unit tests** (quick tier) cover the states of §2 on directories made up
  for the tests. They also cover:
  - two launchers racing for one claim, with exactly one winning;
  - an abandoned claim taken over by exactly one of two launchers;
  - a crash simulated after each step of §4: the run is never complete
    without its outputs, and is never redone once complete;
  - retries keeping their attempts;
  - readers ignoring directories that aren't complete;
  - each way a simulation can end (decision 0012), with a stand-in for
    YADE;
  - which snapshots a run keeps, and that VTK reads each value back exactly
    (`tests/unit/test_snapshots.py`);
  - each row of the curve being in its file as soon as it's measured
    (`tests/unit/test_recorders.py`).
- **The app's own tests** follow a run that grows, loses snapshots, and then
  finishes, fails or is interrupted (`app/tests/`).
- **Simulation tests of snapshots** (`tests/simulation/test_snapshots.py`): VTK
  reads back YADE's own positions, sizes and bonds; the spheres' stress agrees
  with the platens'; and two identical runs give identical files.
- **Simulation test:** a run killed mid-way and resumed, before any contact
  model's runs may resume (QUAL-2, EXP-12).
- **Integration tier at M3:** the same races and crashes on the cluster's
  shared storage.

## 7. To verify

1. That `mkdir` and `rename` are atomic on the cluster's shared storage (NFS
   or Lustre), and that touching a file there takes the server's time, not
   the client's (M3).
2. The heartbeat and abandonment intervals (60 s, 15 min), once real job
   lengths and storage latency are known (M3).
