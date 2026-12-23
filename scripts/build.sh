#!/usr/bin/env bash
# build.sh — build libslim.a, slim-gallery, slim-tests, slim-reference,
# slim-drive and SlimDemo.app.
#
# The library holds both backends: metal/, the display list on the GPU, and
# slak/, the same list played with Core Graphics into a bitmap or a layer.
#
# slim-reference (reference/) is a study tool: a window of AppKit's own
# controls that writes down what they do, to read slak against. It takes the
# line writer from the library and nothing else, and it is never linked into
# the library or the app. scripts/reading.sh (`just slim-reading <Rn>`) opens
# it beside the gallery's slak pages for one reading, and slim-drive
# (drive/) makes that reading's gesture in each window, by posting the input
# a hand would have made. It links nothing of slim's.
#
# SlimDemo.app (demo/) is an app made of the library's public pieces, to show
# what they do (`just slim-demo`). It is a bundle so it has a name and a Dock
# icon and can be opened without holding a shell. No test or reading uses it.
#
# Usage:
#   build.sh [OUTDIR]        (default: build)
#
# An app links libslim.a and takes its headers from core/, metal/, slak/ and
# appkit/. Every source compiles with Apple's clang under -Wall -Wextra
# -Werror, the house rule that a warning is an error. Nothing is needed but
# Xcode or its command line tools.
#
# The shaders are compiled by Apple's Metal compiler, warnings as errors, and
# embedded in the library. That compiler is a download of its own
# (`xcodebuild -downloadComponent MetalToolchain`), so without it the build
# embeds the shaders' source instead, with the shared instance header
# prepended, and the system compiles that when a renderer is made.
# SLIM_SHADERS=source asks for the source where the compiler is there too.
# slim-tests carries the source whichever the library has, fails on any warning
# in it, and draws with both.
#
# The fonts in fonts/ are embedded too, as they are, in one object that only
# SlimRegisterFonts refers to, so an app that never calls it carries none.
#
# MIN_MACOS is the oldest macOS slim runs on, stated here and nowhere else.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SLIM="$(cd "$SCRIPT_DIR/.." && pwd)"
OUT="${1:-$SLIM/build}"
MIN_MACOS=15.0
TARGET="$(uname -m)-apple-macos$MIN_MACOS"

CC=(xcrun -sdk macosx clang)
WARN=(-Wall -Wextra -Werror)
INCLUDES=(-I"$SLIM/core" -I"$SLIM/metal" -I"$SLIM/slak" -I"$SLIM/appkit" -I"$SLIM/gallery" -I"$SLIM/tests")
COMMON=(-target "$TARGET" -O2 -g "${WARN[@]}" "${INCLUDES[@]}")
CFLAGS=("${COMMON[@]}" -std=c11)
OBJCFLAGS=("${COMMON[@]}" -fobjc-arc -fmodules)
FRAMEWORKS=(-framework Foundation -framework Metal -framework QuartzCore -framework CoreText
    -framework CoreGraphics -framework ImageIO -framework UniformTypeIdentifiers
    -framework AppKit)

mkdir -p "$OUT/obj" "$OUT/gen"

# embed_shaders <file> <symbol> <compiled: 0 or 1> — the file as a
# slim_shader_code (SlimRenderer.h), in assembly.
embed_shaders() {
    cat <<EOF
.section __TEXT,__const
.p2align 4
shaders: .incbin "$1"
shaders_end:
.section __DATA,__const
.p2align 3
.globl _$2
_$2: .quad shaders, shaders_end - shaders, $3
EOF
}

# The shader source as one string: the shared header, then the shaders with
# their include of it removed.
{
    cat "$SLIM/metal/slim_shader_types.h"
    grep -v '^#include "slim_shader_types.h"' "$SLIM/metal/SlimShaders.metal"
} >"$OUT/gen/slim_shaders.msl"
embed_shaders "$OUT/gen/slim_shaders.msl" slim_shader_source 0 >"$OUT/gen/slim_shader_source.s"

METAL=(xcrun -sdk macosx metal)
case "${SLIM_SHADERS:-}" in
source) SHADERS=source ;;
'') if "${METAL[@]}" --version >/dev/null 2>&1; then SHADERS=compiled; else SHADERS=source; fi ;;
*) echo "build.sh: SLIM_SHADERS is \`source\` or unset, not $SLIM_SHADERS" >&2 && exit 2 ;;
esac
if [ "$SHADERS" = compiled ]; then
    # The language is the one SlimShaderLibrary compiles the source as.
    "${METAL[@]}" -target "air64-apple-macos$MIN_MACOS" -std=metal3.1 "${WARN[@]}" \
        -I"$SLIM/metal" "$SLIM/metal/SlimShaders.metal" -o "$OUT/gen/slim_shaders.metallib"
    embed_shaders "$OUT/gen/slim_shaders.metallib" slim_shaders 1 >"$OUT/gen/slim_shaders.s"
