# Patch policy

This repository publishes the source behind each runtime bundle. The rules below keep
published sets trustworthy and make a new release predictable.

## Identity

The applied Waydroid **tree hash** is the identity. A set also records its base commit,
the waydroid-nvidia precondition and the ordered series in `set.toml`:

```toml
base = "a33a5c0b31d89d6ce687381104b30aff4dd2d330"
precondition = "0000-wdn-nvidia-integration.patch"
tree = "3e15dde6cc1c20aa19a5fcad58286185dd55d008"
squashed = "blackdroid-patches-0.1.0.patch"
```

The set name and the bundle ID are human-facing labels. The tree is what a bundle actually
contains; `patches.json` inside the bundle and `[patch_set]` in `runtime.toml` record it.

## Published sets are immutable

A published set does not change. Its name, files, checksums, base and tree are a contract.
This includes the numbered patches, the squashed patch, `set.toml` and `SHA256SUMS`.

A new tree, a rebase, a re-grouped series or a new presentation is a new
`blackdroid-patches-<release>` set. Never edit `patches/<version>/` after its release. A
correction folds into the patch it corrects when the next set is curated; it is not carried
as an iteration log.

## Shape

A set is self-contained:

| File | Meaning |
|---|---|
| `set.toml` | machine contract: schema 3, name, release, base, precondition, ordered series with feature IDs and versions, tree, squashed artifact, declared tests |
| `0000-…patch` | the waydroid-nvidia precondition, a plain diff applied as its own commit before the series |
| `0001…NNNN-…patch` | `git format-patch` output, applied with `git am -3` in `set.toml` order |
| `blackdroid-patches-<release>.patch` | the set squashed on top of the precondition commit; apply with `git apply -p1` |
| `SHA256SUMS` | integrity of the contract files: the precondition, the series, the squashed patch and `set.toml` |
| `bundle.toml` | the marker timestamp and expected `bundle_sha256` of the bundles this set produces |
| `rebuild.sh` | clones, applies and checks both the series and the squashed patch against `tree` |

The precondition and the WDN native-mounts layer are waydroid-nvidia code and stay
byte-identical to that release. Fixes to those layers are separate patches.

## Feature IDs and versions

Every series entry has a unique, stable feature ID and a version. The ID is the product
contract used by the runtime preflight and `patches.json`; the patch number is only its
position in this set. Renumbering or folding must not change the ID. The version increments
only when the runtime contract changes in a way the daemon depends on; a plain bug fix keeps
the version.

Current exceptions: `guest-mac = 2`, `data-image = 2`, `data-image-recovery = 2`. Every
other feature is version 1.

## External patches

An external patch is a change proposed by someone outside the maintainers: a bug fix, a
feature, a rebase or a test. It is welcome, but the published set is curated, not
append-only.

To propose one, open an issue or a pull request with:

- the exact base commit and the waydroid-nvidia precondition version;
- one `git format-patch` patch per feature, with a message that describes the final
  behavior rather than the debugging history;
- the feature ID (or a proposed one), the expected version and the tree hash after applying
  it to the current base;
- the test or live check that proves it, and what it was run against.

The contributor workflow is in [`CONTRIBUTING.md`](../CONTRIBUTING.md); use the
[patch proposal form](../.github/ISSUE_TEMPLATE/patch-proposal.yml) and the
[pull request template](../.github/PULL_REQUEST_TEMPLATE.md).

Acceptance is not automatic. A maintainer rebases the patch onto the current base, runs
`rebuild.sh` and the relevant tests, and records the new tree. The result ships as a new
set and a new bundle release. A PR never edits an already published set in place.

## Release checklist

1. Curate the set; record the exact base, precondition, series, feature versions, test
   declarations and tree.
2. `cd patches/<version> && sha256sum -c SHA256SUMS`.
3. `./patches/<version>/rebuild.sh` — the series and the squashed patch must both produce
   the recorded tree.
4. Build and check the bundles:
   `./patches/<version>/rebuild.sh --tree /tmp/waydroid-<version>` then
   `./scripts/build-bundle.py --tree /tmp/waydroid-<version> --set patches/<version> --out /tmp/release`.
   `bundle.toml` must already record the resulting `bundle_sha256` and `installed_at`; the
   script fails on a mismatch. See [`bundle-format.md`](bundle-format.md).
5. Build the source assets: `./scripts/build-source.sh <version>`.
6. Download the bundle assets and `runtimes.toml` into one directory, verify the catalog's
   `archive_sha256`/`bundle_sha256` and build the release sums:
   `./scripts/release-sums.sh <dir>`.
7. Tag `runtime-<version>`, upload every asset including `SHA256SUMS`, and verify a clean
   download with `sha256sum -c SHA256SUMS`.
8. Replace the catalog only when its bundle hashes are unchanged or the new bundle IDs are
   intentional. The source assets do not change the catalog.

The CI workflow performs steps 2–5 on every push and checks that the source archive and the
bundle archives rebuild reproducibly.

## Signing

`SHA256SUMS` is not signed yet. Transport is HTTPS and integrity is SHA-256; the catalog
records the archive hash and the inner bundle hash. If signing is added, the key, its
custodian and the verification command belong in this document before the first signed
release.
