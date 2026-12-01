#!/bin/sh
# Write SHA256SUMS for the release assets in a directory.
#
# Download the two runtime archives and runtimes.toml into an empty
# directory, build the source assets there, then:
#
#   ./scripts/release-sums.sh /path/to/assets
#
# Upload every file, including SHA256SUMS.
set -eu

dir=${1:?usage: release-sums.sh <asset-directory>}
[ -d "$dir" ] || { echo "not a directory: $dir" >&2; exit 1; }

cd "$dir"
for file in *; do
    [ -f "$file" ] || continue
    [ "$file" = SHA256SUMS ] && continue
    sha256sum "$file"
done | LC_ALL=C sort -k2 > SHA256SUMS

cat SHA256SUMS
