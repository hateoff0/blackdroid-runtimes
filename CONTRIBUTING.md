# Contributing

This repository publishes the source patch sets and runtime bundles for blackdroid. The
application itself (CLI, daemon, desktop, shell) lives in
[`hateoff0/blackdroid`](https://github.com/hateoff0/blackdroid); report application bugs
there.

Read [`docs/patch-policy.md`](docs/patch-policy.md) for the immutable-set rules, the feature
ID contract and the release checklist. This page is the contributor workflow.

## Ways to contribute

- a patch proposal: a bug fix, a feature, a rebase or a test;
- a bundle or source report: a checksum, rebuild or install problem;
- documentation fixes.

Published sets are immutable. A correction is folded into the patch it corrects when the
next set is curated; it never arrives as an edit to an already published
`patches/<version>/` directory.

## Propose a patch

1. Open a **Patch proposal** issue with the
   [form](.github/ISSUE_TEMPLATE/patch-proposal.yml). State the base, the precondition, the
   feature ID and version, the behavior and the check that proves it.
2. Start from the published source set, not from an arbitrary Waydroid checkout:

   ```sh
   tar -xzf blackdroid-patches-0.1.0.tar.gz
   cd blackdroid-patches-0.1.0
   ./rebuild.sh --tree /tmp/waydroid-0.1.0
   ```

3. Rebase the change onto the recorded base and precondition. Keep one
   `git format-patch` patch per feature, with a message that describes the final behavior
   rather than the debugging history.
4. Record the resulting tree with `git rev-parse HEAD^{tree}`.
5. Open a pull request using the [template](.github/PULL_REQUEST_TEMPLATE.md).

A maintainer curates the proposal: rebases it, applies it, runs the declared tests, records
the new tree and ships it as a new set and runtime release. Acceptance is not automatic.

## What a proposal must contain

- the exact Waydroid base commit and the waydroid-nvidia precondition (or `none`);
- one patch per feature, with a stable feature ID and the expected version;
- a description of the final behavior, plus the Waydroid files and runtime contracts it
  touches;
- the test or live check, the command used and what it ran against;
- the tree hash after applying the patch to the recorded base and precondition;
- the license of the change and confirmation that it contains no Android images, vendor
  blobs, NVIDIA binaries or other proprietary files.

If the change affects a host-specific path (GPU, binder, LXC, display), say what hardware
and driver it was tested on and what remains fixture-only.

## Feature IDs and versions

The feature ID is part of the runtime contract (`patches.json` and the product preflight).
It is stable kebab-case; renumbering or folding a series must not rename it.

Increment the version only when the runtime contract changes in a way the daemon depends on.
A plain bug fix keeps the version. The current versions are recorded in `set.toml`; in
`0.1.0` the exceptions are `guest-mac = 2`, `data-image = 2` and
`data-image-recovery = 2`, and every other feature is version 1.

## Build and check locally

For a published set:

```sh
./patches/0.1.0/rebuild.sh
```

For a full set carried by a branch (maintainer curation), build the tree and then the
bundles:

```sh
./patches/<version>/rebuild.sh --tree /tmp/waydroid-<version>
./scripts/build-bundle.py \
  --tree /tmp/waydroid-<version> \
  --set patches/<version> \
  --out /tmp/runtime-release
```

`rebuild.sh` checks the numbered series and the squashed patch independently. The bundle
script checks the tree again and fails if `bundle.toml`'s `bundle_sha256` does not reproduce.
See [`docs/bundle-format.md`](docs/bundle-format.md) for the manifest and archive rules.

To produce just a tree hash from a scratch clone:

```sh
git clone https://github.com/waydroid/waydroid.git
cd waydroid
git checkout <base>
git apply /path/to/0000-wdn-nvidia-integration.patch
git add -A && git commit -m 'precondition'
git am /path/to/0001-*.patch
git rev-parse HEAD^{tree}
```

## Review and acceptance

A maintainer checks:

- the patch applies to the recorded base and precondition;
- the feature ID is unique, the version matches the contract, and the message describes the
  final behavior;
- the declared tests pass and the evidence is not only a fixture when a live check is
  possible;
- the tree hash is reproducible and the bundles, catalog and source assets agree;
- the change is licensed correctly and contains no proprietary payload.

A new set gets a new `set.toml`, checksums, `bundle.toml`, source archive, tag and CI run.
The catalog only changes when bundle IDs or hashes change intentionally.

## Licensing

blackdroid changes are GPL-3.0-or-later. The waydroid-nvidia precondition and native-mounts
layer are MIT-licensed and stay byte-identical to that release; fixes to those layers are
separate patches. By submitting a change you confirm it can be distributed under these
terms. Do not add Android images, vendor blobs or other proprietary files.

## Security

Do not open a public issue for a security problem. Use the process in the
[main repository's security policy](https://github.com/hateoff0/blackdroid/blob/main/SECURITY.md).
