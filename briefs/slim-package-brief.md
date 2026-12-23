<!-- tug-brief: d33c362f -->
# Slim as a Swift package, with releases

**Purpose:** Another project cannot use slim without copying its files or cloning it and running its build script. Slim is to be something an Xcode project names by address and version, and gets. That needs versions, so slim also gets a proper way to release them.

---

## Purpose {#purpose}

Tug is the first project that needs this. It draws one thing with slim, the ground behind its cards, from a copy of slim inside its own checkout. That copy is to go, and the ways of replacing it that ask something of each developer were turned down, in the user's words: "Copying in files is terrible. Using git submodules is even worse. COME ON: It's almost 2027. There must be a better solution here." And then: "Let's use this Swift Package Manager approach … Let's give slim what it needs, then trim down Tug to take what it needs from slim."

This brief is what slim needs. What Tug does with it is `briefs/slim-adopt-brief.md` in Tug's repository.

A package is only as good as its releases, and slim has never had one. The user asked for "a proper release system for slim based on a `just release` command like we have in Tug".

---

## Evidence {#evidence}

The findings on the package marked verified come from a scratch clone of `main` at `a11a9c2`, made into a package and tagged there, and a small Swift app that named it by git URL and version. The host was macOS 27 with Xcode 27.2 and Apple clang 21.

**[F01] Slim builds as a package.** `swift build` compiled both products, the drawing and slak, in release. No change was needed to any C or Objective-C source file. **(verified)**

**[F02] An app that uses the package draws the same pixels.** The ground, 800 × 600 at 2x with a zoom of 0.8, was drawn offscreen by the app built with SwiftPM, by the same app built with `xcodebuild`, and by the same code linked to Tug's `libtugslim.a`. The three were byte-identical. Making the renderer took 62 to 67 ms in all of them, since each compiles its shaders from source. **(verified)**

**[F03] `#embed` does what the build script's generated files do.** A C file can take the bytes of the shader source and of the fonts directly from the files, by a path relative to itself, with no generation step. Two things came with it:

- The shader source is two files, and its `#include "slim_shader_types.h"` cannot be found at run time. Guarding that include with `__has_include` lets the two be embedded one after the other. This is the one source edit the trial made.
- Clang warns that `#embed` is a C23 extension, once per use, so under `-Werror` that warning has to be answered.

**(verified on Apple clang 21; [F15] for the older one)**

**[F04] Tug supports Xcode 26.3, whose own clang was not tried.** Only Xcode 27.2 is on this Mac, and Apple's download of 26.3 needs a sign-in. The nearest compiler that could be had was tried in its place [F15]. **(not verified)**

**[F05] The layers already divide cleanly.** `core/`, `metal/` and `appkit/` include nothing from `slak/`, and `slak/` includes them. **(verified, by grep)**

**[F06] Plain C files cannot import Objective-C headers through a module.** Slak's C files include `slim.h`, which the package resolves to the whole module, and the build failed until the Objective-C headers were put in a submodule marked `requires objc`. **(verified)**

**[F07] The headers sit in several folders, and a package publishes one.** An `include/` folder of symlinks to the public headers, with a module map, worked through a git checkout and left every `#include` as it is. **(verified)**

**[F08] An app carries only what it uses, if it strips dead code.** The same app was 117 KB built by `xcodebuild` with `DEAD_CODE_STRIPPING=YES` and 2.6 MB without. SwiftPM's own build came to 151 KB. No separate product for the fonts is needed to keep them out. **(verified)**

