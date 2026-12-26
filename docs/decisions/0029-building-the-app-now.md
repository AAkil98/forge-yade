# 0029. The app is built from now on

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-26
- **Changes:** replaces point 6 of decision 0023. It overrides §12 of the
  project spec, and what RISK-6 says about G6, until that spec is updated. It
  changes the graphical interface's specification: its status and §5.4 (ROAD-3)

## Context

Decision 0023 and the project spec's §12 rule out building anything for G6
before M4, the first calibrated material. The reason given was that an interface
built first would put a simple face on a material that isn't calibrated: M1's is
1.8 times too strong.

Three things have changed since:

- The graphical interface's specification is agreed. In it, the app is for
  people who bring materials of their own, and every material shows whether
  anything has checked it (APP-3, APP-4). So an uncalibrated one can't pass for
  a calibrated one.
- M2's purpose is now the app (decision 0028).
- On 2026-12-26 the project lead asked to start coding, with the studies spec
  after the interface.

The project spec isn't to be edited until the project lead says so. Its text
will therefore disagree with what's being built for a while.

## Decision

1. **Building starts now,** from `docs/spec/graphical-interface.md`, for version
   1 only.
2. **In this order.** Each step is one or more units, approved one at a time:
   1. compression becomes a plugin, starting with the plugin's contract
      (APP-38);
   2. snapshots of the specimen, and the strain inside it;
   3. the window: running a study, watching the specimen and its curve, and
      reading the results;
   4. bending, as the second plugin;
   5. the calibration part of the studies spec, then the Calibrate screen.
3. **The trials on Windows run alongside step 1,** and are answered before step
   3 starts. Steps 1 and 2 stay inside the engine, so they don't depend on
   them.
4. **The rest of the studies spec waits** until the interface is complete.
5. **Until the project spec is updated, the edits listed in section 6 of the
   interface's specification count as made,** once the unit that needs one has
   been approved. Everything else in the project spec holds as written.
   Contracts still come before code (ARCH-10).

## Alternatives considered

- **Wait for M4,** as 0023 says: a calibrated material first. But calibrating
  is one of the things that the app is for, and people who bring their own
  materials don't need ours.
- **Update the project spec first:** the two would never disagree. The project
  lead prefers to update it once, when it's clear which edits it needs.
- **The window first:** something to see sooner. But its forms are built from
  the plugins' settings, and its picture from the snapshots, so part of it would
  be built twice.
- **The whole studies spec after the interface:** version 1 includes
  calibration, and two of its questions belong to that spec: how far CPM's rule
  holds, and what to do if bending comes out wrong.

## Consequences

- Nothing can be seen in a window before step 3.
- Bending is measured with the real plugin, so no throwaway trial is needed.
- If the Windows trials go badly, how the engine is opened there changes. The
  plugins and the snapshots don't.
- Steps 1 and 2 change the simulation code, so M1's stored runs become stale.
  They're kept, and the demo paper's ten are made again once, after step 2.
- RISK-6 loses one of its limits, "nothing built for G6 before M4". What's left
  is one version, one step and one unit at a time. Its rating is for the
  project lead to set when the project spec is updated.
- M1 stays open, for its spec update only, while M2 is being built.
