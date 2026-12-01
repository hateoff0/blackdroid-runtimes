## Summary

<!-- What does the patch change, and why? Describe the final behavior, not the debugging history. -->

## Patch-set contract

- Base commit:
- Precondition:
- Feature ID / version:
- Resulting tree (`git rev-parse HEAD^{tree}`):
- Patch file or branch:

## Tests

<!-- Commands and results. Say what ran on real hardware and what is fixture-only. -->

## Checklist

- [ ] This targets a new set and does not edit a published `patches/<version>/` directory.
- [ ] One `git format-patch` patch per feature; the message describes the final behavior.
- [ ] The change contains no Android images, vendor blobs or other proprietary files.
- [ ] `sha256sum -c SHA256SUMS` passes for a set carried by this PR.
- [ ] `./patches/<version>/rebuild.sh` produces the recorded tree for a set carried by this PR.
- [ ] `scripts/build-bundle.py` reproduces `bundle_sha256` when the bundle changes.
- [ ] User-visible changes update `CHANGELOG.md` and the relevant docs.
