# Runtime bundle format

A runtime bundle is the installable Waydroid tree plus a manifest and two hashes. The content
identity is the **tree hash**, recorded in both `runtime.toml` and `waydroid/patches.json`.
The bundle ID is a human-facing label.

## Layout

```
blackdroid-<family>-<release>/
  runtime.toml
  SHA256SUMS
  waydroid/                 # patched Waydroid source, entry and Python tree
  waydroid/patches.json     # patch-set marker and feature versions
  host/                     # nvidia only: waydroid-nvidia host payload
```

There are no symlinks, no `..` components and no absolute paths. `waydroid/` is the runtime
tree the family boots. An `nvidia` bundle also carries `host/`: the waydroid-nvidia tools,
guest files, release bundle and vendor image that rootd runs for the NVIDIA modes. It is
assembled by `scripts/prepare-host.py` from a pinned waydroid-nvidia release. A legacy
nvidia bundle without `host/` stays valid, but only Mesa runs from it; the daemon refuses an
NVIDIA mode and names the missing payload. The two families (`mesa`, `nvidia`) share the
same Waydroid tree; they differ in `runtime.toml` and in `host/`.

## `runtime.toml`

Schema 2, for `blackdroid-mesa-0.1.0`:

```toml
schema_version = 2
id = "blackdroid-mesa-0.1.0"
family = "mesa"
waydroid_version = "1.6.3"
base = "a33a5c0b31d89d6ce687381104b30aff4dd2d330"
entry = "waydroid/waydroid.py"
python = "/usr/bin/python3"
bundle_sha256 = "b9cfa6ca…"          # sha256 of SHA256SUMS
modes = ["M"]
capabilities = ["multi-instance", "mesa"]
images = {"system" = "official-a13", "vendor" = "official-a13"}

[patch_set]
name = "blackdroid-patches-0.1.0"
tree = "3e15dde6cc1c20aa19a5fcad58286185dd55d008"
features = {"instance-cli" = 1, …}
```

The `nvidia` family adds:

```toml
[wdn]
version = "0.2.0"
precondition_sha256 = "e46e9ad8…"
```

`[wdn] version` must equal `host/VERSION`; the daemon refuses a runtime whose marker and
manifest disagree. `precondition_sha256` is the hash of the waydroid-nvidia integration
patch (the precondition), not of the payload.

`modes` currently uses the harness letters (`M` for Mesa; `A`–`G` for NVIDIA) because the
0.1.0 bundles were built by the harness. The daemon translates them into product renderer
names. This is part of the published format; do not rename the letters in an existing bundle.

`runtime.toml` is **not** covered by `SHA256SUMS`: it contains `bundle_sha256`, which is the
hash of `SHA256SUMS`, so including it would be circular. The manifest is the trusted
description of the payload; the installer checks it against the catalog and the payload.

## `waydroid/patches.json`

Schema 1. The canonical fields, in order:

```json
{
  "schema_version": 1,
  "set": "blackdroid-patches-0.1.0",
  "release": "0.1.0",
  "waydroid_version": "1.6.3",
  "base": "a33a5c0b31d89d6ce687381104b30aff4dd2d330",
  "tree": "3e15dde6cc1c20aa19a5fcad58286185dd55d008",
  "features": {"instance-cli": 1, "guest-mac": 2, …},
  "precondition_sha256": "e46e9ad8…",
  "source": "https://github.com/waydroid/waydroid.git",
  "installed_at": "2026-11-26T18:22:40Z",
  "wdn_version": "0.2.0"
}
```

`installed_at` records when the marker was generated. It is metadata, but it is part of the
hashed payload: changing it changes `SHA256SUMS`, `bundle_sha256` and the archive. A set that
pins a published bundle records the timestamp in `bundle.toml`:

```toml
schema_version = 1
installed_at = "2026-11-26T18:22:40Z"
bundle_sha256 = {"mesa" = "b9cfa6ca…", "nvidia" = "3d19c7f1…"}
```

`build-bundle.py` uses that timestamp and fails if the resulting `bundle_sha256` does not
match. This is what makes the 0.1.0 payload reproducible. Older sets use one string for
`bundle_sha256`; that works while both families carry the same `waydroid/` payload. From the
first release with an nvidia `host/` payload the two hashes differ, so a published set pins
a table keyed by family.

