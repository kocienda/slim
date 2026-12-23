# Slim

Slim draws native macOS interfaces in C and Objective-C. Slak is its AppKit layer: slim's controls behaving as AppKit's own do. [`README.md`](README.md) says what each folder holds, and `just` lists the commands.

## Rules

- **Warnings are errors**, in C, Objective-C and Metal. `scripts/build.sh` compiles with `-Wall -Wextra -Werror`. Fix the cause; do not silence one.
- **The build needs only Apple's tools.** No package manager, no generator, no `tugtool`, and nothing from another checkout. `tools/` and `scripts/lab/` may use Bun and `tugtool`, since only a developer runs them.
- **AppKit is the reference for behaviour.** What slak does is what AppKit was seen to do in a reading, not what its documentation suggests. A decision that departs from AppKit says so where it is made. `READING.md`, *AppKit beside slak*, holds the readings.
- **Slim runs on macOS 15.0 and later.** `MIN_MACOS` in `scripts/build.sh` is the one place that says so. A look or behaviour that differs between macOS 15, 26 and 27 is checked on all three.
- **`core/gen/icons.c` is generated.** Edit `tools/icons.ts` or `tools/own-icons.ts` and run `just slim-icons`. `core/gen/tokens.c` is source, in spite of its folder: edit it directly.
- **What others made is noticed.** Anything new that ships in slim goes in `THIRD_PARTY_NOTICES.md` under *Included in slim*, with its license text.

## Testing

**The lab is the verdict.** Tests and driven readings run in virtual machines on macOS 15, 26 and 27: `just test-slim` for the suite, `just slim-reading <Rn>` for a reading of AppKit beside slak. A case skipped on every system fails the run. Without the lab disk these commands fail; they never fall back to this Mac. [`scripts/lab/README.md`](scripts/lab/README.md) says how the lab is set up.

**No test input on the host.** Never run `build/slim-tests`, `build/slim-drive` or `scripts/reading.sh` on this Mac. They open windows and take the pointer and keyboard from whoever is using it, and they show nothing about the other two systems.

These are safe on the host, because they open no window and post no input:

| Command | What it answers |
|---|---|
| `bash scripts/build.sh` | Whether everything compiles |
| `just slim-replay [sections]` | Whether slak's lists still do what AppKit's did, in seconds |
| `just slim-gallery --page <name> --out <png>` | What a page looks like. Add `--backend slak` for the other backend |
| `scripts/pages.sh compare <gallery> <dir>` | Whether every page is still byte for byte what it was; `scripts/pages.sh` says how to keep a set to compare with |
| `just slim-icons --check`, `bun test tools` | Whether the icon table is current and the tools work |
| `shellcheck -x scripts/*.sh scripts/lab/lab-* scripts/lab/guest-slim` | Whether the scripts are sound |

**The lab is never the edit loop.** Work against the commands above, and run the lab once when the work is finished. After a change to a list's behaviour, replay it, then take the readings in the lab and set the two sides together with `just slim-compare <Rn>`. When a reading's own steps changed, freeze AppKit's side again with `bun tools/transcript.ts freeze <section>`.

## Words

- **The deck** is Tug's web interface, whose components slim's controls were ported from. **The oracle** compared the two in WebKit. Both are in Tug, and slim is no longer judged by them.
- **A reading** is one gesture made in AppKit's controls and in slak's, with both writing down what happened. Its name is a number, such as R35.
- **The briefs** record what was found and decided. `[B07]` in a comment is a decision in the brief it names. Those from before slim left Tug name files under `tugslim/`; drop that folder and the path holds here.
