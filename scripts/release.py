#!/usr/bin/env python3
"""Release slim, one confirmed command at a time.

Usage:
  release.py [major|minor|patch] [--dry-run] [words for the notes...]
  release.py bless

For a Swift package a release is a tag: `0.1.0`, on the commit an app gets when
it asks for that version. The tag is the version and nothing else holds it, so
the next number comes from the newest tag on GitHub, and a release in progress
is a file in release-notes/ whose version has no tag there. Without a component
the next version is a patch.

The walk, in order:

  check     on main, clean, not behind GitHub, and `just ci`
  number    the next version
  draft *   its notes, release-notes/<version>.md, by one call to claude
  show *    the notes
  commit *  the notes, and the version in the README's install line
  verify    `just ci-full` on that commit, the lab included
  push *    main
  try       a Swift app uses that commit, fetched from GitHub
  tag *     that commit, and push the tag
  confirm   the same app asks for the version by number
  page *    the release's page on GitHub

The tag comes after the try because it is final: Swift's package manager
refuses a version whose tag has moved. A pushed tag is never moved, and a bad
version is followed by the next patch.

Each * is asked about first, its commands printed, and Enter means yes. The
rest only read, and run without asking. Saying no, or a failure, ends the run,
and `just release` again looks at where the release stands and carries on from
there. `--dry-run` prints the whole walk and runs none of it, and says what
would stop a real one.

`bless` says whether slim could be released now. It lists everything in the way
at once, and changes nothing outside build/.

It needs git, gh, just and claude, the lab disk, and Python's standard library.
"""

import difflib
import os
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTES = "release-notes"
PROMPT = ROOT / "scripts" / "release-notes-prompt.md"

# The one call that drafts the notes. It has no tools, so it reads nothing but
# what it is handed and cannot touch the tree.
DRAFT = [
    "claude", "-p", "--model", "sonnet", "--tools", "",
    "--output-format", "text", "--no-session-persistence",
]
QUICK_CHECKS = ["just", "ci"]
FULL_CHECKS = ["just", "ci-full"]
USE_PACKAGE = ["bash", "scripts/check-package.sh"]

# The line in the README that adds the package to an app, around its version.
INSTALL = re.compile(r'(\.package\(url: "https://github\.com/kocienda/slim\.git", exact: ")[^"]*("\))')

COMPONENTS = ("major", "minor", "patch")
VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")

# A read that takes longer is a network that is not answering.
READ_TIMEOUT = 30

# What to type to carry on, and whether this only shows the walk. main() sets
# both.
INVOCATION = "just release"
DRY_RUN = False

# The release's commit, in a dry run that has not made it.
UNMADE = "RELEASE_COMMIT"


# Saying things.


def say(text=""):
    print(text, flush=True)


def refuse(text):
    """End a run that has changed nothing. A dry run says so and goes on."""
    say()
    if DRY_RUN:
        say(f"A real run would stop here: {text}")
        return
    print(f"release: {text}", file=sys.stderr, flush=True)
    sys.exit(1)


def stop(text, status=1):
    """End a run part-way, and say how to carry on."""
    say()
    say(text)
    say(f"To carry on from here: {INVOCATION}")
    sys.exit(status)


def decline(text):
    """End a run because somebody said no, which is not a failure."""
    stop(text, 0)


def shell(argv):
    """A command as a person would type it."""
    def word(text):
        if re.fullmatch(r"[A-Za-z0-9_./=:@-]+", text):
            return text
        return "'" + text.replace("'", "'\\''") + "'"
    return " ".join(word(text) for text in argv)


def ask(question, also=""):
    """The answer's letter: y, which Enter is, n, or one of `also`. A dry run
    goes on as Enter would. With nobody there to answer the run ends."""
    choices = "/".join(["Y", *also, "n"])
    if DRY_RUN:
        say(f"  {question} [{choices}] (not asked; going on as if yes)")
        return "y"
    while True:
        try:
            answer = input(f"  {question} [{choices}] ").strip().lower() or "y"
        except EOFError:
            say()
            stop("There was nobody to answer. Run it in a terminal.")
        if answer in ("yes", "no"):
            answer = answer[0]
        if answer in ("y", "n", *also):
            return answer


