<!-- tug-brief: e58185a9 -->
# Slim as its own project: the move out of Tug

**Purpose:** Slim and slak live inside Tug's checkout and lean on it to build, to find their fonts and to be tested. They are to become a project and a framework of their own, in this repository, with nothing in Tug needed to build, run or check them.

---

## Purpose {#purpose}

The user's words: "I want it to graduate beyond Tug and become its own standalone project and framework, and then improve the project infrastructure and features." And: "Now that this project has *graduated*, we should go our own way."

This brief is the move alone. The work that follows it, in drawing, build, safety and packaging, is recorded here as direction, so that nothing decided now is lost, and each piece of it gets a brief of its own.

The basis for how things work, look and feel stays the component and theme examples taken from Tug, carried onto AppKit's behaviour as before.

---

## Evidence {#evidence}

**[F01] The repository is ready and empty.** `kocienda/slim` is private, holds one commit with an MIT `LICENSE`, and is cloned beside Tug's checkout. **(verified)**

**[F02] An arc's join is a squash.** History imported inside an arc would land as one commit. The import therefore cannot be a step of the arc. **(verified, read from the arc doctrine)**

**[F03] The history comes across whole.** Rebuilding each of the 23 commits that touch `tugslim/` from its own `tugslim` tree, with its author, dates and message, gives 23 commits and 167 files whose final tree is identical to Tug's `tugslim/`. It took 3 seconds. `git subtree split` had not finished after a minute, because it walks all of Tug's history. **(verified, rehearsed in a scratch clone)**

**[F04] These are the ties to Tug.** **(verified, read from the code)**

- `scripts/build.sh` reads the minimum macOS version, 15.0 today, from `tugapp/Info.plist`.
- `metal/SlimFonts.m` (`SlimDeckFontDirectory`) and `demo/main.m` find IBM Plex in `tugdeck/public/fonts`.
- `tools/tokens.ts` generates `core/gen/tokens.c` from the deck's theme files, through the deck's own PostCSS plugin.
- `tools/icons.ts` generates `core/gen/icons.c` from the `lucide-react` installed under `tugdeck/`, and from Tug's own icons in `tug-icons.tsx`.
- The WebKit oracle lives in `tugdeck/`, and the lab runs it.
- The lab scripts (`lab-slim`, `lab-slim-matrix`, `guest-slim`) live in Tug's `scripts/lab/` and share `lab-lib.sh`, `lab-slot` and the guest scripts with Tug's own app-tests.
- The recipes, the runner declarations and the notices live in Tug's `Justfile`, `.tugtool/config.toml` and `THIRD_PARTY_NOTICES.md`.

**[F05] The lab's two guest slots are shared by the whole machine.** macOS runs at most two guests at once. `lab-slot` guards them with the gates `lab-vm-1` and `lab-vm-2`, taken through `tugtool host gate`. **(verified, read from the code)**

**[F06] The Metal toolchain is installed and accepts slim's shaders.** Xcode 27.2 with Metal Toolchain 27B47, an 839 MB download. `SlimShaders.metal` compiles with `-Wall -Wextra -Werror` for macOS 15.0 into a 37 KB library. Until now the build embedded the shader source and compiled it when a renderer was made. **(verified)**

**[F07] An app that uses slim needs only Apple's compiler and frameworks.** A small Metal view linked against today's library came to 144 KB and ran. The linker took only the nine objects it used. **(verified)**

**[F08] IBM Plex Sans and Mono, Latin, are 16 files and 963 KB.** They are under the Open Font License. The components ask for the family by name, so an app without the font falls back to the system's. **(verified for size and use; the fallback is read from the code)**

**[F15] The pages also need Tug Keys, and an installed Plex hides a missing one.** Tug Keys is Tug's own font: six faces, 8 KB, under the Open Font License, copyright Ken Kocienda. It draws the key symbols and arrows that Plex lacks or draws thin, and it stands first in the font stacks of the tokens. With the 16 Plex faces alone, the chip, menu and tooltip pages differ from Tug's, 240 pictures of 1,120. With Tug Keys added, all 1,120 are identical, so no other face of Tug's is used. Core Text prefers an IBM Plex Sans installed on the Mac to one the program registered, so on a Mac that has it a gallery with broken fonts can draw the same pages as a good one. **(verified)**

**[F09] The 2,000-dot choke is one branch.** `SlimRenderer.m` has Core Graphics rasterize every rounded or gradient box on the CPU, keyed by its size, radii and colours. Dots that change shape miss that cache every frame, and the atlas never frees a cell. Measured offscreen on an M4 Max, 2,000 dots:

