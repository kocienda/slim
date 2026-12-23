#!/usr/bin/env bash
# check-fonts.sh — fail when a font in fonts/ is not embedded.
#
# Usage:
#   check-fonts.sh
#
# metal/SlimFontFaces.m names each file it embeds, so a font can be added to
# the folder and forgotten there. The other mistakes are the compiler's to
# find: a name with no file, and bytes that are not in the table.
set -euo pipefail

SLIM="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FACES="$SLIM/metal/SlimFontFaces.m"

count=0
missing=0
for font in "$SLIM"/fonts/*; do
    [ -f "$font" ] || continue
    name="$(basename "$font")"
    count=$((count + 1))
    if ! grep -qxF "#embed \"../fonts/$name\"" "$FACES"; then
        echo "check-fonts.sh: fonts/$name is not embedded in metal/SlimFontFaces.m" >&2
        missing=$((missing + 1))
    fi
done
if [ "$count" -eq 0 ]; then
    echo "check-fonts.sh: no fonts in $SLIM/fonts" >&2
    exit 1
fi
[ "$missing" -eq 0 ] || exit 1
echo "check-fonts.sh: all $count fonts are embedded"