## `SHA256SUMS` and `bundle_sha256`

`SHA256SUMS` covers every file under `waydroid/`, including `waydroid/patches.json`, as
`<sha256>  waydroid/<path>`, sorted by path; in an nvidia bundle it covers every file under
`host/` too. It does **not** cover `runtime.toml` or itself.
`bundle_sha256` is `sha256(SHA256SUMS)`; the catalog and `runtime.toml` record it.

The installer checks:

1. every listed path stays inside the bundle and is a regular file;
2. every payload file is listed;
3. `bundle_sha256` matches `SHA256SUMS`;
4. `patches.json` agrees with `[patch_set]` and the catalog (`tree`, set, Waydroid version,
   feature versions);
5. the required minimum feature versions are present.

## Archive normalization

`build-bundle.py` writes a deterministic `.tar.gz`:

- entries sorted by path;
- `uid`/`gid` 0, empty owner names;
- entry `mtime` 0;
- gzip `mtime` 0;
- symlinks rejected.

The originally published 0.1.0 archives were produced before this normalization and carry a
gzip timestamp. Rebuilding them gives the same file list, `SHA256SUMS`, `runtime.toml` and
`bundle_sha256`, but a different archive SHA-256. The catalog's `archive_sha256` always
describes the published bytes; use `bundle_sha256` to compare content.

## Build

From the repository root:

```sh
./scripts/prepare-host.py --out /tmp/wdn-host
./patches/0.1.2/rebuild.sh --tree /tmp/waydroid-0.1.2
./scripts/build-bundle.py \
  --tree /tmp/waydroid-0.1.2 \
  --set patches/0.1.2 \
  --host /tmp/wdn-host \
  --out /tmp/runtime-release
```

`prepare-host.py` downloads the pinned waydroid-nvidia release assets (or reuses a cache),
checks their SHA256, and writes the `host/` payload with the private-root/install-only
patch applied. `build-bundle.py` refuses an nvidia bundle without `--host`, and refuses a
payload whose `VERSION` differs from `[wdn] version` in `set.toml`.

`rebuild.sh` clones Waydroid at the recorded base, applies the precondition and the series,
checks both the series and the squashed patch against `tree`, and writes the clean tree. The
build script generates `patches.json` from `set.toml`, recomputes the tree hash and refuses a
mismatch.

Output:

```
/tmp/runtime-release/
  bundles/blackdroid-mesa-0.1.0/
  bundles/blackdroid-nvidia-0.1.0/
  blackdroid-mesa-0.1.0.tar.gz
  blackdroid-nvidia-0.1.0.tar.gz
  runtimes.toml
```

To check a published bundle against the source, extract its `waydroid/` directory (with
`patches.json`) and run the script without `--set`:

```sh
./scripts/build-bundle.py --tree /tmp/published/waydroid --out /tmp/check
```

It reads the marker, verifies the tree, and reports the `bundle_sha256`; compare it with the
catalog/release.

## Catalog

`runtimes.toml` is schema 1. Each `[[runtimes]]` entry records:

| Field | Meaning |
|---|---|
| `id` | `blackdroid-<family>-<release>` |
| `family` | `mesa` or `nvidia` |
| `waydroid_version` | from `patches.json` |
| `features` | inline feature map, same as `patches.json` |
| `tree` | applied tree hash |
| `modes` | harness letters, translated by the daemon |
| `size` | archive bytes |
| `bundle_sha256` | sha256 of the bundle's `SHA256SUMS` |
| `archive` | archive filename relative to the catalog base |
| `archive_sha256` | sha256 of the archive file |

`bdroid runtime download` checks `archive_sha256` while downloading and `bundle_sha256` after
extraction. The catalog is not signed; transport is HTTPS and integrity is SHA-256.

## Release flow

1. build the verified tree and both bundles;
2. check the `bundle_sha256` against `patches/<version>/bundle.toml`;
3. build the source assets with `scripts/build-source.sh <version>`;
4. put the archives, catalog and source assets in one directory and run
   `scripts/release-sums.sh <dir>`;
5. tag `runtime-<version>`, upload every asset including `SHA256SUMS`;
6. verify a clean download with `sha256sum -c SHA256SUMS`.
