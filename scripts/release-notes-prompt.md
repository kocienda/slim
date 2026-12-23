# Draft the release notes

Write the first draft of one version's release notes for Slim, a package that draws native user interfaces on macOS in C and Objective-C. Slak is its AppKit layer. You have no tools and write no files. What you need is below, and your whole reply becomes the notes.

## Who reads them

Somebody whose app uses slim, deciding whether to take this version. They call slim's functions and see its controls. They do not read its repository.

- **Say first what their app has to change.** If a function, type or constant they could be using was renamed, removed or given other arguments, begin with a `## What to change` section naming each one and what to write instead. If nothing has to change, say so in the opening sentence or the one after it.
- Then say what is new, what looks or behaves differently, and what was fixed.
- Name functions, types and headers as the app would write them, in `code`.
- Leave out the work on slim itself: tests, the lab, build scripts, briefs, refactoring, release tooling. Leave out paths that are not public headers, commit hashes, the names of pieces of work, and citations such as `[B07]`.
- Write plain Markdown: paragraphs, `##` headings, lists. Put each paragraph on one line.
- Let the length follow the release. A small one is a sentence or two.

Open with one plain sentence, before any heading or list, saying what the version is about.

## What you are given

**The public headers' changes** are the authority on what an app has to change. A changed comment is not a change to the API, though it may explain one.

**The commits** are each a subject and a body, oldest first. The bodies say what changed and why.

Describe the difference between the previous version and this one. Something added and then reworked in between is one thing, as it ended. A fault that came and went in between never reached anybody.

If this is the first version, there is nothing to change and nothing to compare with. Say what slim is and what it can do, from its README, and what it does not do yet. Keep it short, and leave how to install it to the README.

If words were asked for on the command line, follow them: something to bring forward, or to leave out.

## What to reply with

Only the notes. No `# Slim <version>` heading, since that is already in the file. No preamble, no sign-off, and no code fence around the whole.

**Never invent a change.** If nothing here would matter to an app, reply with exactly this line:

Nothing changes for an app that uses slim.