def commands(why, *argvs):
    """Print commands that change something and ask once for all of them. True
    if they are to run, which in a dry run they never are."""
    say()
    say(why)
    for argv in argvs:
        say(f"    {shell(argv)}")
    if DRY_RUN:
        say("  Not run.")
        return False
    if ask("Run it?" if len(argvs) == 1 else "Run them?") == "n":
        decline("It was not run.")
    return True


def change(*argvs, given=None):
    """Run commands somebody has said yes to, up to the first that fails."""
    for argv in argvs:
        done = subprocess.run(argv, cwd=ROOT, input=given, encoding="utf-8", check=False)
        if done.returncode != 0:
            stop(f"`{shell(argv)}` failed, with status {done.returncode}.")


def passes(argv, folder=ROOT):
    """Run a check, which says for itself what is wrong."""
    say()
    say(f"    {shell(argv)}")
    if DRY_RUN:
        say("  Not run.")
        return True
    return subprocess.run(argv, cwd=folder, stdin=subprocess.DEVNULL, check=False).returncode == 0


# Reading. Nothing here changes anything.


def attempt(argv):
    """A finished read, or None if it did not answer. With no input, a tool
    that would ask for a password fails instead of waiting."""
    try:
        return subprocess.run(
            argv, cwd=ROOT, capture_output=True, stdin=subprocess.DEVNULL,
            encoding="utf-8", errors="replace", timeout=READ_TIMEOUT, check=False,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None


def read(*argv):
    """What a command printed, or None if it failed."""
    done = attempt(argv)
    return done.stdout if done and done.returncode == 0 else None


def holds(*argv):
    return read(*argv) is not None


def numbers(version):
    return tuple(int(part) for part in version.split("."))


def bump(version, component):
    major, minor, patch = numbers(version or "0.0.0")
    return {
        "major": f"{major + 1}.0.0",
        "minor": f"{major}.{minor + 1}.0",
        "patch": f"{major}.{minor}.{patch + 1}",
    }[component]


def component_between(old, new):
    """Which component takes `old` to `new`, or None if none does."""
    return next((c for c in COMPONENTS if bump(old, c) == new), None)


def github_refs():
    """Every branch and tag on GitHub with its commit, or None if it does not
    answer. It asks and does not fetch, so no ref here moves."""
    listing = read("git", "ls-remote", "--heads", "--tags", "origin")
    if listing is None:
        return None
    refs = {}
    for line in listing.splitlines():
        sha, _, ref = line.partition("\t")
        # An annotated tag is listed twice, the second time as `<tag>^{}`
        # with the commit it is on.
        refs[ref[:-3] if ref.endswith("^{}") else ref] = sha
    return refs


def changed_paths():
    """Every path git calls changed or untracked, both sides of a rename."""
    listing = read("git", "status", "--porcelain", "-z", "-uall")
    if listing is None:
        stop("git status failed, so what is uncommitted is not known.")
    fields = iter(listing.split("\0"))
    paths = []
    for field in fields:
        if field:
            paths.append(field[3:])
            if field[0] in "RC":
                paths.append(next(fields))
    return paths


def notes_path(version):
    return f"{NOTES}/{version}.md"


def without_heading(notes):
    """The notes themselves, or "" if none are written."""
    lines = notes.strip().splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(lines).strip()


def notes_body(version):
    return without_heading((ROOT / notes_path(version)).read_text(encoding="utf-8"))


def readme():
    return (ROOT / "README.md").read_text(encoding="utf-8")


def naming(version, text):
    """The README with its install line asking for `version`."""
    return INSTALL.sub(lambda line: line[1] + version + line[2], text)


def uncommitted(state_version, changed):
    """What is changed besides a release in progress, which may have its notes
    and the README's install line written and not yet committed."""
    own = set()
    if state_version:
        own.add(notes_path(state_version))
        if readme() == naming(state_version, read("git", "show", "HEAD:README.md") or ""):
            own.add("README.md")
    return [path for path in changed if path not in own]


def committed(version):
    """Whether HEAD has the version's notes as they are here, and names it."""
    ours = {notes_path(version), "README.md"}
    return (holds("git", "cat-file", "-e", f"HEAD:{notes_path(version)}")
            and not ours & set(changed_paths()) and readme() == naming(version, readme()))


def head():
    return (read("git", "rev-parse", "HEAD") or "").strip()


def verified_file():
    """Where the commit that last passed the full checks is remembered."""
    return ROOT / (read("git", "rev-parse", "--git-path", "slim-release-verified") or "").strip()


def is_verified(commit):
    path = verified_file()
    return path.is_file() and path.read_text().strip() == commit


def public_headers(rev):
    """The public headers at a commit, name to text. include/ holds links, so
    each is followed to the header itself."""
    listing = read("git", "ls-tree", "-r", "-z", rev, "--", "include/") or ""
    headers = {}
    for entry in filter(None, listing.split("\0")):
        mode, path = entry.split(" ", 1)[0], entry.split("\t", 1)[1]
        text = read("git", "show", f"{rev}:{path}") or ""
        if mode == "120000":
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), text))
            text = read("git", "show", f"{rev}:{target}") or ""
        headers[path[len("include/"):]] = text
    return headers


