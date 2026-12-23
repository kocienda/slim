#!/usr/bin/env bash
# ci.sh — the quick checks, on this Mac (`just ci`).
#
# Usage:
#   ci.sh
#
#   scripts   shellcheck reads every script
#   icons     core/gen/icons.c is what the icon tools make
#   tools     the tools' own tests
#   fonts     every font in fonts/ is embedded
#   release   the release script's tests, against a scratch repository
#   build     scripts/build.sh, into build/
#   package   a Swift app uses the package and draws what the library draws
#
# They run together, except that the package waits for the build, whose library
# it is compared with. Every one runs to its end, so one run names everything
# that is wrong. A failed check's output is printed; a passed one's is not.
#
# It opens no window and posts no input. It says nothing of macOS 15 or 26 and
# runs no slim-tests: that is the lab's, and `just ci-full` is this and the lab.
#
# Only one of these, or of anything else that builds into build/, may run in a
# checkout at a time. It needs shellcheck, bun and python3.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

logs="$(mktemp -d /tmp/slim-ci.XXXXXX)"
trap 'rm -rf "$logs"' EXIT

scripts() { shellcheck -x scripts/*.sh scripts/lab/lab-* scripts/lab/guest-slim; }
icons() { bun tools/icons.ts --check; }
tools() { bun test tools; }
fonts() { bash scripts/check-fonts.sh; }
release() { python3 scripts/release-test.py; }
build() { bash scripts/build.sh; }
package() { bash scripts/check-package.sh --lib build/libslim.a; }

# check <name> — runs it, keeps what it said, and says how it went.
check() {
    local name="$1" start=$SECONDS
    if "$name" >"$logs/$name" 2>&1; then
        touch "$logs/$name.passed"
        echo "ok    $name  $((SECONDS - start))s"
    else
        echo "FAIL  $name  $((SECONDS - start))s"
        return 1
    fi
}

# The icons and the tools' tests both read what this installs.
bun install --cwd tools --frozen-lockfile >/dev/null

check scripts &
check icons &
check tools &
check fonts &
check release &
{
    if check build; then
        check package
    else
        echo "not run: there is no library to compare with" >"$logs/package"
    fi
} &
# Each leaves a file when it passes, since `wait` gives no verdicts, and one
# that ended some other way left none.
wait || true

failed=()
for name in scripts icons tools fonts release build package; do
    [ ! -e "$logs/$name.passed" ] || continue
    failed+=("$name")
    echo
    echo "== $name"
    cat "$logs/$name"
done
if [ "${#failed[@]}" -gt 0 ]; then
    echo
    echo "ci: ${failed[*]} failed"
    exit 1
fi
echo "ci: all green"
