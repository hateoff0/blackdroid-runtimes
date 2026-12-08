# Changelog

## Unreleased

## 0.1.3 — 2026-12-08

- Release tags now use `v<version>` in both repositories; the published `runtime-0.1.0` tag
  is renamed to `v0.1.0`. Versions `0.1.1` and `0.1.2` were never published, so `0.1.3`
  follows `0.1.0` and supersedes both.
- Add `blackdroid-patches-0.1.3` and the 0.1.3 bundles. Patch 0013 now writes one shortcut
  per instance, `waydroid-<name>.<pkg>.desktop`, with `bdroid app launch <name> <pkg>` in
  `Exec` (and `bdroid app intent` for intents), removes only this instance's entries, and
  drops a legacy shared entry only when its icon proves this instance wrote it last. Tree
  `f1580544737e8bc9a2879748a89cc8c7deec8325`; `bundle.toml` pins mesa `89f9c72a…` and nvidia
  `b304f33d…`; the archives are `853aa12d…` (309,400 bytes) and `a90151e1…`
  (286,351,084 bytes).
- Add `blackdroid-patches-0.1.2` and the 0.1.2 bundles. The nvidia bundle carries the
  waydroid-nvidia 0.2.0 host payload in `host/` (tools, guest files, vendor image), so
  blackdroid needs no `waydroid` or `waydroid-nvidia` host package. The new
  `private-vendor-state` patch reads the gated vendor-image record from the private root.
  Tree `b0b8c32f6260061c073818cd42ee023b4559b1d4`; the payload is assembled by
  `scripts/prepare-host.py` from hash-pinned waydroid-nvidia assets.
- `build-bundle.py` takes `--host` for an nvidia set that declares `wdn_version`, checks
  `host/VERSION`, and covers `host/` in the bundle `SHA256SUMS`. Legacy nvidia sets without
  a payload are still reproducible.

- Mesa bundles no longer inherit `nvidia_*` keys from the base cfg or write NVIDIA
  defaults: the runtime reads its own `runtime.toml` family and leaves Mesa instances
  on the stock renderer. The fix is in `blackdroid-patches-0.1.1`; 0.1.0 stays immutable.

- Add `CONTRIBUTING.md`, a patch proposal issue form and a pull request template for
  external patch proposals.

## 0.1.0 — 2026-11-26

First runtime release.

- `blackdroid-mesa-0.1.0` and `blackdroid-nvidia-0.1.0` bundles for Waydroid 1.6.3, built
  from base `a33a5c0b31d89d6ce687381104b30aff4dd2d330`, the waydroid-nvidia 0.2.0
  precondition and the `blackdroid-patches-0.1.0` series (31 patches). Both bundles share
  tree `3e15dde6cc1c20aa19a5fcad58286185dd55d008`.
- `runtimes.toml` catalog and release `SHA256SUMS`.
- Source assets added on 2026-12-01: `blackdroid-patches-0.1.0.tar.gz` (precondition,
  series, squashed patch, `set.toml`, rebuild script and documentation) and the standalone
  squashed patch. The bundles are byte-identical to the existing 0.1.0 assets; adding the
  source did not change the catalog or either archive.
- `patches/0.1.0/` and `docs/patch-policy.md` describe the set, its checks and how a new
  set is proposed. `bundle.toml` pins the marker timestamp and the expected bundle hash.
- `docs/bundle-format.md` and `scripts/build-bundle.py` rebuild both families from a verified
  tree. The 0.1.0 payload reproduces `runtime.toml`, `SHA256SUMS` and `bundle_sha256`
  `b9cfa6ca…`; the deterministic archive differs from the published 0.1.0 bytes only in the
  gzip timestamp, which predates the normalization.