def header_changes(since):
    """The public headers that differ between a commit and HEAD, name to diff.
    With no commit to compare with, every header is new."""
    old = public_headers(since) if since else {}
    new = public_headers("HEAD")
    return {
        name: "\n".join(difflib.unified_diff(
            old.get(name, "").splitlines(), new.get(name, "").splitlines(),
            f"{name} before" if name in old else "/dev/null",
            f"{name} now" if name in new else "/dev/null", lineterm="",
        ))
        for name in sorted(old.keys() | new.keys())
        if old.get(name) != new.get(name)
    }


class State:
    """Where the release stands, read from this checkout and from GitHub."""

    def __init__(self):
        self.branch = (read("git", "branch", "--show-current") or "").strip()
        self.head = head()
        self.changed = changed_paths()

        refs = github_refs()
        self.answered = refs is not None
        refs = refs or {}
        self.main = refs.get("refs/heads/main")
        self.tags = {
            ref[len("refs/tags/"):]: sha for ref, sha in refs.items()
            if ref.startswith("refs/tags/") and VERSION.fullmatch(ref[len("refs/tags/"):])
        }

        # The newest version, its commit, and whether it has its page on
        # GitHub. No version yet is None; a page nobody could see is too.
        self.newest = max(self.tags, key=numbers, default=None)
        self.since = self.tags.get(self.newest)
        self.page = self.newest and self._has_page(self.newest)

        # Notes with no tag: a release in progress.
        self.untagged = sorted(
            (path.stem for path in (ROOT / NOTES).glob("*.md")
             if VERSION.fullmatch(path.stem) and path.stem not in self.tags),
            key=numbers,
        )
        self.version = self.untagged[0] if len(self.untagged) == 1 else None

        span = f"{self.since}..HEAD" if self.since else "HEAD"
        self.commits = (read("git", "rev-list", span) or "").split()
        self.log = read("git", "log", "--reverse", "--format=%s%n%n%b", span) or ""

    def _has_page(self, version):
        asked = attempt(["gh", "api", f"repos/{{owner}}/{{repo}}/releases/tags/{version}"])
        if asked and asked.returncode == 0:
            return True
        return False if asked and "HTTP 404" in asked.stderr else None

    @property
    def unfinished(self):
        """The newest version, if it is tagged and all it lacks is its page."""
        return self.newest if self.page is False and not self.untagged else None

    @property
    def only_unfinished(self):
        """Whether that page is all there is to do."""
        return bool(self.unfinished and not self.commits)


def report(state):
    say(f"  newest version   {state.newest or 'none yet'}"
        + ("" if state.page is not False else ", with no page on GitHub"))
    if state.version:
        say(f"  in progress      {state.version}, from {notes_path(state.version)}")
    since = f"since {state.newest}" if state.newest else "in all"
    say(f"  commits          {len(state.commits)} {since}")
    say(f"  HEAD             {state.head[:9]} on {state.branch or 'no branch'}")


