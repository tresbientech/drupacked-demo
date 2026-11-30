# Drupacked Demo

Drupacked Demo is Drupal CMS on the recipe named Mercury Demo, with WordPal and Agent
Access, packed as one executable by [Drupack](https://github.com/tresbientech/drupack).

This repository is a complete site repository. It builds, tests and releases
the site through Drupack's reusable GitHub workflow, and bumps its own pins.

## Install

The install script puts the latest release into the current directory:

```sh
curl -fsSL https://github.com/tresbientech/drupacked-demo/releases/latest/download/install-drupacked-demo.sh | sh
./drupacked-demo
```

On Windows, in PowerShell:

```powershell
irm https://github.com/tresbientech/drupacked-demo/releases/latest/download/install-drupacked-demo.ps1 | iex
.\drupacked-demo.exe
```

A release has these builds:

- Linux, on amd64 and arm64, each for glibc and musl
- macOS, on arm64 and amd64
- Windows, on amd64

[Drupack's README](https://github.com/tresbientech/drupack#readme) covers what
the executable does once it runs.

## The static export

`composer.json` turns Drupack's static listener on under `extra.drupack.static`.
When the build uses a Drupack release that has the listener, the executable
serves the Tome export on the site's port plus one. That is 7226 by default,
beside Drupal on 7225. `./drupacked-demo export` writes the export. The static
port serves it, and `/search` stays live, the one `dynamic` path. Until the
Drupack pin in `.github/workflows/build.yml` points to such a release, the
executable serves Drupal alone.

## What the repository holds

- `composer.json` and `composer.lock`, the site's Composer project
- `drupack.yml`, the site contract
- `recipes/drupacked_demo_site`, the recipe that a first start installs
- `agent-access.php`, the settings that the generated `settings.php` requires last
- `patches/`, applied by `cweagans/composer-patches`
- `tresbientech/drupal-patch-check` in `require-dev`, which checks and re-rolls
  those patches. Drupack builds with `--no-dev`, so the executable never
  contains it.
- `tests/`, conformance cases that the build runs after Drupack's own
- `.github/workflows/build.yml`, which calls Drupack's `build.yml` at a Drupack tag
- `build/upstream.py`, the bumper, with its tests beside it
- `.gitea/workflows/`, the release job and the mirror

## Build

A tag push on GitHub builds the executables, runs the conformance suite on
them and publishes a release. A dispatch of the same workflow builds and tests
a branch, and publishes nothing.

A local build is one command in Drupack's job image. `VERSION` is the Drupack
tag that is set in `.github/workflows/build.yml`. The build packs the Linux
targets alone, so `--platform` lists them:

```sh
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD:/site" -w /site \
    ghcr.io/tresbientech/drupack-build:VERSION \
    drupack-build --site . --platform linux-amd64 --output dist
```

## Release

The repository is canonical on a Gitea forge and mirrored to GitHub.
`.gitea/workflows/upstream.yml` cuts every release there, each day at 09:17 UTC
and on dispatch:

1. `build/upstream.py` moves each pin to its newest version inside its line.
2. The job commits the bump to a candidate branch and pushes it to GitHub.
3. GitHub builds and tests the candidate.
4. On a green run the job pushes `main` and a version tag. The mirror copies
   both to GitHub, and there the tag run publishes the release.

A dispatch with `release` skips the bump and releases `main` as it is.
A dispatch with `dry_run` prints the bump and pushes nothing.

A version is `YEAR.MONTH.N`, such as `2026.10.1`. `N` counts the month's
releases from 1.

## Pins

`build/upstream.py` bumps:

- the Drupack tag in `.github/workflows/build.yml`, to Drupack's latest release
- the Node release in `drupack.yml`, inside its major line
- each exact Composer pin, inside its major line and at its stability or better
- the lock, with that Drupack release's `drupack composer update`
- each patch on a package with a new locked version, with
  `composer drupatch:reroll`

To re-roll patches, the bumper installs the locked tree with plugins off, so that
no patch is applied. The bumper then queries drupatch about each patch:

- A patch that still applies stays as it is.
- A clean re-roll that the service verified replaces the patch file, and
  `composer patches-relock` records its new hash.
- A patch that the new release already contains is deleted with its declaration.

drupatch sends the patches to `api.tresbien.tech`.

On any other answer, the package is held:

- The bumper puts its pin back on the old release.
- Its patch files stay byte for byte as they were.
- The lock is updated again.
- Each package that the run bumped goes back with it when it requires the held
  package. It also goes back when the old release of the held package requires it.

The summary has a `PATCH` note with the patch and the reason. On its next run, the
bumper retries the bump to that release. To rebuild a held patch by hand, run
`composer drupatch:reroll` in a checkout on the new release. Then decide the
open regions that it leaves.

A run stops, and the release job pushes nothing, when:

- a patched package has no exact pin
- drupatch prints no report
- drupatch returns a verdict that is unknown to the bumper
- drupatch judged a moved patch on another release, or not at all
- drupatch pointed a declaration at another file
- a package that goes back contains a patch that drupatch dropped

The bumper reports a new major and leaves it alone. `HOLDS` in the script lists
each package that stays at its pin, with the breakage that a newer release
brings.

```sh
python3 build/upstream.py              # bump the working tree, print the summary
python3 -m unittest discover -s build  # the bumper's tests
```

A site on GitHub alone can use Renovate in place of this script.
[Drupack's guide](https://github.com/tresbientech/drupack/blob/main/docs/build-your-site.md#keeping-the-pins-current)
shows its configuration.

## WordPal's patches

The demo contains the WordPal target for Display Builder. It is not installed.
`patches/` contains the patches that the usage guide of WordPal lists. They
started as copies of the `patches` directory of WordPal. The bumper re-rolls
them when a release breaks one:

- two for Display Builder and UI Patterns, which the target needs
- one for Canvas, which shows the label of each layer in the Layers panel

composer-patches applies them, and `patches.lock.json` records each one's
SHA-256. Patches that dependencies declare stay unapplied.

## License

GPL-2.0-or-later, as Drupal.
