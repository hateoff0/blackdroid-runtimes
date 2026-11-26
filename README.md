# blackdroid runtimes

Hash-verified Waydroid runtime bundles for [blackdroid](https://github.com/hateoff0/blackdroid).
Each release carries the `mesa` and `nvidia` families for one version.

## Install from the catalog

`bdroid` reads this repository's latest release catalog by default:

```sh
bdroid runtime list --available
bdroid runtime download blackdroid-nvidia-0.1.0
bdroid runtime install blackdroid-nvidia-0.1.0
bdroid runtime default blackdroid-nvidia-0.1.0
```

`download` is unprivileged and fills `~/.local/share/bdroid/cache/runtimes`; `install` is the
rootd step. Use `runtime use <instance> <id>` to bind one guest instead of the default. A local
bundle directory still works offline with `bdroid runtime install ./bundle`.

If your build predates the default catalog, pass the release base explicitly:

```sh
bdroid runtime list --base-url https://github.com/hateoff0/blackdroid-runtimes/releases/latest/download
```

## Release assets

Tags use `runtime-<version>`; package releases in the main repository use `v<version>`, so the
two never collide.

| Asset | Contains |
|---|---|
| `blackdroid-mesa-<version>.tar.gz` | stock Waydroid tree + the blackdroid patch set, Mesa modes |
| `blackdroid-nvidia-<version>.tar.gz` | waydroid-nvidia tree + the blackdroid patch set, NVIDIA modes |
| `runtimes.toml` | catalog read by `bdroid runtime list/download` |
| `SHA256SUMS` | SHA-256 of both archives |

Verify a download by hand:

```sh
sha256sum -c SHA256SUMS
```

The catalog records `archive_sha256` for the archive and `bundle_sha256` for the inner
`SHA256SUMS`; `bdroid runtime download` checks both before it extracts anything. The catalog is
not signed: transport is HTTPS and integrity is SHA-256. Point `--base-url` at your own mirror
if you do not want to trust this repository.

## What is inside

An archive is the patched Waydroid source tree: `waydroid/`, `runtime.toml`, `SHA256SUMS`, and
`waydroid/patches.json`. It is GPL-3.0-or-later. No Android images, NVIDIA driver binaries, or
`libndk`/`libhoudini` blobs are included; blackdroid downloads those separately from their own
sources. Archives contain no user data.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE). The bundled Waydroid source keeps its own copyright
and license notices.