| Path | Encode on CPU | GPU |
|---|---|---|
| Today | 28.2 ms | 0.19 ms |
| The shader's own path, already there | 0.036 ms | 0.10 ms |

At 100,000 dots the shader path took 1.6 ms to encode and 0.74 ms on the GPU. Optimization is not the cause: the old path took 26.0 ms at `-O0`. **(verified)**

**[F10] The shader's boxes are close, and its borders are not.** Against Core Graphics in a small sample, flat and gradient boxes differed by at most 20 levels, at their edges. Bordered boxes differed by up to 59. **(verified)**

**[F11] Clang can enforce "no allocation" today.** With `nonallocating` and `-Wfunction-effects`, Apple's clang 21 flags `malloc` and any Objective-C message inside a marked function, which would have caught [F09]. **(verified)**

**[F12] Bounds checking is for C, a file at a time.** `-fbounds-safety` over the 20 C files gives 227 errors, 97 of them about string terminators. The display list alone has 27. It did not work on the Objective-C files, whose system modules failed to build under it. **(verified)**

**[F13] Lean suits the state machines.** The press logic and `slak_row_index_after` were modelled in Lean 4.37.1 with no added libraries. Six properties were proved, each file checking in under 1.5 s. The row model agreed with the compiled C on 9,408 inputs. A bug planted in the model broke two proofs, and the same bug planted in the C broke 91 comparisons. Lean also refused a false claim, which showed that a removed row's index must not be negative, a rule the C does not state. **(verified)**

**[F14] The licences.** Lean is Apache 2.0. CBMC is BSD 4-clause, with an advertising clause; its starter kit is MIT No Attribution. Lucide is ISC. **(verified, read from each repository)**

---

## Decisions {#decisions}

**[B01] The history is imported onto `main` before the arc opens.** By [F02] it cannot be done in the arc. The 23 commits are rebuilt as [F03] describes and merged with the `LICENSE` commit, so slim's files stand at the root of this repository: `core/`, `metal/`, `slak/`, `appkit/` and the rest. It is done on the user's go, since it writes to `main`.

*Done on 2026-12-23: the 23 commits are on `main`, and every file matches Tug's `tugslim/`.*

**[B02] The move changes no pixel and no behaviour.** The gallery's pages, drawn offscreen by the build in Tug and by the build here on the same machine, are byte-identical, and the lab is green on macOS 15, 26 and 27. A move that also changes drawing could not be told from a broken one.

**[B03] Nothing in Tug's checkout is needed to build, run or check slim.** Each tie in [F04] is cut. The minimum macOS version is stated here, and stays 15.0. A clone on a machine with no Tug checkout builds.

**[B04] The token and icon tables become slim's own source.** They move as they stand. The token generator does not come, because its input is Tug's theme files. The icon generator comes, reading a Lucide version this repository pins. Tug's own icons move as shapes in the table.

**[B05] Slim ships IBM Plex Sans and Mono.** The user's decision: "Let's ship this font in slim." They are embedded in the library as bytes, as the shaders are, because a static library has no resource folder to look in. They sit in objects of their own, so an app that never draws with them does not carry them. The Latin faces of [F08] ship; other scripts fall back to the system's fonts, as they do now where a web font is missing.

*Revised by [F15]: the six Tug Keys faces ship too, 22 in all, with their licence. This decision was to carry the fonts slim draws with, and [B02] lets no pixel change; the count of 16 had missed them.*

*They are registered with `CTFontManagerRegisterGraphicsFont`, which macOS 15 deprecates. The two calls it is deprecated for cannot do this: a descriptor made from data is refused at registration, and a URL needs a file. If a later macOS drops the call, the way left is to write the bytes to a temporary file and register that.*

**[B06] The shaders are compiled by Apple's Metal compiler, and the source stays as the fallback.** With the toolchain present, the build makes a Metal library with warnings as errors and embeds it. Without it, the build embeds the source as today, so somebody building slim from source needs no 839 MB download. The tests cover both from the one shader file.

**[B07] Slim's lab scripts are copied here with the shared pieces they need, and the two gates keep their names.** Tug keeps its own copies for its app-tests. Both projects take `lab-vm-1` and `lab-vm-2`, or together they would start a third guest [F05]. `tugtool` may be used by the lab scripts, which run only on a developer's machine, and never by the build.

