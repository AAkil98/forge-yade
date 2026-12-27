# 0034. The window comes before the strain inside

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-27
- **Changes:** the order in decision 0029's point 2, and its point 3 on the
  trials on Windows; when the demo's ten runs are made again (0029 and 0033).
  The graphical interface's specification: §4.1, §4.5's question 1 and §5.4. The
  commit hook, and a new workflow, `app` (QUAL-5, QUAL-8)

## Context

Decision 0029 put two steps before the window: compression as a plugin, then
snapshots together with the strain inside the specimen. The window builds its
forms from the plugins and its picture from the snapshots. Both exist since
0032 and 0033.

The window doesn't need the strain inside, which is for calibration (APP-18). It
was early only so that the demo's ten runs would be made again once. On
2026-12-27 the project lead asked why the interface hadn't been started, and
then for the work on it to start.

## Decision

1. **The order is now:** the window, bending, the strain inside, the calibration
   part of the studies spec, then the Calibrate screen.
2. **The demo's ten runs are made again after the strain inside,** still once.
3. **The trials on Windows have to be answered before the window starts a study
   on Windows,** not before it's built. Until then it starts no engine there, so
   they can't change what's built.
4. **The window is built in three parts:** showing a simulation that has ended;
   starting a study and watching it; then its results.
5. **The first part reads only files whose contracts exist:** a run's directory,
   and `test.toml` for the names, units and axes of what the test measures.
   `forge list` is to give those later (APP-30). Until then the app has a copy of
   forge's table of units, and a test of forge's compares the two.
6. **What the first part shows, beyond §2.2 of the specification:**
   - one component of the stress at a time, as the snapshot holds it, so the app
     computes no stress of its own (APP-1). The scale is the same for the whole
     simulation, and as long in tension as in compression. It ends where 95% of
     the spheres are within it, in the fullest of nine snapshots, and says "or
     more";
   - movements drawn 5 or 20 times larger if the user asks, since a specimen that
     breaks at 0.6% strain hardly seems to move. What's chosen is always written
     above the picture;
   - the material's mark, *Given* (APP-3).
7. **The app's own tests run in its virtual environment:** before each commit
   that touches `app/`, on a computer that has it, and on GitHub's Linux, Mac and
   Windows machines, in a workflow of their own. `main` doesn't require that
   workflow. Requiring it changes the ruleset, which is the project lead's.
   forge's quick tier checks the rest of the app's code: lint, the names it may
   not hold, and that it imports none of forge's.

## Alternatives considered

- **The strain inside first,** as 0029 has it: the demo is up to date sooner, and
  the stiffness that the window shows would be the better one. But it puts off
  the one thing that people can see and use.
- **The window after the trials on Windows,** as 0029 has it: safer if they go
  badly. But they're about opening the engine, which the window's first part
  doesn't do.
- **Starting studies first, then looking at them:** closer to the order in which
  a user works. But it needs new commands and their contracts, and it couldn't
  be tried without something to look at.
- **The app's tests in the dev image:** one environment for everything. But it
  has another version of VTK and no Qt for Python, and the app has to be tested
  on the systems that it runs on (APP-7).

## Consequences

- There's a window to use now, on simulations made since 0033.
- `forge paper check demo` keeps failing until the ten runs are made again, now
  after bending.
- Until the strain inside exists, any stiffness is the one from the platens,
  about a third too low (measured on 2026-12-26: 1.87 GPa against 2.79 inside).
  The window's first part shows no stiffness.
- A commit that touches the app takes about 6 seconds longer, and its windows
  show for a moment.
- VTK 9.7.3 crashes if its sphere mapper is given radii in 64 bits, as snapshots
  hold them. The app gives it copies in 32 bits, only to draw.
- VTK's smoothing filter (FXAA) gave a black picture with Mesa, Linux's graphics
  drivers, so the app leaves it off.
- VTK crashes on a computer whose OpenGL is older than 3.2, as GitHub's Windows
  machines have. The app checks first, and says so. Its tests there use the
  software OpenGL that comes with Qt, so they show nothing about a real graphics
  chip on Windows.
