#!/bin/sh
# Rebuild the patched Waydroid tree from this set and check its identity.
#
# The numbered series and the squashed patch are checked independently:
# both must produce set.toml's recorded tree. Set WAYDROID_REPO to clone
# from a mirror or a local checkout instead of GitHub.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=${WAYDROID_REPO:-https://github.com/waydroid/waydroid.git}
work=$(mktemp -d "${TMPDIR:-/tmp}/blackdroid-rebuild.XXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM

field() {
    sed -n "s/^$1 = \"\(.*\)\"$/\1/p" "$here/set.toml"
}

base=$(field base)
tree=$(field tree)
precondition=$(field precondition)
squashed=$(field squashed)

if [ -z "$base" ] || [ -z "$tree" ] || [ -z "$precondition" ] || [ -z "$squashed" ]; then
    echo "set.toml: missing base, tree, precondition or squashed" >&2
    exit 1
fi

# git commit and git am need an identity; patch authors are kept from the
# mail headers when a series commit is created.
GIT_AUTHOR_NAME=${GIT_AUTHOR_NAME:-blackdroid}
GIT_AUTHOR_EMAIL=${GIT_AUTHOR_EMAIL:-rebuild@blackdroid.invalid}
GIT_COMMITTER_NAME=${GIT_COMMITTER_NAME:-blackdroid}
GIT_COMMITTER_EMAIL=${GIT_COMMITTER_EMAIL:-rebuild@blackdroid.invalid}
export GIT_AUTHOR_NAME GIT_AUTHOR_EMAIL GIT_COMMITTER_NAME GIT_COMMITTER_EMAIL

wt="$work/waydroid"
git clone --quiet "$repo" "$wt"
if ! git -C "$wt" checkout --quiet -B rebuild "$base" 2>/dev/null; then
    echo "FAIL: cannot check out base $base" >&2
    exit 1
fi

# The precondition is a plain diff, committed before the format-patch series.
git -C "$wt" apply "$here/$precondition"
git -C "$wt" add -A
git -C "$wt" -c commit.gpgsign=false commit --quiet -m "precondition: $precondition"
precondition_commit=$(git -C "$wt" rev-parse HEAD)

for patch in "$here"/[0-9][0-9][0-9][0-9]-*.patch; do
    case "${patch##*/}" in
        "$precondition") continue ;;
    esac
    git -C "$wt" -c commit.gpgsign=false am -3 --quiet "$patch"
done

series_tree=$(git -C "$wt" rev-parse 'HEAD^{tree}')

git -C "$wt" reset --hard --quiet "$precondition_commit"
git -C "$wt" apply "$here/$squashed"
git -C "$wt" add -A
squashed_tree=$(git -C "$wt" write-tree)

if [ "$series_tree" != "$tree" ]; then
    echo "FAIL: series tree $series_tree, expected $tree" >&2
    exit 1
fi
if [ "$squashed_tree" != "$tree" ]; then
    echo "FAIL: squashed tree $squashed_tree, expected $tree" >&2
    exit 1
fi

echo "PASS: series and squashed patch both produce tree $tree"
