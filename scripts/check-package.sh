#!/usr/bin/env bash
# check-package.sh — use slim from a small Swift app, and compare the ground
# it draws with what libslim.a draws.
#
# Usage:
#   check-package.sh [--lib <libslim.a>]               this checkout, as it is
#   check-package.sh --commit <sha> [--url <git url>]  that commit, fetched
#   check-package.sh --version <x.y.z> [--commit <sha>] [--url <git url>]
#                                                      that version, fetched,
#                                                      which must be <sha> if
#                                                      one is given
#
# The app is package-check/main.swift. It is built twice: against the package
# by SwiftPM, and against a libslim.a with the same headers. Each draws the
# ground with Metal and with Core Graphics, and the pictures must be the same
# byte for byte. A package that compiles and cannot be imported, or that draws
# something else, fails here.
#
# --url is slim on GitHub unless it is given. What is fetched is fetched afresh
# into a scratch folder, and SwiftPM's own caches are neither read nor written.
#
# The library is this checkout's, built into a scratch folder. --lib names one
# scripts/build.sh has just built, and saves that.
#
# It opens no window and posts no input.
set -euo pipefail

SLIM="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
URL=https://github.com/kocienda/slim.git

usage() {
    echo "usage: check-package.sh [--lib <libslim.a>] [--version <x.y.z>] [--commit <sha>] [--url <git url>]" >&2
    exit 2
}

lib=""
commit=""
version=""
while [ $# -gt 0 ]; do
    [ $# -ge 2 ] && [ -n "$2" ] || usage
    case "$1" in
    --lib) lib="$2" ;;
    --commit) commit="$2" ;;
    --version) version="$2" ;;
    --url) URL="$2" ;;
    *) usage ;;
    esac
    shift 2
done
if [ -n "$lib" ] && [ ! -f "$lib" ]; then
    echo "check-package.sh: no library at $lib" >&2
    exit 2
fi

work="$(mktemp -d /tmp/slim-package.XXXXXX)"
trap 'echo "check-package.sh: failed; what it made is in $work" >&2' ERR

# What the app names in its manifest, and what a package is called there: a
# path takes a name, and a URL's is its last part.
if [ -n "$version" ]; then
    what="version $version from $URL"
    dependency=".package(url: \"$URL\", exact: \"$version\")"
elif [ -n "$commit" ]; then
    what="$commit from $URL"
    dependency=".package(url: \"$URL\", revision: \"$commit\")"
else
    what="$SLIM"
    dependency=".package(name: \"slim\", path: \"$SLIM\")"
fi
package=slim
if [ -n "$version$commit" ]; then
    package="$(basename "$URL" .git)"
fi

app="$work/app"
mkdir -p "$app/Sources/use-slim" "$work/package" "$work/library"
cp "$SLIM/package-check/main.swift" "$app/Sources/use-slim/"
cat >"$app/Package.swift" <<EOF
// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "use-slim",
$(grep '^ *platforms: ' "$SLIM/Package.swift")
    dependencies: [$dependency],
    targets: [
        .executableTarget(name: "use-slim", dependencies: [
            .product(name: "Slim", package: "$package"),
            .product(name: "Slak", package: "$package"),
        ]),
    ]
)
EOF

# quietly <log> <command...> — its output only if it fails.
quietly() {
    local log="$1"
    shift
    if ! "$@" >"$log" 2>&1; then
        tail -40 "$log" >&2
        return 1
    fi
}

# The library's pictures.
draw_with_library() {
    if [ -z "$lib" ]; then
        lib="$work/build/libslim.a"
        quietly "$work/build.log" bash "$SLIM/scripts/build.sh" "$work/build" || return 1
    fi
    quietly "$work/swiftc.log" xcrun swiftc -O -swift-version 6 \
        -I "$SLIM/include/Slim" -I "$SLIM/include/Slak" \
        "$SLIM/package-check/main.swift" "$lib" -o "$work/use-libslim" || return 1
    "$work/use-libslim" "$work/library"
}

echo "using $what"
draw_with_library &
library=$!
quietly "$work/swiftpm.log" xcrun swift build -c release --package-path "$app" \
    --scratch-path "$work/swiftpm" --cache-path "$work/cache" \
    --security-path "$work/security" --config-path "$work/config"
"$work/swiftpm/release/use-slim" "$work/package"

if [ -n "$version" ] && [ -n "$commit" ]; then
    if ! grep -q "\"revision\" : \"$commit\"" "$app/Package.resolved"; then
        echo "check-package.sh: version $version is not $commit:" >&2
        cat "$app/Package.resolved" >&2
        false
    fi
fi

wait "$library"
for picture in slim slak; do
    if ! cmp "$work/package/$picture.png" "$work/library/$picture.png" >&2; then
        echo "check-package.sh: the package and the library draw different grounds ($picture.png)" >&2
        false
    fi
done
rm -rf "$work"
echo "the package draws the ground as the library does, byte for byte, with Metal and with Core Graphics"
