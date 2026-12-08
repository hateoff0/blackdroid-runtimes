Runtime bundles and source for blackdroid 0.1.0.

- `blackdroid-mesa-0.1.0.tar.gz` — Mesa family
- `blackdroid-nvidia-0.1.0.tar.gz` — NVIDIA family
- `blackdroid-patches-0.1.0.tar.gz` — full source patch set (precondition, 31 patches, squashed patch, `set.toml`, rebuild script and documentation)
- `blackdroid-patches-0.1.0.patch` — the squashed patch alone
- `runtimes.toml` — catalog used by `bdroid runtime list/download`
- `SHA256SUMS` — checksums for every asset

Both bundles are built from Waydroid 1.6.3, base
`a33a5c0b31d89d6ce687381104b30aff4dd2d330`, the waydroid-nvidia 0.2.0 precondition,
and the `blackdroid-patches-0.1.0` series. The shared tree is
`3e15dde6cc1c20aa19a5fcad58286185dd55d008`.

Rebuild and check the source:

```sh
tar -xzf blackdroid-patches-0.1.0.tar.gz
cd blackdroid-patches-0.1.0
./rebuild.sh
```

GPL-3.0-or-later. Each archive is the patched Waydroid source tree; no Android images,
NVIDIA driver binaries or proprietary blobs. See the README for verification and
`patches/0.1.0/README.md` for the series and the manual procedure.
