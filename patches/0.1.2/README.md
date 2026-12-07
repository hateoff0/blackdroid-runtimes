# blackdroid-patches 0.1.2

Source patch set for the `runtime-0.1.2` Waydroid bundles. The `mesa` and `nvidia`
bundles share this tree; they differ only in the runtime manifest and GPU family.

| | |
|---|---|
| Set | `blackdroid-patches-0.1.2` |
| Waydroid | 1.6.3 |
| Base commit | `a33a5c0b31d89d6ce687381104b30aff4dd2d330` |
| Precondition | `0000-wdn-nvidia-integration.patch` (waydroid-nvidia 0.2.0, a plain diff) |
| Series | `0001` … `0032` (`git format-patch`, applied in `set.toml` order) |
| Squashed patch | `blackdroid-patches-0.1.2.patch`, on top of the precondition commit |
| Applied tree | `b0b8c32f6260061c073818cd42ee023b4559b1d4` |
| Bundle marker | `bundle.toml`: `installed_at` and `bundle_sha256` of the bundles |

The tree hash is the identity. A bundle that records this tree contains exactly these
changes, regardless of the release label.

## Rebuild and verify

```sh
./rebuild.sh
```

The script clones Waydroid at the recorded base, applies the precondition as its own
commit, applies `0001…0032` with `git am -3`, and checks the resulting tree. It then
resets to the precondition, applies the squashed patch, and checks that tree too. Both
must equal `set.toml`'s `tree`.

Use a mirror or a local checkout when you do not want to clone from GitHub:

```sh
WAYDROID_REPO=/path/to/waydroid.git ./rebuild.sh
```

The equivalent manual series is:

```sh
git clone https://github.com/waydroid/waydroid.git
cd waydroid
git checkout a33a5c0b31d89d6ce687381104b30aff4dd2d330
git apply /path/to/0000-wdn-nvidia-integration.patch
git add -A && git commit -m 'precondition: 0000-wdn-nvidia-integration.patch'
for patch in /path/to/00[0-3][0-9]-*.patch; do
  case "$(basename "$patch")" in 0000-*) continue ;; esac
  git am -3 "$patch"
done
git rev-parse HEAD^{tree}   # b0b8c32f6260061c073818cd42ee023b4559b1d4
```

The squashed form is the same precondition followed by:

```sh
git apply /path/to/blackdroid-patches-0.1.2.patch
git add -A
git write-tree              # b0b8c32f6260061c073818cd42ee023b4559b1d4
```

`set.toml` is the canonical order and the machine-readable contract. Do not apply the
squashed patch to the stock base: it starts after the precondition commit.

## Build a runtime bundle

From the repository root:

```sh
./patches/0.1.2/rebuild.sh --tree /tmp/waydroid-0.1.2
./scripts/build-bundle.py \
  --tree /tmp/waydroid-0.1.2 \
  --set patches/0.1.2 \
  --out /tmp/runtime-release
```

The second command generates `patches.json` from `set.toml`, checks the tree again, and
writes both families, their archives and `runtimes.toml`.
`bundle.toml` pins the marker timestamp and the expected `bundle_sha256`; the build fails if
the payload does not reproduce it. The full format and verification rules are in
`docs/bundle-format.md` in the repository; that file is not part of this archive.

## Series

| # | Feature | Ver | What the patch is |
|---:|---|---:|---|
| 01 | `instance-cli` | 1 | `-n NAME` and single-point instance parameterization |
| 02 | `instance-lxc` | 1 | per-instance LXC container, config dir, `config_nodes` and state |
| 03 | `instance-network` | 1 | per-instance bridge, subnet, leases and daemon bus |
| 04 | `instance-binder` | 1 | per-instance session bus and binder domains |
| 05 | `bugreport-instance` | 1 | bugreport archives the selected instance |
| 06 | `nft-per-bridge` | 1 | one nft table per bridge |
| 07 | `wdn-native-mounts` | 1 | WDN native-mounts layer and its per-instance `config_nodes` fix |
| 08 | `nvidia-inherit` | 1 | inherit the host NVIDIA deployment at `init -n` |
| 09 | `instance-images` | 1 | share base images without letting a named instance fetch |
| 10 | `guest-mac` | 2 | unique 40-bit guest MAC per instance |
| 11 | `instance-stop` | 1 | graceful and idempotent stop |
| 12 | `private-root` | 1 | private Waydroid root |
| 13 | `app-shortcuts` | 1 | per-instance application shortcuts |
| 14 | `cgroup-limits` | 1 | per-instance cgroup limits |
| 15 | `subnet-pool` | 1 | host-wide pool and its expansion to 4350 /24s |
| 16 | `bridge-alias` | 1 | short bridge alias for long instance names |
| 17 | `guest-identity` | 1 | per-instance guest identity |
| 18 | `user-data` | 1 | honor the recorded `waydroid.user_data` |
| 19 | `image-lock` | 1 | serialise image writes across Waydroid roots |
| 20 | `display-overrides` | 1 | per-instance width, height and density |
| 21 | `data-image` | 2 | optional fixed-size user data image |
| 22 | `systemd-units` | 1 | per-instance container and session units |
| 23 | `vendor-image-symlink` | 1 | accept the gated vendor image through a symlink |
| 24 | `config-lock` | 1 | serialise instance config updates |
| 25 | `io-limit` | 1 | cap per-instance block I/O with `io_limit` |
| 26 | `data-image-recovery` | 2 | grow, fsck and recover the data image; clean-stop marker |
| 27 | `supervisor-marker` | 1 | finish a supervisor that lost its bus name |
| 28 | `io-budget` | 1 | split a host `io_budget` between running guests |
| 29 | `memory-high` | 1 | soft memory cap |
| 30 | `refresh-rate` | 1 | per-instance refresh rate |
| 31 | `guest-hostname` | 1 | name each guest after its instance |
| 32 | `private-vendor-state` | 1 | read the gated vendor-image record from the private root |

The feature IDs and versions are the runtime contract checked by the product preflight.
They are stable across patch renumbering; the patch number is only a position in this set.
`set.toml` also declares the carried tests, which live in the harness, not in this archive.

## Checksums

`SHA256SUMS` covers the patch-set files: the precondition, all 32 series patches, the
squashed patch and `set.toml`.

```sh
sha256sum -c SHA256SUMS
```

`README.md`, `NOTICE`, `LICENSE`, `bundle.toml` and `rebuild.sh` are documentation and
tooling; they are not part of the patch-set contract. The release-level `SHA256SUMS` covers
the source archive itself.

## Provenance and license

The series is applied to [Waydroid](https://github.com/waydroid/waydroid) 1.6.3, which is
GPL-3.0-or-later. The precondition and the native-mounts layer come from
[waydroid-nvidia](https://github.com/Shiro836/waydroid-nvidia) 0.2.0; its original glue is
MIT-licensed. The blackdroid changes are GPL-3.0-or-later. See `LICENSE` and `NOTICE`.
