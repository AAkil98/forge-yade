# 0039. The window shows a study's results

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-30
- **Changes:** the app, which gains a page and three files: `results.py`,
  `results_page.py` and `curves.py`. No requirement, no format and no command of
  forge changes

## Context

This is the third part of decision 0034's window, after watching a simulation and
running a study. The interface's specification, §2.2, asks for every specimen's curve,
then each variation's mean and scatter. `forge results --json` gives the numbers
(decision 0038).

## Decision

1. **One picture has every specimen's curve,** and a table below it has a row for each
   variation, with its specimens under it. A click on a curve opens that specimen, and
   *Back to the results* returns.
2. **The means and the scatter are forge's.** The app only turns them into the units
   that the test shows (APP-1). A mean is written to the decimal of its scatter, such as
   7.05 ± 0.37, and the page says that ± is the standard deviation. With one specimen
   it says *no scatter*, never ± 0.
3. **What was left out is said in words:** how many specimens failed, weren't run yet, or
   were made by an earlier version of forge. If something is missing, a button opens the
   dialog that starts the study. It starts nothing by itself.
4. **Current results only** (the project lead, 2026-12-29). If all the simulations are from
   an earlier version, the page says so instead of showing an empty picture.
5. **A colour for each variation, up to eight,** in the fixed order of the palette that
   the app's theme follows. With more, no colour is used twice: all the curves are
   grey, and the variation that's chosen in the table has the colour.
6. **Choosing a row brings its curves to the front** and leaves the others grey. Pointing
   at a curve says whose it is and what it came to.
7. **A study that ends doesn't change the page.** It offers *Show the results*, and the user
   goes on watching until then. A study that runs doesn't take the page over either.
8. **If the user moves on while forge works the results out,** the window forgets them, but
   lets forge's command finish, so that it writes them whole.

## What it was based on

Tried on 2026-12-30, on the Mac, with the real window and the real forge, on
`m1-regression` cut down to four specimens of each of its three variations, in a
temporary data store. The results showed 2.5 s after *Open*, 1.5 s of which is forge's
command. Pictures were taken in light and in dark.

The page was also tried with the 300 specimens of the largest study in the data store,
which was only read:

| | Time |
|---|---|
| reading the curves | 1.0 s |
| drawing them | 0.3 s |
| marking the curve under the mouse | 0.03 s |
| bringing one to the front | 0.4 s |

Two things made it slow at first, and shape the code:

- **Line thickness:** 312 curves took 0.05 s to draw with a thin line and 0.7 s with one
  twice as thick. So up to 24 curves are thick, and more are thin.
- **Drawing all of them again** for each move of the mouse took 0.4 s. Only those that
  change are drawn again.

24 faults were put into the code on purpose. The tests caught 20. The other four needed
more tests, which catch them now: a click with the right button, a curve that's marked
from any distance, colours that stay light when the computer goes dark, and a table
without room for its rows.

Three more things came out on the way. In a small window the table's last rows were cut
off, which GitHub's Mac and Windows showed first. With long names, the text below the picture took
a second line as soon as the user pointed at a curve, and the picture shrank away from
the mouse. The page now keeps room for the longest text. And the computer's own mouse
could disturb the tests while it passed over their windows. They no longer depend on
where it is.

The app's tests now fail on any warning from Qt too, but for one that only GitHub's Mac
gives.

## Alternatives considered

- **A band for each variation, from its mean curve and scatter:** calmer with many
  specimens. But averaging curves that break at different strains makes a curve that no
  specimen had, and the app would compute it (APP-1).
- **A picture for each variation:** no colour needed. But comparing them is what the
  study is for.
- **Fewer points for each curve:** faster still. But a sudden drop could go missing, and
  it's fast enough without.
- **More than eight colours, or the same ones again:** two variations would look alike.
- **The results open by themselves when the study ends:** one click less. But it would take
  away the specimen that the user is watching.

## Consequences

- **A study can be followed from its start to its results without a terminal,** on a Mac
  or on Linux.
- **Variations have forge's names,** such as `material.eps_crack_onset=0.0003`. They're
  exact but not friendly.
- **`forge results` on a study of hundreds wasn't timed.** The times above are the app's
  own.
- **Not there yet,** of what §2.2 asks for:
  - results from an earlier version, marked as such (APP-23). That's the next unit;
  - the lab's numbers beside the simulations': forge has no format for them yet;
  - opening a specimen in ParaView, *Export*, the report, *Use in a paper* and
    *Calibrate from this*;
  - Windows (decision 0034): the app says there that it can't open results yet.
