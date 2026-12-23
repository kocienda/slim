# Slim's commands. `just` lists them.

[private]
default:
    @just --list

# The library, the gallery, the test runner, the reference window
# (`slim-reference`, AppKit's own controls writing down what they do), the
# input driver and the demo land in build/. Apple's clang, -Wall -Wextra
# -Werror.
# Build slim: libslim.a, slim-gallery, slim-tests, slim-reference, slim-drive and SlimDemo.app.
[group('build')]
slim-build:
    bash scripts/build.sh

# The table is checked in, so building slim needs neither bun nor lucide.
# Compile lucide's icons and slim's own into core/gen/icons.c, or `--check` that it is current.
[group('build')]
slim-icons *ARGS:
    bun install --cwd tools --frozen-lockfile
    bun tools/icons.ts {{ARGS}}

# With no arguments the gallery opens its window on the first page; with
# `--page <name> --out <png>` it draws that page offscreen and opens nothing.
# `--list` names the pages. `--backend slak` opens the live page instead: the
# primitives in slak views, answering the pointer, Tab and the arrow keys, with
# a context menu on the list, a popup button, a pull-down with a submenu, a
# menu too tall for the screen and a field's own menu, and a tooltip on every
# control. A menu's every state is on `--page menu`, a tooltip's every content
# and side on `--page tooltip`, and wrapped text on `--page wrapped-text`.
# `--backend slak --page scroll` opens 600 rows scrolled by AppKit with its
# scrollers hidden, beside a scroller slak draws, and `--backend slak --page
# fields` opens live text fields: a form, a list renamed by a double click, and
# a field with each of the system's text features on a switch. The page of a
# field's every look is `--page text-field`. `--backend slak --page
# <name> --measure <json>` reads a slak window's memory and drawing in about
# ten seconds, shown without taking focus (`READING.md`).
# Open the gallery's window, or draw a page offscreen with `--page --out`.
[group('build')]
slim-gallery *ARGS: slim-build
    build/slim-gallery {{ARGS}}

# An app made of slim and slak alone (demo/): a long list that scrolls,
# filters, animates and renames in place, every control, text fields, the icon
# table, the themes, and one display list drawn by both backends. Rest the
# pointer on nearly anything for its tooltip; the Controls pane sets when every
# pane's open, where they stand and how they come and go, beginning as AppKit's
# do. It opens on its own, so the recipe ends once the window is up.
# Build the slim and slak demo app and open it.
[group('build')]
slim-demo: slim-build
    open -n build/SlimDemo.app

# The changes' readings replayed against slak on this Mac and set beside
# AppKit's side, frozen from a lab take (readings/*.expected). It opens no
# window, posts no input and takes no pointer, so it runs on the host: a
# pre-check in seconds to iterate on, never a verdict, which is the lab's.
# Name sections to replay only those (`just slim-replay R35-verbs`).
# Replay the changes' readings against slak on this Mac (a pre-check).
[group('test')]
slim-replay *SECTIONS: slim-build
    bash scripts/replay.sh {{SECTIONS}}

# The scripts, the icon table, the tools' tests, the fonts, the release
# script's tests, the build, and the package used from a small Swift app
# (scripts/ci.sh). It opens no window, and says nothing of macOS 15 or 26.
# Run the quick checks on this Mac, in under a minute.
[group('test')]
ci:
    bash scripts/ci.sh

# With the lab disk absent it is red, as `just test-slim` is.
# Run the quick checks, then slim's tests in the lab on macOS 15, 26 and 27.
[group('test')]
ci-full: ci
    scripts/lab/lab-slim-matrix --suite

# The display list's unit tests, the Metal pipelines and slak, run in Tart
# guests on macOS 15, 26 and 27 in the lab's two slots
# (scripts/lab/lab-slim-matrix; scripts/lab/README.md says what that needs).
# Slim and slak are tested only in the lab: with the lab disk absent this is red
# and says so, and it never falls back to the host. Each system's suite is
# recorded as `slim@<os>`; skips are reported per system, and a case skipped on
# every system is red. `--os <key>` (sequoia, tahoe, golden-gate) narrows the
# run to one system, repeatable.
# Run slim's tests in the lab, on macOS 15, 26 and 27.
[group('test')]
test-slim *ARGS:
    scripts/lab/lab-slim-matrix --suite {{ARGS}}

# Readings of AppKit beside slak, driven, in Tart guests on macOS 15, 26 and
# 27 (scripts/lab/lab-slim-matrix): each guest opens the reference window,
# then the slak gallery page the reading names with `SLAK_EVENT_TRACE` set,
# and `slim-drive` makes the gesture in each (posted input, from
# drive/readings.drive), leaving build/lab/<os>/readings/<Rn>-native.log and
# <Rn>-slak.log. R1 to R6 open the reference twice, the second time with
# `--legacy-scroll` (<Rn>-native-legacy.log); R7 and R26 are slak only; R24 and
# R25 have no driven form. `--os <key>` narrows the run to one system,
# repeatable. With the lab disk absent this is red: a driven reading never runs
# on the host. `--by-hand` after the name is the one exception: it waits for a
# person to make the gesture at this Mac's screen, so it runs here
# (scripts/reading.sh), as does `--list`. What a reading showed is in
# `READING.md` under *AppKit beside slak*.
# Take readings of AppKit beside slak in the lab (`just slim-reading R2`).
[group('test')]
slim-reading *RN:
    #!/usr/bin/env bash
    case " {{RN}} " in
        *" --by-hand "* | *" --list "*)
            bash scripts/build.sh >/dev/null || exit 1
            exec bash scripts/reading.sh {{RN}} ;;
    esac
    [ -n "{{RN}}" ] || { bash scripts/reading.sh --list; echo "slim-reading: name the readings to take" >&2; exit 2; }
    exec scripts/lab/lab-slim-matrix {{RN}}

# After a lab take, each system's native log set beside its slak log, fact
# by fact (tools/transcript.ts): one line a section, `agrees` or the
# differences. It reads the logs the take left and runs nothing.
# Compare a lab take's two sides (`just slim-compare R35 R36 R37`).
[group('test')]
slim-compare *RN:
    bun tools/transcript.ts lab {{RN}}

# The next version after the newest tag, a patch unless the component says
# otherwise, walked from its notes to its page on GitHub
# (scripts/release.py --help has the steps). It asks before each command that
# changes something, so it needs a terminal. Say no at any of them, and
# `just release` carries on from there. `--dry-run` shows the walk and runs
# none of it. Any other words steer the notes.
# Release slim (`just release minor`), asking before each step.
[group('release')]
[no-exit-message]
[positional-arguments]
release *ARGS:
    @python3 scripts/release.py "$@"

# Everything in the way is listed at once: another branch, uncommitted changes,
# main behind GitHub, notes left empty, a tool or the lab disk missing, and
# `just ci`. It changes nothing outside build/, and does not run the lab
# (scripts/release.py).
# Say whether slim could be released now, and what is in the way.
[group('release')]
[no-exit-message]
bless:
    @python3 scripts/release.py bless