**[B08] The WebKit oracle does not come.** Slim is no longer judged against WebKit. AppKit is the reference for behaviour, and AppKit and the user's eye for looks. The code written to match WebKit's pixels moves unchanged, by [B02], and is removed by the drawing work [B12].

**[B09] Lean and CBMC are development tools: pinned, installed as they are, and never copied in.** An app that uses slim needs neither, and nothing of either is in what slim ships. Slim's own proofs are slim's source. A changed CBMC would be a fork of its own.

**[B10] `THIRD_PARTY_NOTICES.md` has two parts.** *Included in slim* carries Lucide, IBM Plex and Tug Keys, with their licence texts, which an app that ships those parts passes on. *Tools used to develop slim* names Lean and CBMC, the second with its requested acknowledgement. A file that adapts someone's code carries its own notice.

**[B11] The repository is one a person can walk into.** It gains a README, a `.gitignore`, a `CLAUDE.md` with the rules that hold for slim (warnings are errors, the lab is the verdict and never the edit loop, no test input on the host), a `Justfile`, a `.tugtool/config.toml` with its runners and surfaces, and the 14 slim and slak briefs from Tug as history.

**[B12] The direction after the move, in order.** Each is a brief of its own later:

1. **Simple, wicked fast drawing.** Simplifying comes first: the code that copies WebKit's pixels goes, listed below, and what is left is slim's own way of drawing, small enough to be made fast. Then the GPU draws every box and every moving path. Text and icons stay as cached pictures, with shaped lines kept between frames. Elements are kept by id and only changes are sent. Slak keeps bitmaps for still controls and hosts a Metal layer for a moving scene. The WebKit-matching code goes: Core Graphics boxes and dither, colour rounding, border inset, box-blur shadows, 8-bit group rounding, the line-break table and 1/64 px layout units. Core Text's glyph smoothing and placement stay, as do edges snapped to device pixels. Text may wrap or sit slightly differently. The bar is 10,000 moving shapes in under 1 ms of CPU, no allocation in a steady frame, and nothing at all for a still window. It ends at the user's eye.
2. **Build schemes and opt-in safety.** Debug, release and check builds. Unmarked code stays plain C; `slim_safe.h` offers `SLIM_FRAME`, `SLIM_COUNTED`, `SLIM_REQUIRES`, `SLIM_ENSURES`, `SLIM_OWNS`, `SLIM_BORROWS` and `SLIM_CHECKED`. Clang checks what it can and a small check of our own the rest. CBMC reads the contracts, and Lean proves the state machines. It follows the drawing work, which rewrites the code it would mark.
3. **Packaging.** A Swift package, and a prebuilt zip with the library and headers.
4. **Accessibility**, and **drag to reorder**, which come from Tug's list of open work.

**[B13] A public function checks what it is given, in every build.** Slim can prove its own code and never a stranger's call. Only a proven contract between slim's own functions may be handed to the optimizer as a fact.

---

## Open Questions {#open-questions}

- **What is a slim theme written in?** After [B04] the token table is 20,000 lines of C that nobody would edit by hand. The move does not need an answer. The first change to a theme does.

---

## Non-goals {#non-goals}

- **Any change to drawing, speed or API.** The one-line switch of [F09] is tempting and waits for the drawing work, because its borders are not right yet [F10].
- **Renaming anything.** The `slim_` and `slak_` names stay. The built files drop the `tug` prefix, which is all the renaming there is.
- **Tug adopting this repository.** Tug keeps a trimmed copy, by a brief of its own there.
- **Writing a prover.** Rejected: a prover is worth its trust, and Lean has earned it.
- **Copying CBMC's source in.** Rejected for its size and its advertising clause [F14].
- **Making the repository public, or hosted CI.** Neither was asked for, and a hosted runner has no lab.

---

## Exit {#exit}

**An arc**, `slim-move`, opened once the import of [B01] is on `main`. A sketch of its steps, in order:

1. Take the reference: the gallery's pages from Tug's build, kept for [B02].
2. The build stands alone: the version, the output names, `.gitignore`, the `Justfile` [B03].
3. The tables become source, and the icon generator reads a pinned Lucide [B04].
4. The fonts, embedded and registered by one call, in place of the search for Tug's folder [B05].
5. The shaders through the Metal compiler, with the source as the fallback, and both tested [B06].
6. The lab scripts, with the readings, the replay and the comparison tool [B07].
7. The README, `CLAUDE.md`, notices, configuration and briefs [B10], [B11].
8. The verdict: a clean clone builds with no Tug beside it, the pages match, and the lab is green on three systems.
