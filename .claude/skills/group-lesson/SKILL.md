---
name: group-lesson
description: Build a group class page in content/group-classes/ from a title, date, time, location, and an ordered list of warm-ups and tasks, assembled from the section templates. Use when the owner says "group-lesson ..." or asks for a new group class plan.
---

# Group lesson

Input, in any order, e.g. `group-lesson Trailing and Tracking: Beginner 2 Jan 2pm Falcon Regional Park. heel lap, food toss recall game, dogs to the car, qa, trailing: runaways, tracking: scent pads, hotwash`:

- **Title**, as given.
- **Date and time.** Year: the next one that date falls in.
- **Location**: look it up below. A new one: ask for the pin, then add a row.
- **Sections**: the list, in that order. Match each to `sections/<name>.md` loosely ("qa" = `qa.md`, "dogs away" = `dogs-to-the-car.md`, "scent pad" = `tracking-scent-pads.md`).
- **Always** put `dogs-to-the-car` then `qa` right before the first trailing or tracking section (any `nose-work: true`), even when the owner didn't list them. Say so in the report.
- **Always** end with `hotwash`, listed or not.

Output: `content/group-classes/<yyyy-mm-dd>-<title-slug>.md`. `2027-01-02-trailing-and-tracking.md` is this skill's reference output.

## Locations

| Say | location | pin |
|:--|:--|:--|
| Falcon Regional Park | Falcon Regional Park, Eastonville Rd, Falcon, CO | 38.992088,-104.565126 |
| Lambert Rd | Off Lambert Rd, Falcon, CO | 38.980255,-104.577887 |

## Build

1. Fill `page.md`. Each `{...}` is an instruction; none survive in the output.
2. Paste each section's body (below its front matter) in order, `{n}` = its position. Use the section text as is: it's the owner's wording. Only the first section gets an arrival line ("When you show up, ...") if it lacks one; templates don't assume what came before.
3. **Core values**: paste `core-values.md` verbatim, every plan. Never tailor it; the owner changes it there, and in the print copy `../lessonplans/group/core-values-text.tex` (keep both the same).
4. **Intro and summary**: short, the owner's voice. If 2+ sections have `nose-work: true`, say trailing and tracking aren't the same job (a trailing dog follows a person, a tracking dog follows the exact path they walked) and link `/services/tracking-white-belt-to-black-belt/`.

## A section without a template

The owner describes it; ask (AskUserQuestion) only what's needed to write it. Then:

1. Write `sections/<name>.md`: front matter `flow:` (the flow-box label), `kind:` (`warm-up`, `task`, or `step`), and any of `terms:`, `bring:`, `behavior:` (a service slug: `<behavior>-white-belt-to-black-belt`), `nose-work:`. Body starts `### {n}. <Heading>`.
2. If it moves dogs or people, draw `layouts/_partials/class-diagrams/<name>.html` and use `{{< class-diagram "<name>" "caption" >}}`. Symbols and meanings are the print plans' (`../lessonplans/.claude/skills/group-diagram/SKILL.md`): white = in the training, filled = helping; gold star any reward, blue food, purple tossed food; flag; blue `k9-cd-wind` arrow for wind; dotted `k9-cd-toss` for anything thrown; dashed `k9-cd-press` only for leash pressure. Copy an existing partial for the `k9-cd-*` classes and marker; give each marker a unique id. A new symbol goes in `legend.html` too.
3. Owner's later edits to a section on a page: copy them back to its template, so the next plan gets them.

## Check

1. `python3 -m unittest discover tests`.
2. `hugo server` is usually already on :1313 (`ss -ltnp | grep 1313`; else start it in the background).
3. Screenshot desktop (1200 wide) and phone (390 wide) with headless `google-chrome --screenshot` into the scratchpad, and look at every diagram: no label on a shape, arrow, or other label.
4. Report the localhost URL and every guess. Don't commit unless asked; never push (a push deploys).
