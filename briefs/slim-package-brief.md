<!-- tug-brief: d33c362f -->
# Slim as a Swift package

**Purpose:** Another project cannot use slim without copying its files or cloning it and running its build script. Slim is to be something an Xcode project names by address and version, and gets.

---

## Purpose {#purpose}

Tug is the first project that needs this. It draws one thing with slim, the ground behind its cards, from a copy of slim inside its own checkout. That copy is to go, and the ways of replacing it that ask something of each developer were turned down, in the user's words: "Copying in files is terrible. Using git submodules is even worse. COME ON: It's almost 2027. There must be a better solution here." And then: "Let's use this Swift Package Manager approach … Let's give slim what it needs, then trim down Tug to take what it needs from slim."

This brief is what slim needs. What Tug does with it is `briefs/slim-adopt-brief.md` in Tug's repository.

---

## Evidence {#evidence}

The findings marked verified come from a scratch clone of `main` at `a11a9c2`, made into a package and tagged there, and a small Swift app that named it by git URL and version. The host was macOS 27 with Xcode 27.2 and Apple clang 21.

**[F01] Slim builds as a package.** `swift build` compiled both products, the drawing and slak, in release. No change was needed to any C or Objective-C source file. **(verified)**

**[F02] An app that uses the package draws the same pixels.** The ground, 800 × 600 at 2x with a zoom of 0.8, was drawn offscreen by the app built with SwiftPM, by the same app built with `xcodebuild`, and by the same code linked to Tug's `libtugslim.a`. The three were byte-identical. Making the renderer took 62 to 67 ms in all of them, since each compiles its shaders from source. **(verified)**

**[F03] `#embed` does what the build script's generated files do.** A C file can take the bytes of the shader source and of the fonts directly from the files, by a path relative to itself, with no generation step. Two things came with it:

- The shader source is two files, and its `#include "slim_shader_types.h"` cannot be found at run time. Guarding that include with `__has_include` lets the two be embedded one after the other. This is the one source edit the trial made.
- Clang warns that `#embed` is a C23 extension, once per use, so under `-Werror` that warning has to be answered.

**(verified on Apple clang 21 only)**

**[F04] Tug supports Xcode 26.3, whose clang was not tried.** Whether it accepts `#embed` is unknown. **(not verified)**

**[F05] The layers already divide cleanly.** `core/`, `metal/` and `appkit/` include nothing from `slak/`, and `slak/` includes them. **(verified, by grep)**

**[F06] Plain C files cannot import Objective-C headers through a module.** Slak's C files include `slim.h`, which the package resolves to the whole module, and the build failed until the Objective-C headers were put in a submodule marked `requires objc`. **(verified)**

**[F07] The headers sit in several folders, and a package publishes one.** An `include/` folder of symlinks to the public headers, with a module map, worked through a git checkout and left every `#include` as it is. **(verified)**

**[F08] An app carries only what it uses, if it strips dead code.** The same app was 117 KB built by `xcodebuild` with `DEAD_CODE_STRIPPING=YES` and 2.6 MB without. SwiftPM's own build came to 151 KB. No separate product for the fonts is needed to keep them out. **(verified)**

**[F09] A package cannot impose `-Werror`.** SwiftPM refuses unsafe flags in a package used by version. **(from SwiftPM's rules, not tried)**

**[F10] The repository is public, has no tags, and `main` is one commit ahead of GitHub.** **(verified)**

---

## Decisions {#decisions}

**[B01] Two products, `Slim` and `Slak`.** `Slim` is `core/`, `metal/` and `appkit/`. `Slak` is `slak/`, and depends on `Slim`. It follows the layering of [F05]. Tug takes `Slim` alone today, and `Slak` is there for the native cards that come later.

**[B02] Nothing generated stands between a clone and a build.** The shaders and fonts are embedded with `#embed` from the files themselves [F03]. No build plugin, which would ask each user for trust, and no Metal toolchain, which is an 839 MB download. The package always embeds the shader source, which the system compiles when a renderer is made, as Tug does now.

**[B03] Xcode 26.3 is checked first, and decides how [B02] is done.** If its clang refuses `#embed`, the embedding files are generated and committed instead, with a check that fails when they are stale. The rest of this brief stands either way.

**[B04] `scripts/build.sh` stays, and embeds the same way.** It builds the demo, gallery, tests and lab programs, which the package does not. It keeps `-Wall -Wextra -Werror`, so it is where a warning fails [F09]. It may still compile the shaders ahead of time where the Metal toolchain is present, and the tests still draw with both.

**[B05] The font list cannot fall behind the folder.** `#embed` names each file, so a test fails when a font in `fonts/` is not embedded.

**[B06] The package is proved by using it.** A check builds a small Swift app against the package and compares the ground it draws with what `scripts/build.sh`'s library draws. A package that compiles and cannot be imported would pass anything less. It opens no window, so it may run on the host.

**[B07] The public headers are chosen.** `include/` holds only what an app is meant to call. Every header in it is a promise, and slim's are still changing.

**[B08] No pixel and no behaviour changes.** The gallery's pages are byte-identical before and after, and the lab is green on macOS 15, 26 and 27. The faster drawing is a later version of the package.

**[B09] The first version is `0.1.0`, and it is tagged on `main` after the arc joins.** While the major version is 0, the API may change in any minor version, and the README says so and advises an exact pin. The push and the tag are the user's to make or to ask for.

**[B10] The rules say what is now true.** `CLAUDE.md` says the build needs "no package manager". SwiftPM is Apple's and comes with Xcode, so the rule becomes that nothing beyond Apple's tools is needed. The README leads with adding the package, and tells an app to turn on dead-code stripping [F08].

**[B11] Packaging goes ahead of the drawing work.** `briefs/slim-move-brief.md` put the drawing first in its [B12]. Tug's adoption waits on this and not on that, and the drawing then reaches Tug as a version change.

---

## Non-goals {#non-goals}

- **A prebuilt zip.** Promised with the package by `briefs/slim-move-brief.md` and dropped here, since nothing needs one.
- **Faster or simpler drawing, or any API change.** [B08].
- **Moving the headers or sources into SwiftPM's usual folders.** The symlinks of [F07] make it unnecessary.
- **Publishing the demo, gallery or test programs as products.** They are for working on slim.
- **CocoaPods, Carthage or a package registry.** A git address is enough.

---

## Exit {#exit}

**An arc**, `slim-package`. A sketch of its steps, in order:

1. Try `#embed` with Xcode 26.3, and settle [B03].
2. Embed the shaders and fonts, in the build script too, with the font check [B02], [B04], [B05].
3. The package: `Package.swift`, `include/` and the module map [B01], [B07].
4. The check that uses it from Swift [B06].
5. The README and `CLAUDE.md` [B10].
6. The verdict: the pages unchanged, and the lab green on three systems [B08].

After it joins, `main` is pushed and `0.1.0` tagged [B09]. Tug's arc waits for that tag.
