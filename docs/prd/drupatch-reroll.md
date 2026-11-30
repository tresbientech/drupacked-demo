# PRD: re-roll broken patches in the bumper with drupatch

## Problem Statement

`build/upstream.py` moves every exact pin to its newest release each day. It never looks at the three patches in `patches/`. When a release breaks a patch, `composer install` fails in the GitHub build. Every candidate then fails until someone rebuilds the patch by hand.

canvas 1.13.0 rebuilt its minified bundle and broke `canvas-layer-node-name.patch`. Candidates failed from 2026-11-19 to 2026-11-22. No release shipped until commit 870b7ca rebuilt the patch.

## Solution

The bumper runs drupatch (`tresbientech/drupal-patch-check`) after it moves the pins. drupatch queries `api.tresbien.tech` about each patch on a package with a new locked version.

- A patch that drupatch re-rolls cleanly is rewritten, and the candidate contains it.
- A patch that the release already contains is dropped.
- When drupatch cannot re-roll a patch cleanly, its package stays at the old pin. The other bumps still ship.
- The summary lists each case. It becomes the candidate's commit message.

## Out of Scope

- Copying re-rolled patches back to the `patches/` directory of WordPal. The canvas patch of the demo already differs from the one of WordPal.
- Running `drupatch:check` in GitHub `build.yml` on branches.
- Changes to the shipped detection of drupatch. The verdict `merged` appears only when the fix is in the release verbatim, so a fix that shipped refactored gets `applies` or `conflicts`.
- A Renovate setup.
- Changes to drupatch itself.

## User Stories

1. As the site maintainer, I want  a bumper that re-rolls a patch that a new release broke, so that releases keep shipping without a hand rebuild.
2. As the site maintainer, I want  a bumper that leaves a package on its old pin when its patch cannot be re-rolled cleanly, so that the other bumps still ship.
3. As the site maintainer, I want  a bumper that removes a patch that the release already contains, so that the site stops having it.
4. As the site maintainer, I want  a commit message of the candidate that lists each re-roll, drop and hold, so that I can review what the bumper did to a patch.
5. As the site maintainer, I want  a bumper that stops when drupatch cannot reach its service, so that no candidate ships with patches that nobody checked.
6. As the site maintainer, I want drupatch installed among the dev dependencies of the site, so that I can run its check and re-roll by hand in my checkout.
7. As the site maintainer, I want  a bumper that moves the pin of drupatch, so that it stays current like every other pin.

## Implementation Decisions

D1. The bumper re-rolls patches after its `composer update`. It runs `drupatch:reroll --format json` through the Composer of the pinned engine. Evidence: `composer_update()` and `engine()` in `build/upstream.py`.

D2. drupatch runs only when this run changed the locked version of a package that has a patch. With no such change, the bumper makes no call to the service. Evidence: `locked_versions()` in `build/upstream.py`; the keys of `extra.patches` in `composer.json`.

D3. Before drupatch runs, the bumper runs `composer install --no-plugins --no-scripts`. This fills `vendor/` with drupatch and applies no patch. Composer loads installed plugins on its next call. composer-patches applies patches only on install and update events. Disabling every patcher instead throws "No patchers available" (`cweagans/composer-patches` `src/Patcher.php:113`). drupatch reads `composer.lock`, not `vendor/` (`src/Read/Site.php:189`).

D4. A re-roll that merges cleanly replaces the patch file, and the candidate commits it. drupatch reports each file that it wrote, with its path and status (`src/Render/Report.php:603`).

D5. A patch can come back with open regions, broken syntax, `refused by 2.x` or `unknown`. The bumper then restores the patch file and deletes any `.conflict.patch` beside it. It puts the package back on its previous pin. It does the same for every package that the run bumped and that requires it, or that its old release requires. Then it runs `composer update` again. The summary gets a `PATCH` note with the package, the refused release and the reason.
- Invariant: every patched package is an exact pin in `require`: canvas `1.13.0`, display_builder `1.0.0-beta10`, ui_patterns `2.0.23`.
- A patched package without an exact pin stops the run with an error, before the first update.
- A coupled package with a patch that drupatch dropped stops the run before any write.