def in_the_way(state):
    """Everything that would stop a release now, short of running the checks."""
    found = []

    if state.branch != "main":
        found.append(f"This is {state.branch or 'no branch'}, and a release is made from main.")

    dirt = uncommitted(state.version, state.changed)
    if dirt:
        more = f" and {len(dirt) - 5} more" if len(dirt) > 5 else ""
        found.append(f"There are uncommitted changes: {', '.join(dirt[:5])}{more}.")

    if not state.answered:
        found.append("GitHub did not answer, so the newest version is not known.")
    else:
        behind = state.main and not holds("git", "merge-base", "--is-ancestor", state.main, "HEAD")
        if behind:
            found.append(f"main on GitHub has commits this checkout does not, up to {state.main[:9]}. Pull them.")
        elif state.since and not holds("git", "merge-base", "--is-ancestor", state.since, "HEAD"):
            found.append(f"{state.newest} is on {state.since[:9]}, which is not in what would be released.")
        elif not state.commits and not state.unfinished:
            found.append(f"There is nothing to release: no commits since {state.newest}.")

        if len(state.untagged) > 1:
            found.append(f"More than one version has notes and no tag: {', '.join(state.untagged)}. Keep one.")
        elif state.version and not component_between(state.newest, state.version):
            after = ", ".join(bump(state.newest, c) for c in reversed(COMPONENTS))
            found.append(f"{notes_path(state.version)} has no tag and is not the next version, which is one of {after}.")
    if state.version and not notes_body(state.version):
        found.append(f"{notes_path(state.version)} has nothing in it. "
                     "Write it, or delete it and have it drafted.")
    if not INSTALL.search(readme()):
        found.append("README.md has no line that adds the package, so there is nowhere to name the version.")

    if shutil.which("gh") is None:
        found.append("gh is not installed, and it makes the page on GitHub.")
    elif not holds("gh", "auth", "status"):
        found.append("gh is not signed in. Run `gh auth login`.")
    elif state.newest and state.page is None:
        found.append(f"GitHub did not say whether {state.newest} has its page.")

    if not state.only_unfinished:
        if not state.version and shutil.which("claude") is None:
            found.append("claude is not installed, and it drafts the notes.")
        lab = os.environ.get("LAB_ROOT") or "/Volumes/Lab-A"
        if not Path(lab).is_dir() and not is_verified(state.head):
            found.append(f"The lab disk is not at {lab}, and slim is tested only in the lab.")

    return found


def tell(problems):
    say()
    say("In the way of a release:")
    for problem in problems:
        say(f"  - {problem}")


# The walk.


def check(state):
    problems = in_the_way(state)
    if problems:
        tell(problems)
        refuse("not with these in the way. Nothing was changed.")
    if not passes(QUICK_CHECKS):
        refuse("the quick checks failed. Nothing was changed.")


def number(state, component):
    """Settle the version: the one in progress, or the next after the newest
    tag. A patch leaves the API alone, so under one, a change to the public
    headers is shown and asked about. It may be no more than a comment."""
    going = state.version
    version = going or bump(state.newest, component or "patch")
    if going and component and bump(state.newest, component) != going:
        refuse(f"{going} is in progress. Carry on with `just release`, "
               f"or delete {notes_path(going)} to release another version.")

    say()
    say(f"Releasing {version}" + (f", after {state.newest}." if state.newest else ", the first version."))
    if component_between(state.newest, version) != "patch":
        return version
    changes = header_changes(state.since)
    if not changes:
        return version

    minor = bump(state.newest, "minor")
    say()
    if state.newest:
        say(f"The public headers have changed since {state.newest}, and a patch may not change the API:")
        for diff in changes.values():
            say()
            for line in diff.splitlines():
                say(f"  | {line}")
    else:
        say("There is no version yet, so every public header is new.")
    say()
    if ask(f"Is this a minor version, {minor}?") == "n":
        say(f"  It stays {version}.")
        return version
    if going:
        refuse(f"{going} has its notes already. Delete {notes_path(going)}, "
               "commit that if it was committed, and run `just release minor`.")
        return going
    say(f"  It is {minor}.")
    return minor


def draft_prompt(state, version, words):
    """The standing prompt, then what only this release knows."""
    parts = [PROMPT.read_text(encoding="utf-8").rstrip(), "---", f"The version is {version}."]
    if words:
        parts.append(f"Asked for on the command line: {' '.join(words)}")
    if state.newest:
        parts.append(f"The version before it is {state.newest}.")
        changes = header_changes(state.since)
        if changes:
            parts += ["# What changed in the public headers", *changes.values()]
        else:
            parts.append("No public header has changed.")
    else:
        parts += ["This is the first version. There is none before it.",
                  "# The README", readme()]
    parts += ["# The commits, oldest first", state.log]
    return "\n\n".join(parts) + "\n"


