# The lab

Slim's tests and driven readings run in throwaway macOS guests, one for each system slim supports, and never on the Mac you work at: they open windows, take the pointer and post input.

```sh
just test-slim                    # the suite on macOS 15, 26 and 27
just test-slim --os sequoia       # on one of them
just slim-reading R35             # a reading, driven, on all three
```

A run builds slim on this Mac, clones a golden base for each system, runs in the clone and deletes it. What each guest wrote is in `build/lab/<system>/`.

## What a machine needs

- Apple silicon, on macOS 26 or newer. The macOS 27 base is in a disk format that macOS 15 cannot run.
- [Tart](https://tart.run) 2.33 or newer: `brew install openai/tools/tart`.
- The lab disk at `/Volumes/Lab-A`, or `LAB_ROOT` set to a folder that stands in for it. The guests live in its `tart/` folder (`TART_HOME`).
- The three bases named in [`matrix.json`](matrix.json).
- Apple's Metal compiler: `xcodebuild -downloadComponent MetalToolchain`. Slim builds without it, but the case that compares the compiled shaders with their source is then skipped on every system, and the run counts that as red.
- Tug's `tugtool` on `PATH`. macOS runs at most two guests at once, and `lab-slot` holds them to two with `tugtool`'s machine-wide gates `lab-vm-1` and `lab-vm-2`. Tug's own lab runs take the same two gates, so keep their names. Only the lab uses `tugtool`; building slim does not.

## The bases

Each base is a Cirrus image, cloned once and never run directly. Its account is `admin`, with the password `admin`, and it has System Integrity Protection off, which is what lets a reading grant itself the right to post input. For each system:

```sh
export TART_HOME=/Volumes/Lab-A/tart
tart pull ghcr.io/cirruslabs/macos-sequoia-base:latest
tart clone ghcr.io/cirruslabs/macos-sequoia-base:latest base-sequoia
```

The other two are `macos-tahoe-base` as `base-tahoe` and `macos-golden-gate-base` as `base-golden-gate`. Tug's lab uses the same three bases, so a Mac set up for Tug has them already.

If a guest boots but `tart exec` gets no answer, its base is older than the installed Tart can talk to: pull it again.

## The scripts

| Script | What it does |
|---|---|
| `lab-slim-matrix` | Builds and stages slim once, then runs `lab-slim` for each system |
| `lab-slim` | One system: takes a slot, clones, boots, runs, collects, deletes |
| `guest-slim` | The half that runs inside the guest |
| `lab-slot` | Runs a command while holding one of the two slots |
| `lab-new`, `lab-wipe` | Make and delete a throwaway clone |
| `lab-lib.sh` | What the others share |

`lab-slim <base> --keep` leaves the guest behind, stopped, and prints the command that deletes it.
