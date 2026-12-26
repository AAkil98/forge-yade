# 0033. Runs save snapshots of the specimen, for the app and ParaView

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-26
- **Changes:** the run-directory contract, whose `snapshots/<step>.npz` becomes
  `snapshots/<step>.vtp`; DATA-5's Choice, for snapshots only; the test-plugin
  contract, on what `run.advance` does; the dev image, which gains VTK, and the
  `images` workflow. The project spec's own edits wait in section 6 of the
  graphical interface's specification (decision 0029)

## Context

The app shows a specimen moving and breaking while it's loaded, coloured by
damage or by stress. Anything more is for ParaView, so the files have to be in
VTK's own formats (APP-26). A run records only its curve today. The
run-directory contract has kept a place for snapshots since M1, without saying
what they hold.

## Decision

The project lead agreed to points 1 and 6 on 2026-12-26.

1. **A run keeps 51 to 100 snapshots, with no setting.**
   - One is saved before the test starts, then one every 100 steps.
   - When 100 are kept and another is due, forge deletes every second one, and
     from then on saves half as often. The rest are still evenly spaced.
   - One more is saved when the test ends, wherever that falls.
   - So the first and the last are always there. A test that ends within its
     first 5,000 steps has fewer than 51.
2. **Each is one `.vtp` file:** VTK's XML format for points and lines. A point
   is a sphere's centre, in the order of `packing.npz`, and a line is a bond.
   The run-directory contract lists what each has.
3. **forge writes the file itself,** with NumPy and Python's `zlib`, in
   `sim/snapshots.py`. Every number is written as YADE holds it, in 64 bits.
4. **The contact model says which bonds there are, and how damaged.** The rest
   is the same for any model: YADE computes each sphere's stress from its
   contact forces, and a sphere's damage is the mean of its bonds'.
5. **`run.advance` saves them,** so a test plugin does nothing for them. It
   stops at the step where one is due, then goes on.
6. **The dev image gains VTK, for the tests only:** `python3-vtk9`, from the
   environment's own snapshot of Ubuntu. The environment image doesn't change,
   so neither does the environment ID, and no run becomes stale because of it.
   The package has no type information, so mypy reads it as untyped, as it does
   YADE (QUAL-6). One test module uses it, `tests/snapshots.py`.
7. **The `images` workflow builds the dev image on the pinned environment**
   when nothing that defines the environment has changed. Until now it built
   both. An environment built again gets a new digest even from the same files
   (`env/README.md`), so tests would have run on another image than studies do,
   which QUAL-4 rules out.

## What it was based on

Measured on 2026-12-26, on the Mac, on one packing of `m1-cube-compression`:
1,051 spheres and 6,483 bonds. The specimen was loaded **ten times as fast as in
M1** (a strain rate of -1/s), to its end at step 21,401, with a snapshot every
1,000 steps: 22 in all. The scripts were throwaway.

| | YADE's `VTKRecorder` | forge's own file |
|---|---|---|
| Size, on average | 387 kB, in two files | 125 kB; the largest was 147 kB |
| Positions | rounded to 32 bits | exact |
| Spheres | radius, damage, stress | radius, damage, stress |
| Bonds | forces, no damage | damage, no forces |
| Time to save one | 58 ms | 33 ms |

- **Neither changed the curve.** `series.csv` came out the same to the bit with
  `VTKRecorder`, with forge's own files, and without any.
- **Two identical runs gave identical files,** with either.
- **VTK 9.5.2 read back** all 22 of forge's own files with every value the same.
- **The stress is right where it can be checked.** Averaged over the specimen,
  the spheres' came within 1% of the platens' at 1.1, 3.8 and 6.2 MPa, before
  the peak.
- **CPM's bonds never disappear.** After the peak all 6,483 were still there,
  and 4,278 were over 90% damaged. So a broken bond shows only by its damage.

**Then with the code as it is,** the ten packings and ten runs of
`m1-cube-compression` were made again at M1's own rate, into a temporary data
store. Every `packing.npz` and `series.csv` has the checksum of the stored one.
The runs took 172,000 to 226,400 steps and kept 55 to 72 snapshots, one every
3,200 steps, of 124 kB on average: 6.7 to 8.9 MB a run. VTK read all 599. With
ten at once, a run took 389 s on average, and 360 s without snapshots.

**An early estimate was too low.** The number of snapshots was agreed on with a
size of about 80 kB each, so 4 to 8 MB a run. That left out each sphere's
stress, which takes a third of the file. The real cost is below.

## Alternatives considered

- **YADE's `VTKRecorder`:** no code of our own. But the damage of a bond, which
  is what shows a crack, isn't in its files, they round positions, and they take
  three times the space.
- **`.npz`,** as DATA-5 chose for arrays: the simplest to write, and as small.
  But ParaView doesn't open it (APP-26).
- **HDF5,** DATA-5's fallback: VTK has a format in it. But nothing in the
  environment writes it, so the environment would change.
- **A fixed interval, set in each study:** simpler. But whoever writes the study
  would have to guess how many steps the test will take. That depends on the
  size of the spheres and on when the specimen breaks.
- **A snapshot at chosen strains:** the most natural for compression. But forge
  doesn't know what any plugin's strain is.
- **Stress in 32 bits:** a fifth less space. But DATA-5 asks for numbers to be
  written exactly.
- **Bond forces too:** at least a third more space, and no screen needs them
  yet. A sphere's stress already shows where the load goes.
- **The platens too:** they're no spheres, and their place shows from the
  spheres that they touch. To look at again when the window is built.
- **VTK from PyPI,** in the dev image: a newer version. But it takes 130 MB
  instead of 20, and the tests run inside YADE, which has loaded Ubuntu's VTK by
  then.

## Consequences

- **Every stored run is stale,** as decision 0029 planned. They already were,
  since 0032. The demo's ten runs are made again once, after the strain inside
  the specimen.
- **A run takes far more space:** 7 to 9 MB for M1's test, against 0.13 MB, and
  up to 15 MB for a test that keeps all 100.
  Going by the number of spheres, one of 50,000 would take 6 to 7 MB a snapshot,
  so up to 700 MB a run. That's an estimate, not a measurement. It makes
  freeing up space (`forge clean`, DATA-4) matter sooner.
- **A run takes about 8% longer,** counting the snapshots that are deleted on
  the way. The regression study went from 153 to 163 s on the Mac.
- **While a run goes on, files disappear.** Whoever follows one lists the folder
  again, and never sees a file half written: each is renamed into place.
- **The dev image grows by 0.15 GB,** and brings some of Qt with it, which VTK's
  package depends on.
- **Not checked yet: ParaView itself.** It reads these files with VTK's own
  reader, which the tests use. That ParaView opens one is shown at M2's end
  (APP-26). It isn't installed on the Mac today.