def draft(state, version, words):
    """Have the notes written, unless there are some."""
    path = ROOT / notes_path(version)
    if path.exists():
        say()
        say(f"{notes_path(version)} is written, and is not drafted over.")
        return
    if not commands(f"Draft {notes_path(version)} from {len(state.commits)} commits, with no tools and "
                    "scripts/release-notes-prompt.md on its input:", DRAFT):
        return

    asked = subprocess.run(
        DRAFT, cwd=ROOT, input=draft_prompt(state, version, words),
        capture_output=True, encoding="utf-8", errors="replace", check=False,
    )
    notes = asked.stdout.strip()
    if asked.returncode != 0 or not notes:
        said = (asked.stderr.strip() or notes)[:400] or "nothing"
        stop(f"claude gave no notes, and nothing was written. It exited {asked.returncode} and said: {said}")
    path.parent.mkdir(exist_ok=True)
    path.write_text(f"# Slim {version}\n\n{notes}\n", encoding="utf-8")
    say(f"  Wrote {notes_path(version)}.")


def show(version):
    """Print the notes, and open them for whoever wants to change them. They
    are read again when they are committed."""
    path = ROOT / notes_path(version)
    opener = shlex.split(os.environ.get("EDIT_OPENER") or "open -t")
    say()
    say(f"{notes_path(version)}:")
    say()
    if DRY_RUN and not path.exists():
        say("  | (what was drafted)")
    else:
        for line in path.read_text(encoding="utf-8").rstrip().splitlines():
            say(f"  | {line}".rstrip())
    say()
    while True:
        answer = ask(f"Go on with these notes, or e to open them with `{shell(opener)}`?", "e")
        if answer == "y":
            return
        if answer == "n":
            decline(f"{notes_path(version)} is as it was.")
        if subprocess.run([*opener, str(path)], cwd=ROOT, check=False).returncode != 0:
            say("  That did not open. The file is there to be changed by hand.")
        else:
            say("  Save it before going on. What is in it then is what is released.")


def commit_notes(version):
    """Commit the notes and the README's install line, and nothing else."""
    paths = ["README.md", notes_path(version)]
    argvs = [["git", "add", "--", *paths], ["git", "commit", "-m", f"Release {version}", "--", *paths]]
    if not commands(f"Write {version} into README.md's install line, and commit it with the notes:", *argvs):
        return
    if not notes_body(version):
        stop(f"{notes_path(version)} has nothing in it.")
    (ROOT / "README.md").write_text(naming(version, readme()), encoding="utf-8")
    change(*argvs)


def verify(commit):
    """The full checks, once for each commit that passes them."""
    say()
    if is_verified(commit):
        say(f"{commit[:9]} has passed the full checks.")
        return
    say(f"Test {short(commit)}, in the lab too:")
    if not DRY_RUN and changed_paths():
        stop("There are uncommitted changes, so this would not test the commit.")
    if not passes(FULL_CHECKS):
        stop("The full checks failed. Nothing was pushed. Commit what fixes it and carry on.")
    if DRY_RUN:
        return
    if changed_paths() or head() != commit:
        stop("The checkout changed while the checks ran, so what passed is not the commit.")
    verified_file().write_text(commit + "\n")


def refs_now():
    refs = github_refs()
    if refs is None and not DRY_RUN:
        stop("GitHub did not answer.")
    return refs or {}


def short(commit):
    return commit if commit == UNMADE else commit[:9]


def push(commit):
    if refs_now().get("refs/heads/main") == commit:
        say()
        say(f"main on GitHub is {short(commit)}.")
        return
    # The commit and not the branch, which may have moved on since it passed.
    # A setting can have git push tags along with a branch. Not this one.
    argv = ["git", "push", "--no-follow-tags", "origin", f"{commit}:refs/heads/main"]
    if commands(f"Push {short(commit)} to main on GitHub:", argv):
        change(argv)


def try_commit(commit):
    say()
    say(f"Use {short(commit)} from a Swift app, fetched from GitHub:")
    if not passes([*USE_PACKAGE, "--commit", commit]):
        stop("The pushed commit cannot be used. It has no tag, so no app has it. "
             "Commit what fixes it and carry on.")


def tag(version, commit):
    """Tag the commit and push the tag. A tag that is only here may be moved,
    since nobody can have fetched it. One on GitHub never is."""
    ref = f"refs/tags/{version}"
    there = refs_now().get(ref)
    if there and there != commit:
        stop(f"{version} is on GitHub already, at {there[:9]}, and a version is never moved.")
    here = (read("git", "rev-parse", "-q", "--verify", f"{ref}^{{commit}}") or "").strip()
    make = ["git", "tag", "-a", version, "-m", f"Slim {version}", commit]
    argvs = [["git", "push", "origin", ref]]
    if here != commit:
        if here:
            make.insert(2, "-f")
        argvs.insert(0, make)
    why = f"Tag {short(commit)} as {version} and push the tag. This is the release, and it is final:"
    if here == commit:
        why = f"Push the tag {version}, which is on {short(commit)}. This is the release, and it is final:"
    elif here:
        why = f"The tag {version} is on {here[:9]} and was never pushed. Move it to {short(commit)} and " \
              "push it. This is the release, and it is final:"
    if commands(why, *argvs):
        change(*argvs)