else
    embed_shaders "$OUT/gen/slim_shaders.msl" slim_shaders 0 >"$OUT/gen/slim_shaders.s"
fi

# The fonts as bytes, and a table of where each one lies (SlimFontFaces.m).
{
    echo '.section __TEXT,__const'
    n=0
    for face in "$SLIM"/fonts/*.woff2; do
        echo ".p2align 4"
        echo "face_$n: .incbin \"$face\""
        echo "face_${n}_end:"
        n=$((n + 1))
    done
    echo '.section __DATA,__const'
    echo '.p2align 3'
    echo '.globl _slim_font_faces, _slim_font_face_count'
    echo '_slim_font_faces:'
    for ((i = 0; i < n; i++)); do
        echo ".quad face_$i, face_${i}_end - face_$i"
    done
    echo "_slim_font_face_count: .quad $n"
} >"$OUT/gen/slim_font_faces.s"

# compile <source> <object>
compile() {
    case "$1" in
    *.c) "${CC[@]}" "${CFLAGS[@]}" -c "$1" -o "$2" ;;
    *.m) "${CC[@]}" "${OBJCFLAGS[@]}" -c "$1" -o "$2" ;;
    *.s) "${CC[@]}" -target "$TARGET" -c "$1" -o "$2" ;;
    *) echo "build.sh: no rule for $1" >&2 && return 1 ;;
    esac
}

# objects <prefix> <sources...> — compiles each, leaving the object paths in
# BUILT. No subshell, so a failed compile stops the build.
objects() {
    local prefix="$1"
    shift
    local src obj
    BUILT=()
    for src in "$@"; do
        obj="$OUT/obj/$prefix-$(basename "${src%.*}").o"
        compile "$src" "$obj"
        BUILT+=("$obj")
    done
}

LIB_SOURCES=(
    "$SLIM"/core/*.c
    "$SLIM"/core/gen/*.c
    "$SLIM"/core/components/*.c
    "$SLIM"/metal/*.m
    "$SLIM"/slak/*.c
    "$SLIM"/slak/*.m
    "$SLIM"/appkit/*.m
)
objects lib "${LIB_SOURCES[@]}"
LIB_OBJECTS=("${BUILT[@]}")
compile "$OUT/gen/slim_shaders.s" "$OUT/obj/lib-slim_shaders.o"
compile "$OUT/gen/slim_font_faces.s" "$OUT/obj/lib-slim_font_faces.o"
LIB_OBJECTS+=("$OUT/obj/lib-slim_shaders.o" "$OUT/obj/lib-slim_font_faces.o")

rm -f "$OUT/libslim.a"
xcrun libtool -static -no_warning_for_no_symbols -o "$OUT/libslim.a" "${LIB_OBJECTS[@]}"

objects gallery "$SLIM"/gallery/*.c "$SLIM"/gallery/*.m
"${CC[@]}" -target "$TARGET" "${BUILT[@]}" "$OUT/libslim.a" "${FRAMEWORKS[@]}" \
    -o "$OUT/slim-gallery"

objects tests "$SLIM"/tests/*.c "$SLIM"/tests/*.m "$SLIM"/gallery/pages.c "$SLIM"/gallery/live.m "$SLIM"/gallery/fields.m "$SLIM"/gallery/scroll.m "$SLIM"/gallery/scroll_changes.m "$SLIM"/gallery/status.m
compile "$OUT/gen/slim_shader_source.s" "$OUT/obj/tests-slim_shader_source.o"
"${CC[@]}" -target "$TARGET" "${BUILT[@]}" "$OUT/obj/tests-slim_shader_source.o" "$OUT/libslim.a" "${FRAMEWORKS[@]}" \
    -o "$OUT/slim-tests"

objects reference "$SLIM"/reference/*.m
"${CC[@]}" -target "$TARGET" "${BUILT[@]}" "$OUT/libslim.a" \
    -framework Foundation -framework AppKit -framework QuartzCore \
    -o "$OUT/slim-reference"

objects drive "$SLIM"/drive/*.m
"${CC[@]}" -target "$TARGET" "${BUILT[@]}" \
    -framework Foundation -framework AppKit -framework ApplicationServices \
    -o "$OUT/slim-drive"

DEMO="$OUT/SlimDemo.app/Contents"
mkdir -p "$DEMO/MacOS"
objects demo "$SLIM"/demo/*.m
"${CC[@]}" -target "$TARGET" "${BUILT[@]}" "$OUT/libslim.a" "${FRAMEWORKS[@]}" \
    -o "$DEMO/MacOS/slim-demo"
cp "$SLIM/demo/Info.plist" "$DEMO/Info.plist"

echo "built $OUT/libslim.a, $OUT/slim-gallery, $OUT/slim-tests, $OUT/slim-reference, $OUT/slim-drive, $OUT/SlimDemo.app; shaders: $SHADERS"
