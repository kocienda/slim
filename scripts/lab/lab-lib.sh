# shellcheck shell=bash
# lab-lib.sh — what every lab script that boots a guest shares. Sourced, never
# run. Expects TART_HOME to be exported already.
#
# A run's clone is `run-<kind>-<base>-p<pid>r<n>`: the kind of run, the base it
# was cloned from, the pid of the script that made it and a random number. Two
# runs therefore never share a clone, even on one base, and the pid is what
# tells a clone some live run is using from one a dead run left behind.
# `lab_sweep` deletes the second kind, and every run calls it before it clones.
# A clone kept for a look (`--keep`) is renamed `run-<kind>-<base>-kept-<n>`,
# which the sweep never matches.

# The lab's local VMs, one name per line, read from Tart's own directory
# ($TART_HOME/vms/<name>/config.json) rather than from `tart list`. `tart list`
# reads every VM's disk image to report its size, and while a macOS 27 guest is
# running that read fails ("Resource temporarily unavailable"), so the whole
# listing fails, with or without --quiet, for as long as the guest runs. A lab
# script that listed would fail whenever another run had Golden Gate up.
lab_vm_names() {
    local dir
    for dir in "$TART_HOME"/vms/*/; do
        [ -f "$dir/config.json" ] && basename "$dir"
    done
    return 0
}

# Exit 0 when a local VM of this exact name exists: lab_vm_exists <name>.
lab_vm_exists() {
    [ -f "$TART_HOME/vms/$1/config.json" ]
}

# The run name `lab-new` and `lab-wipe` take (no `run-` prefix) for this script's
# clone of <base>: lab_run_name <kind> <base>.
lab_run_name() {
    printf '%s-%s-p%sr%s\n' "$1" "$2" "$$" "$RANDOM"
}

# Delete every run clone whose maker is no longer running: a run killed before
# its cleanup could delete its own. Clones of live runs, kept clones, clones
# named any other way, and the bases are left alone.
lab_sweep() {
    local name pid
    lab_vm_names | sed -n 's/^\(run-.*-p\([0-9][0-9]*\)r[0-9][0-9]*\)$/\1 \2/p' | while read -r name pid; do
        if ! ps -p "$pid" >/dev/null 2>&1; then
            echo "==> sweeping $name, left by a run that is gone"
            tart stop "$name" >/dev/null 2>&1 || true
            tart delete "$name" >/dev/null 2>&1 || echo "warning: could not delete $name" >&2
        fi
    done
}

# Keep this run's clone for a look, under a name the sweep never takes:
# lab_keep <kind> <base> <run>. Prints the wipe command.
lab_keep() {
    local kept="$1-$2-kept-$RANDOM"
    if tart rename "run-$3" "run-$kept" >/dev/null 2>&1; then
        echo "==> kept run-$kept (stopped); wipe it with: scripts/lab/lab-wipe $kept"
    else
        echo "==> kept run-$3 (stopped), but could not rename it; the next lab run will sweep it" >&2
    fi
}

# Stage what a slim guest reads into a fresh folder and print its path: the
# guest half, scripts/lab/guest-slim, and `slim.tar`, holding slim's built
# binaries, its readings script and the drive script, at their paths in the
# checkout. Run from the checkout's root, after scripts/build.sh.
lab_stage_slim_files=(
    build/slim-tests build/slim-reference build/slim-gallery
    build/slim-drive drive/readings.drive scripts/reading.sh
)
stage_slim() {
    local stage f
    for f in "${lab_stage_slim_files[@]}"; do
        [ -e "$f" ] || { echo "error: $f is missing (bash scripts/build.sh)" >&2; return 1; }
    done
    stage="$(mktemp -d -t slim-lab-stage)"
    tar -cf "$stage/slim.tar" "${lab_stage_slim_files[@]}"
    cp -p scripts/lab/guest-slim "$stage/guest-slim"
    printf '%s\n' "$stage"
}

# The tugtool on PATH, when it can record a suite's cases, or nothing: a run
# draws its steps and records its verdict through it, and does without where it
# cannot. (The slots do need it; see lab-slot.)
lab_recorder() {
    local bin
    bin="$(command -v tugtool 2>/dev/null)" || return 0
    case "$("$bin" test run --help 2>/dev/null)" in
        *--unit*) printf '%s\n' "$bin" ;;
    esac
}

# A TAP stream as a junit document, for `tugtool test record`: tap_to_junit
# <tap file> <suite>. `ok`, `not ok` and `ok … # SKIP` cases become passing,
# failing and skipped testcases; a failure's YAML `message:` and `at:` become
# the failure's message and text. A case the stream never reached (the binary
# died) is simply absent; the exit status recorded beside it says so.
tap_to_junit() {
    awk -v suite="$2" '
function esc(s) { gsub(/&/, "\\&amp;", s); gsub(/</, "\\&lt;", s); gsub(/>/, "\\&gt;", s); gsub(/"/, "\\&quot;", s); return s }
function flush() {
    if (name == "") return
    out = out sprintf("    <testcase classname=\"%s\" name=\"%s\">", esc(suite), esc(name))
    if (state == "fail") { out = out sprintf("<failure message=\"%s\">%s</failure>", esc(msg), esc(at)); f++ }
    else if (state == "skip") { out = out sprintf("<skipped message=\"%s\"/>", esc(msg)); s++ }
    out = out "</testcase>\n"
    n++
    name = ""; msg = ""; at = ""
}
/^(not )?ok [0-9]+/ {
    flush()
    state = ($1 == "not") ? "fail" : "pass"
    line = $0
    sub(/^(not )?ok [0-9]+( - )?/, "", line)
    if (line ~ / # SKIP/) { state = "skip"; msg = line; sub(/^.* # SKIP */, "", msg); sub(/ # SKIP.*$/, "", line) }
    name = line
    next
}
/^  message: / { m = $0; sub(/^  message: /, "", m); gsub(/^"|"$/, "", m); msg = m; next }
/^  at: / { a = $0; sub(/^  at: /, "", a); at = a; next }
END {
    flush()
    printf "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<testsuites>\n  <testsuite name=\"%s\" tests=\"%d\" failures=\"%d\" skipped=\"%d\">\n%s  </testsuite>\n</testsuites>\n", esc(suite), n, f, s, out
}' "$1"
}