def confirm(version, commit):
    """Use the version by its number. The app is compared with the library as
    it was at the version, so if work has gone on since, from a copy of that."""
    argv = [*USE_PACKAGE, "--version", version, "--commit", commit]
    say()
    say(f"Use {version} from a Swift app, by its number:")
    if DRY_RUN or head() == commit:
        good = passes(argv)
    else:
        with tempfile.TemporaryDirectory(prefix="slim-release.") as folder:
            copy = Path(folder) / "slim"
            copy.mkdir()
            archive = Path(folder) / "slim.tar"
            change(["git", "archive", "--output", str(archive), commit])
            with tarfile.open(archive) as files:
                files.extractall(copy)
            good = passes(argv, copy)
    if not good:
        stop(f"{version} is out, and this could not use it. If GitHub was only slow, carry on. "
             "If the version is bad, commit what fixes it and release the next patch.")


def page(version, commit):
    """The release on GitHub, for people. No package manager reads it."""
    argv = ["gh", "release", "create", version, "--verify-tag", "--title", f"Slim {version}", "--notes-file", "-"]
    if commands(f"Make the page for {version} on GitHub, with its notes on the input:", argv):
        notes = without_heading(read("git", "show", f"{commit}:{notes_path(version)}") or "")
        if not notes:
            stop(f"{commit[:9]} has no {notes_path(version)}.")
        change(argv, given=notes + "\n")


def finish(version, commit):
    confirm(version, commit)
    page(version, commit)
    say()
    say("That is the whole walk. Nothing was run." if DRY_RUN else f"Slim {version} is released.")


def release(component, words):
    global INVOCATION
    state = State()
    report(state)
    check(state)

    if state.unfinished:
        say()
        say(f"{state.newest} is tagged and has no page on GitHub.")
        if state.only_unfinished or ask("Finish it before releasing anything else?") == "y":
            finish(state.newest, state.since)
            return

    version = number(state, component)
    draft(state, version, words)
    # Its notes now say which version is in progress.
    INVOCATION = "just release"
    commit = state.head
    if not committed(version):
        show(version)
        commit_notes(version)
        commit = UNMADE if DRY_RUN else head()
    verify(commit)
    push(commit)
    try_commit(commit)
    tag(version, commit)
    finish(version, commit)


# Bless.


def bless():
    state = State()
    report(state)
    problems = in_the_way(state)
    if not passes(QUICK_CHECKS):
        problems.append("The quick checks failed, as shown above.")
    if problems:
        tell(problems)
        return 1

    say()
    if state.unfinished:
        say(f"{state.newest} is tagged and lacks only its page. `just release` finishes it.")
        if state.only_unfinished:
            return 0
    if state.version:
        say(f"Slim could be released now, as {state.version}, whose notes are written.")
    else:
        say("Slim could be released now, as "
            + ", ".join(f"{bump(state.newest, c)} ({c})" for c in reversed(COMPONENTS)) + ".")
    if state.newest:
        changes = header_changes(state.since)
        if changes:
            say(f"Public headers changed since {state.newest}: {', '.join(changes)}.")
            say("If that changes the API, it is not a patch.")
    say("The lab's tests are still to run: `just release` runs them before it pushes anything.")
    return 0


def main(argv):
    global INVOCATION, DRY_RUN
    if any(word in ("-h", "--help") for word in argv):
        say(__doc__.strip())
        return 0
    if argv == ["bless"]:
        return bless()
    dry_run = "--dry-run" in argv
    argv = [word for word in argv if word != "--dry-run"]
    unknown = [word for word in argv if word.startswith("-")]
    if unknown:
        refuse(f"there is no option {unknown[0]} (see --help)")
    DRY_RUN = dry_run

    INVOCATION = shell(["just", "release", *argv])
    component = argv[0] if argv and argv[0] in COMPONENTS else None
    release(component, argv[1:] if component else argv)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        say()
        stop("Stopped.")
