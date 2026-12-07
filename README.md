# blackdroid runtimes

Hash-verified Waydroid runtime bundles and the source patches behind them for
[blackdroid](https://github.com/hateoff0/blackdroid). Each release carries the `mesa` and
`nvidia` families for one Waydroid version.

## Install from the catalog

`bdroid` reads this repository's latest release catalog by default:

```sh
bdroid runtime list --available
bdroid runtime download blackdroid-nvidia-0.1.3
bdroid runtime install blackdroid-nvidia-0.1.3
bdroid runtime default blackdroid-nvidia-0.1.3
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
two never collide. Every release has these assets:

| Asset | Contains |
|---|---|
| `blackdroid-mesa-<version>.tar.gz` | stock Waydroid tree + the blackdroid patch set, Mesa modes |
| `blackdroid-nvidia-<version>.tar.gz` | patched Waydroid tree + the waydroid-nvidia host payload in `host/`, NVIDIA modes |
| `blackdroid-patches-<version>.tar.gz` | the source patch set: precondition, ordered series, squashed patch, `set.toml`, rebuild script and documentation |
| `blackdroid-patches-<version>.patch` | the squashed patch alone, for reviewing or applying the whole series |
| `runtimes.toml` | catalog read by `bdroid runtime list/download` |
| `SHA256SUMS` | SHA-256 of every asset in the release |

The source assets are informative and reproducible; they are not needed to install a bundle.
The bundles remain the tested runtime artifacts.

## Verify a download

```sh
sha256sum -c SHA256SUMS
```

The catalog records `archive_sha256` for the archive and `bundle_sha256` for the inner
`SHA256SUMS`; `bdroid runtime download` checks both before it extracts anything. The catalog is
not signed: transport is HTTPS and integrity is SHA-256. Point `--base-url` at your own mirror
if you do not want to trust this repository.

Inside a source archive, `sha256sum -c SHA256SUMS` checks the patch-set files themselves.

## Source and patches

The patch set for the current release is in
[`patches/0.1.3/`](patches/0.1.3/):

| | |
|---|---|
| Set | `blackdroid-patches-0.1.3` |
| Waydroid | 1.6.3 |
| Base | `a33a5c0b31d89d6ce687381104b30aff4dd2d330` |
| Precondition | waydroid-nvidia 0.4.0 integration patch |
| Series | 33 patches in `set.toml` order |
| Tree | `f1580544737e8bc9a2879748a89cc8c7deec8325` |

Both bundles are built from that tree. Rebuild and check it from the set directory:

```sh
./patches/0.1.3/rebuild.sh
```

The script clones Waydroid at the recorded base, applies the precondition and the series, and
checks the tree. It repeats the check with the squashed patch. See
[`patches/0.1.3/README.md`](patches/0.1.3/README.md) for the feature table and the manual
commands, and [`docs/patch-policy.md`](docs/patch-policy.md) for the immutability rules, the
meaning of feature IDs and how to propose a patch.

To rebuild the runtime bundles from that tree:

```sh
./scripts/prepare-host.py --out /tmp/wdn-host
./patches/0.1.3/rebuild.sh --tree /tmp/waydroid-0.1.3
./scripts/build-bundle.py \
  --tree /tmp/waydroid-0.1.3 \
  --set patches/0.1.3 \
  --host /tmp/wdn-host \
  --out /tmp/runtime-release
```

`prepare-host.py` downloads one pinned waydroid-nvidia release, checks its SHA256 and writes
the `host/` payload. The last command writes both families, their deterministic archives and
`runtimes.toml`.
The bundle layout, the manifest fields and the hash rules are in
[`docs/bundle-format.md`](docs/bundle-format.md).

## Contributing

Read [`CONTRIBUTING.md`](CONTRIBUTING.md) before proposing a patch. A published set is
immutable; a change targets the next set and goes through the
[patch proposal form](.github/ISSUE_TEMPLATE/patch-proposal.yml) and the
[pull request template](.github/PULL_REQUEST_TEMPLATE.md). Do not edit
`patches/0.1.3/` in place.

The bundles do not contain the patch files. Keeping one source artifact per release avoids
duplicating the same set in both families and leaves the tested archive hashes untouched.

## What is inside a bundle

An archive carries the patched Waydroid source tree (`waydroid/`, `runtime.toml`, `SHA256SUMS`,
`waydroid/patches.json`); an `nvidia` archive also carries `host/`, the waydroid-nvidia tools,
guest files and the vendor image zip. It is GPL-3.0-or-later. No NVIDIA driver binaries or
`libndk`/`libhoudini` blobs are included; blackdroid downloads those separately from their own
sources. Archives contain no user data.

## Versioning

A published patch set and its bundles are immutable. A new Waydroid or waydroid-nvidia base, a
new tree, or a materially different patch presentation gets a new `runtime-<version>` release
and a new set directory. Fixes fold into the patch they correct during curation; published
sets are not edited in place.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE) and [NOTICE](NOTICE). The bundled Waydroid source
keeps its own copyright and license notices; the waydroid-nvidia layers keep theirs.
