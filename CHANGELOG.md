# Changelog

## Unreleased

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
