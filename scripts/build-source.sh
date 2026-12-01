#!/bin/sh
# Build the source release assets for one published patch set.
#
#   ./scripts/build-source.sh [version] [output-dir]
#
# Writes blackdroid-patches-<version>.tar.gz and the standalone squashed
# patch. The archive is deterministic for a given patch set and git commit
# (override the timestamp with SOURCE_DATE_EPOCH).
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
version=${1:-0.1.0}
out=${2:-"$root/dist"}
src="$root/patches/$version"
name="blackdroid-patches-$version"

if [ ! -f "$src/set.toml" ]; then
    echo "no patch set at $src" >&2
    exit 1
fi

work=$(mktemp -d "${TMPDIR:-/tmp}/blackdroid-source.XXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM

mkdir -p "$work/$name"
cp -a "$src/." "$work/$name/"
( cd "$work/$name" && sha256sum -c --quiet SHA256SUMS )

epoch=${SOURCE_DATE_EPOCH:-}
if [ -z "$epoch" ]; then
    epoch=$(git -C "$root" log -1 --format=%ct -- "patches/$version" 2>/dev/null || true)
fi
epoch=${epoch:-0}

mkdir -p "$out"
tar --sort=name --mtime="@$epoch" --owner=0 --group=0 --numeric-owner \
    --format=gnu -cf - -C "$work" "$name" | gzip -9n > "$out/$name.tar.gz"
cp "$src/$name.patch" "$out/$name.patch"

echo "wrote $out/$name.tar.gz"
echo "wrote $out/$name.patch"
( cd "$out" && sha256sum "$name.tar.gz" "$name.patch" )