D6. On a `merged` verdict, drupatch drops the declaration from `composer.json`, and the bumper deletes the patch file. That edit changes the content hash in `composer.lock`. With no hold in the run, the bumper refreshes the lock with `composer update --lock`. The full update of a hold refreshes it too. A package with both a dropped and a held patch stops the run before any write.

D7. After any re-roll or drop, the bumper runs `composer patches-relock` to record the new hashes in `patches.lock.json`. drupatch runs relock only in `add` and `upgrade` (`src/ManagerCommands.php:35`).

D8. The bumper reads the JSON report of drupatch alone, never its exit code or console text. drupatch prints no report when the service returned no answer. Three cases stop the bumper with a non-zero exit: no report, a verdict that is unknown to the bumper, and a declaration that drupatch pointed at another file. The bump step of the release job runs with `pipefail`, so that this exit fails the step and no candidate is pushed.

D9. `tresbientech/drupal-patch-check` goes into `require-dev` at an exact pin, with `allow-plugins` set to true. `extra.drupal-patch-check.patch-directory` is `patches`, so `drupatch:add` and `drupatch:pin` write into the existing directory. `hook` stays unset, and its default is off. The executable never contains drupatch, because Drupack builds with `composer install --no-dev` (portable-drupal `launcher/internal/build/build.go:117`).

D10. `composer()` bumps exact pins in `require-dev` the same way as pins in `require`. It reads `require` alone today (`build/upstream.py`, `composer()`).

D11. The summary gets one row per re-roll and per drop, with the action `rerolled` or `dropped`. A hold is a `PATCH` note (D5) beside the existing `HELD` and `MAJOR` notes. Evidence: `Summary` in `build/upstream.py`.

D12. The README changes as follows:
- "WordPal's patches" states that the patches started as copies of the ones of WordPal and that the bumper re-rolls them. The "copy again and relock" instruction goes.
- "Pins" adds the step that re-rolls, and the hold.
- "What the repository holds" lists drupatch in `require-dev`.
- The patch count is two for Display Builder and UI Patterns, not four.

### Considered options

- Check, then hold: run `drupatch:check` and hold every package with a conflicting patch. Lost because every broken patch would wait for a hand rebuild, which is the delay that this change removes.
- Check and fail fast: stop the bumper on a conflict. Lost because no release ships until a person acts.
- Dev tool only: drupatch in `require-dev`, run by hand. Lost because CI stays blind to broken patches.
- Install drupatch at bump time as a global plugin in a throwaway `COMPOSER_HOME`. This skips the install of D3, but the bumper would pin the version of drupatch itself, and a hand run would need a global install. The owner chose `require-dev`.

## Testing Decisions

A test feeds the bumper recorded drupatch output. It asserts on the files that the bumper leaves, the summary that it prints, and the order of its Composer steps. The order is behaviour here: relock runs last (R1), and a hold runs a second update.

Tests go in `build/test_upstream.py`, which copies the real pin files into a scratch tree. The tests replace `upstream.fetch` and `upstream.composer_update` in the same way as the `Bumper` case. The new subprocess calls get the same replacement.

Cases:

- no patched package moved: no drupatch call
- clean re-roll: patch file replaced, `rerolled` row, relock run
- open regions: patch file unchanged, no `.conflict.patch`, package back on its old pin, `PATCH` note
- `merged`: declaration and file gone, lock refreshed, `dropped` row
- drupatch prints no report: the bumper exits non-zero
- a `require-dev` exact pin bumped

## Further Notes

The 09:17 UTC upstream job checks out `main` and runs the bumper that it finds there. Once this merges into `main`, the next scheduled run uses it.

A re-rolled patch reaches a release with no human review. The only checks on it are the GitHub build and its conformance suite. No conformance case covers the label of canvas layers.
