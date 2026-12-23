#!/usr/bin/env bash
# pages.sh — draw every gallery page offscreen, and compare two builds' pages
# byte for byte.
#
# Usage:
#   pages.sh draw <gallery> <dir>        draw the set into <dir>, which must
#                                        be empty or not exist yet
#   pages.sh compare <gallery> <kept>    draw the set from <gallery> and
#                                        compare it with the kept set
#
# The set is every page the gallery lists, in each theme it has, at 1x and 2x,
# with Metal and with slak: <dir>/<backend>/<theme>/<page>@<scale>x.png.
#
# For a change that must not move a pixel: draw the set from the build before
# it, make the change, and compare. Both must be drawn on the same Mac and the
# same system, since Core Text, the system's symbols and the GPU all have a
# say in the bytes. Nothing is opened on screen and no input is posted.
#
# A font installed on the Mac can stand in for one the gallery failed to
# register, IBM Plex Sans above all, and both sets then match while neither
# draws with slim's own. Look at a page before trusting a set.
#
# `compare` exits 0 when every picture is identical, and 1 when any differs or
# is in only one of the sets. It then names them and keeps what it drew.
#
# SLIM_PAGES_JOBS sets how many pages are drawn at once (half the cores).
set -euo pipefail

usage() {
    echo "usage: pages.sh draw <gallery> <dir> | compare <gallery> <kept>" >&2
    exit 2
}

[ $# -eq 3 ] || usage
command="$1"
gallery="$2"
if [ ! -x "$gallery" ]; then
    echo "pages.sh: no gallery at $gallery" >&2
    exit 2
fi

cores="$(sysctl -n hw.ncpu)"
jobs="${SLIM_PAGES_JOBS:-$(((cores + 1) / 2))}"

# The gallery names its themes only when it is asked for one it has not got.
themes() {
    { "$gallery" --theme '?' --page pipelines --out /dev/null 2>&1 || true; } |
        sed -n 's/.*the themes are: *//p' | tr ' ' '\n'
}

# draw <dir> — the whole set, or a failure: a page that cannot be drawn stops
# it, and the pictures are counted at the end.
draw() {
    local dir="$1" pages names backend theme page scale want have
    if [ -e "$dir" ] && [ -n "$(ls -A "$dir")" ]; then
        echo "pages.sh: $dir is not empty" >&2
        return 2
    fi
    pages="$("$gallery" --list | awk '{ print $1 }')"
    names="$(themes)"
    if [ -z "$pages" ] || [ -z "$names" ]; then
        echo "pages.sh: $gallery lists no pages or no themes" >&2
        return 1
    fi
    for backend in metal slak; do
        for theme in $names; do
            mkdir -p "$dir/$backend/$theme"
        done
    done
    want=$(($(wc -w <<<"$pages") * $(wc -w <<<"$names") * 4))
    echo "drawing $want pages into $dir, $jobs at once"
    for backend in metal slak; do
        for theme in $names; do
            for page in $pages; do
                for scale in 1 2; do
                    printf '%s\0' --backend "$backend" --theme "$theme" --page "$page" \
                        --scale "$scale" --out "$dir/$backend/$theme/$page@${scale}x.png"
                done
            done
        done
    done | xargs -0 -n 10 -P "$jobs" "$gallery" >/dev/null
    have=$(find "$dir" -name '*.png' -size +0 | wc -l)
    if [ "$have" -ne "$want" ]; then
        echo "pages.sh: drew $((have)) of $want pages" >&2
        return 1
    fi
}

case "$command" in
draw)
    draw "$3"
    echo "drew $3"
    ;;
compare)
    kept="$3"
    if [ -z "$(find "$kept" -name '*.png' -print -quit 2>/dev/null)" ]; then
        echo "pages.sh: no kept pages in $kept" >&2
        exit 2
    fi
    drawn="$(mktemp -d /tmp/slim-pages.XXXXXX)"
    draw "$drawn"
    if report="$(diff -rq "$kept" "$drawn")"; then
        echo "identical: $(($(find "$kept" -name '*.png' | wc -l))) pages match $kept byte for byte"
        rm -r "$drawn"
    else
        echo "$report"
        echo "pages.sh: $(($(wc -l <<<"$report"))) differ from $kept; the pages drawn are in $drawn" >&2
        exit 1
    fi
    ;;
*) usage ;;
esac
