# Plan: re-roll broken patches in the bumper with drupatch

**Spec:** docs/prd/drupatch-reroll.md

## Architectural decisions

Durable decisions that apply across all phases, in the PRD's words:

- **D1**: The bumper re-rolls patches after its `composer update`. It runs `drupatch:reroll --format json` through the Composer of the pinned engine.
- **D2**: drupatch runs only when this run changed the locked version of a package that has a patch.
- **D3**: Before drupatch runs, the bumper runs `composer install --no-plugins --no-scripts`, which fills `vendor/` and applies no patch.
- **D4**: A re-roll that merges cleanly replaces the patch file, and the candidate commits it.
- **D5**: Open regions, broken syntax, `refused by 2.x` or `unknown` have four effects. The package goes back on its previous pin. Each package that the run bumped and that depends on it, either way, goes back too. The bumper restores the patch files. The summary gets a `PATCH` note.
- **D6**: A `merged` verdict drops the declaration and the patch file. The bumper then refreshes the lock with `composer update --lock`, or with the full update of the hold. A drop and a hold on one package stop the run.
- **D7**: After any re-roll or drop, the bumper runs `composer patches-relock`.
- **D8**: The bumper reads the JSON report of drupatch alone. No report, an unknown verdict string, or a repointed declaration stops the bumper with a non-zero exit.
- **D9**: `tresbientech/drupal-patch-check` is in `require-dev` at an exact pin, allowed as a plugin, with `patch-directory` set to `patches`.
- **D10**: `composer()` bumps exact pins in `require-dev` the same way as pins in `require`.
- **D11**: The summary gets a `rerolled` or `dropped` row per patch, and a `PATCH` note per hold.
- **D12**: The README describes drupatch, the step that re-rolls and the hold, and fixes the patch count.
- **drupatch boundary**: the JSON document on stdout is remote data. The bumper reads `written`, `refused` and each `plan.patches` row (`source`, `version`, `verdict`, `result`). It validates what it reads.
- **Verdict strings**: `applies`, `merged`, `conflicts`, `unknown`. Broken syntax and `refused by 2.x` come from a row's `result.syntax_errors` and `result.fuzzy`.

---

## Phase 1: drupatch in the site's dev dependencies

**User stories**: 6, 7
**Decisions**: D9, D10, D12

### What to build

Require drupatch in `require-dev` at its newest release, allow the plugin, and set `patch-directory`. Lock it with the Composer of the pinned engine. Extend the bumper so that a `require-dev` exact pin moves like a `require` pin. The README section "What the repository holds" lists drupatch, and its patch count is two for Display Builder and UI Patterns.

### Acceptance criteria

- [ ] `python3 -m unittest discover -s build` passes. A new test covers a `require-dev` exact pin with a newer release in its line. The bumper rewrites the pin and adds a `bumped` row.
- [ ] `jq '.["require-dev"]["tresbientech/drupal-patch-check"], .config["allow-plugins"]["tresbientech/drupal-patch-check"], .extra["drupal-patch-check"]' composer.json` prints an exact version, `true` and `{"patch-directory": "patches"}`.
- [ ] `jq -r '.["packages-dev"][].name' composer.lock` lists `tresbientech/drupal-patch-check`, and `drupack composer validate --no-check-publish` reports that the lock is in sync.
- [ ] `grep -c drupal-patch-check README.md` is at least 1, and `grep -n 'four for Display Builder' README.md` prints nothing.

---

## Phase 2: clean re-roll end to end

**User stories**: 1, 5
**Decisions**: D1, D2, D3, D4, D7, D8, D11, D12

### What to build

After the lock update, the bumper compares the locked versions before and after. When a package with a declared patch moved, the bumper installs the locked tree with plugins and scripts off. It then runs the re-roll of drupatch in JSON. A clean re-roll stays in the tree, relock records its hash, and the summary gets a `rerolled` row. No report on stdout, or an unknown verdict string, stops the bumper. The README section "Pins" adds the step that re-rolls. The section "WordPal's patches" states that the bumper re-rolls the copies.

### Acceptance criteria

- [ ] `python3 -m unittest discover -s build` passes, with new tests for each case:
  - no patched package moved: the bumper skips the install, the drupatch call and the relock
  - clean re-roll: the patch file has the new text, relock ran, a `rerolled` row lists the package and file
  - drupatch prints no report: the bumper exits non-zero
  - an unknown verdict string: the bumper exits non-zero
- [ ] Live run in a scratch copy of the worktree, outside the repo, with the canvas patch from `870b7ca^` and canvas pinned at its release before 1.13.0. The bumper exits 0, and `git diff --stat` lists `patches/canvas-layer-node-name.patch` and `patches.lock.json` as changed. The phase report pastes the summary.
- [ ] `grep -n 'patches-relock' README.md` prints the step of the bumper that re-rolls, and `grep -n 'copy them again' README.md` prints nothing.

---

## Phase 3: hold a package whose patch will not re-roll cleanly

**User stories**: 2, 4
**Decisions**: D5, D11, D12

### What to build

When a patch comes back with open regions, broken syntax, `refused by 2.x` or `unknown`, the bumper puts its package back on the previous pin. It restores the patch file, deletes the `.conflict.patch`, and runs the lock update again. The summary gets a `PATCH` note with the package, the refused release and the reason. A patched package that is not an exact pin stops the run. The README section "Pins" describes the hold.

### Acceptance criteria

- [ ] `python3 -m unittest discover -s build` passes, with new tests for each case:
  - open regions: the pin is back on its old version and the patch file matches `HEAD`. No `*.conflict.patch` exists, the second lock update ran, and a `PATCH` note lists the reason
  - `broken syntax`, `refused by 2.x` and `unknown`: each produces the same hold
  - a hold and a clean re-roll in one run: one `PATCH` note and one `rerolled` row
  - a patched package declared with a range: the bumper exits non-zero
- [ ] `grep -n 'PATCH' README.md` describes the hold.

---

## Phase 4: drop a patch the release already holds

**User stories**: 3
**Decisions**: D6, D11

### What to build

On a `merged` verdict, the removal of the declaration from `composer.json` by drupatch stays. The bumper deletes the patch file, refreshes the lock hash with `composer update --lock`, runs relock, and adds a `dropped` row.

### Acceptance criteria

- [ ] `python3 -m unittest discover -s build` passes, with new tests:
  - `merged`: the declaration is absent from `composer.json`, the patch file is gone, the lock refresh and relock ran, and a `dropped` row lists the package
  - `merged` beside a hold in one run: the dropped package is not reverted