**[F09] A package cannot impose `-Werror`.** SwiftPM refuses unsafe flags in a package used by version. **(from SwiftPM's rules, not tried)**

**[F10] The repository is public, has no tags, and `main` is one commit ahead of GitHub.** **(verified)**

**[F11] For a Swift package, a release is a version tag on the repository.** SwiftPM reads the tags, takes the commit one names, and builds from source. Nothing is built, signed, notarized or uploaded, and a GitHub Release is a page for people that SwiftPM never reads. No file has to state the version. **(verified for the tag, with a local repository; nothing has been fetched from GitHub)**

**[F12] A published version cannot be taken back.** SwiftPM keeps a record of the commit behind each version it fetches from a remote, and refuses a version whose tag has moved. The record for Sparkle is on this Mac, under `~/.swiftpm/security/fingerprints`. Every `Package.resolved` holds the commit too. **(the record verified; the refusal is SwiftPM's documented behaviour, and did not show with a local repository, for which it kept no record)**

**[F13] What `just release` does in Tug.** `scripts/release.py` finds out where the release stands, then walks bump, draft the notes, show them, commit, verify, tag, push, bless, dispatch, watch. It prints each command that changes something and asks Y/n before running it. It can be stopped anywhere and run again to carry on, has `--dry-run`, and refuses on lint and on a red full test lane. The notes are drafted by one `claude -p` call that has no tools, are kept in `release-notes/<version>.md`, and are never drafted over once written. `just bless` is the read-only check that a release is ready. **(verified, read from the code)**

**[F14] Much of that is Tug's alone.** The bump across five files, the workflow it dispatches and watches, signing, the update feed, the Claude Code floor, and `--redo`, which retracts a published version and releases the number again. Slim has no hosted CI, and a hosted runner has no lab. **(verified, read from the code)**

**[F15] The clang of Swift 6.2.4 accepts `#embed`.** Swift.org's release list pairs Swift 6.2.4 with Xcode 26.3, and its toolchain carries clang 17. It was unpacked in a scratch directory, not installed, and used with the macOS 27 SDK of Xcode 27.2. A trial file embedded `slim_shader_types.h`, then `SlimShaders.metal` with its include guarded, then one font. It compiled as C (`-std=c11`, `-std=gnu11` and the default) and as Objective-C with ARC (with modules and without), for macOS 15 under `-Wall -Wextra -Werror`, and the program it made wrote out exactly the bytes of the files. Apple clang 21 did the same. Both refuse the file without `#pragma clang diagnostic ignored "-Wc23-extensions"` around the embeds, and both are content with it. This is close evidence and not proof: Xcode's clang is Apple's own build, and the two could differ. **(verified for swift.org's toolchain)**

---

## Decisions {#decisions}

**[B01] Two products, `Slim` and `Slak`.** `Slim` is `core/`, `metal/` and `appkit/`. `Slak` is `slak/`, and depends on `Slim`. It follows the layering of [F05]. Tug takes `Slim` alone today, and `Slak` is there for the native cards that come later.

**[B02] Nothing generated stands between a clone and a build.** The shaders and fonts are embedded with `#embed` from the files themselves [F03]. No build plugin, which would ask each user for trust, and no Metal toolchain, which is an 839 MB download. The package always embeds the shader source, which the system compiles when a renderer is made, as Tug does now.

**[B03] The files are embedded with `#embed`.** This was to be decided by trying Xcode 26.3. The clang that goes with its Swift release takes `#embed` [F15], so [B02] is done that way, with the C23 warning silenced by a pragma around the embeds and nowhere else. Xcode 26.3 itself is still to be tried. If it is ever found to refuse, the embedding files are generated and committed instead, with a check that fails when they are stale. The rest of this brief stands either way.

**[B04] `scripts/build.sh` stays, and embeds the same way.** It builds the demo, gallery, tests and lab programs, which the package does not. It keeps `-Wall -Wextra -Werror`, so it is where a warning fails [F09]. It may still compile the shaders ahead of time where the Metal toolchain is present, and the tests still draw with both.

**[B05] The font list cannot fall behind the folder.** `#embed` names each file, so a test fails when a font in `fonts/` is not embedded.

**[B06] The package is proved by using it.** A check builds a small Swift app against the package and compares the ground it draws with what `scripts/build.sh`'s library draws. A package that compiles and cannot be imported would pass anything less. It opens no window, so it may run on the host.

**[B07] The public headers are chosen.** `include/` holds only what an app is meant to call. Every header in it is a promise, and slim's are still changing. From `Slim`: the display list, the tokens, the components, the icons, the fonts, the renderer, the offscreen draw and the view. From `Slak`: the backend, the view, the surface, the container, the menu and the tooltip, with the three C headers of rules that those include. Left out are the shader types, shadows, vectors, symbols, the empty text-input seam, and slak's panel, motion, rows, parts and trace.

**[B08] No pixel and no behaviour changes.** The gallery's pages are byte-identical before and after, and the lab is green on macOS 15, 26 and 27. The faster drawing is a later version of the package.

**[B09] The first version is `0.1.0`, cut by `just release minor` after the arc joins.** While the major version is 0, a minor version may change the API and a patch may not. The README says so and advises an exact pin. Releasing is the user's act.

**[B10] The rules say what is now true.** `CLAUDE.md` says the build needs "no package manager". SwiftPM is Apple's and comes with Xcode, so the rule becomes that nothing beyond Apple's tools is needed. The README leads with adding the package, and tells an app to turn on dead-code stripping [F08].

**[B11] Packaging goes ahead of the drawing work.** `briefs/slim-move-brief.md` put the drawing first in its [B12]. Tug's adoption waits on this and not on that, and the drawing then reaches Tug as a version change.

**[B12] `just release [major|minor|patch]` is the one way slim is released, and it works as Tug's does.** It looks at where the release stands, shows each command that changes something, and asks Y/n before running it, Enter meaning yes. Checks that only read run without asking. Declining, or a failure, ends the run, and running it again carries on from there. `--dry-run` shows every step and runs none. Words after the component steer the notes. Somebody who has released Tug already knows how to release slim.

**[B13] The walk, in order:**

| Step | What it does | Asks |
|---|---|---|
| Check | On `main`, clean, not behind GitHub; the quick checks of [B16] | no |
| Number | The next version, from the newest tag | no |
| Draft | `release-notes/<version>.md`, from the commits since that tag | yes |
| Show | Prints the notes, and offers to open them | yes |
| Commit | The notes, and the version the README tells an app to name | yes |
| Verify | The full checks of [B16], on that commit | no |
| Push | `main` | yes |
| Try | A small Swift app fetches that commit from GitHub, builds, and draws the ground [B06] | no |
| Tag | An annotated tag, `<version>`, made and pushed | yes |
| Confirm | The same app, asking for the version by number | no |
| Page | The GitHub Release, its body the notes | yes |

**[B14] Everything is proved before the tag, because the tag is final.** By [F12] a version that is out stays out. So the package is fetched from GitHub by commit and used before any number is attached to it, and the confirm after the tag has little left to find. Tug's `--redo` does not come: a bad version is followed by the next patch, whose notes say so. A tag that was made and not pushed may still be moved. A version whose tag is out and whose page is not is finished first, unless work has gone on since and the user says no, which is the way past a version that turned out bad.

**[B15] The tag is the version, and nothing else holds it.** No version file and no constant in a header, since SwiftPM needs neither [F11]. The next number comes from the newest tag, and a release in progress is a notes file whose version has no tag on GitHub. The tag is the bare number, `0.1.0`, as Sparkle's are. The one other place that names a version is the README's install line, which the walk writes.

**[B16] Two lanes, named as Tug's are.** `just ci` is the host's quick checks: the scripts, the icon table, the tools' tests, `scripts/build.sh`, and the package used from Swift [B06]. `just ci-full` adds the lab on macOS 15, 26 and 27. The release runs the first before anything changes and the second before anything is pushed, and remembers the commit that passed, so carrying on does not run the lab twice. Without the lab disk there is no release.

**[B17] There is no hosted release run.** Tug has one because it builds and signs an app with credentials. Slim's release makes nothing but a tag, and the checks that matter are the lab's, which a hosted runner cannot run [F14].

**[B18] The notes are for somebody whose app uses slim.** One file per version in `release-notes/`, drafted as Tug's are, by one `claude -p` call with no tools, from the commits and from what changed in the public headers since the last tag. They say first what an app has to change, if anything. Written notes are never drafted over, and a release with unwritten notes is refused.

**[B19] A patch that changes a public header is questioned.** The headers in `include/` are compared with the last tag's. Under `patch`, a change to them is shown and the walk asks whether this is a minor version, since [B09] promises that a patch leaves the API alone. It asks and does not refuse, because a changed comment is harmless. Enter makes it a minor version, and no keeps it a patch.

**[B20] `just bless` is there on its own.** It says whether slim could be released now, listing everything in the way at once, and changes nothing. That includes a red `just ci`, which it runs, and a missing lab disk. It does not run the lab.

**[B21] The release script is slim's own file.** `scripts/release.py` starts from what [F13] describes, without what [F14] lists, in Python with the standard library alone. It needs nothing from Tug's checkout, by the rule of `briefs/slim-move-brief.md`. It is tested against a scratch repository standing in for GitHub, so no test pushes anything real.

---

## Non-goals {#non-goals}

- **Retracting a version.** [B14].
- **A hosted workflow, for releases or for tests.** [B17].
- **Raising the version in Tug.** Tug takes a new version by a commit of its own, as `briefs/slim-adopt-brief.md` there says. Releasing slim touches nothing in Tug.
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
5. `just ci` and `just ci-full` [B16].
6. The release script, its notes and `just bless`, tested against a scratch repository [B12] to [B15], [B18] to [B21].
7. The README and `CLAUDE.md`, with how to release [B10].
8. The verdict: the pages unchanged, the lab green on three systems, and `just release minor --dry-run` showing the whole walk to `0.1.0` [B08].

The arc releases nothing itself, since a release is cut from `main`. After it joins, the user runs `just release minor`, which pushes `main` and puts `0.1.0` on GitHub [B09]. Tug's arc waits for that.
