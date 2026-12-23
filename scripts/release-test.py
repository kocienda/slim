#!/usr/bin/env python3
"""Tests of scripts/release.py, which `just ci` runs.

Usage:
  release-test.py [test names...]

Each test has a scratch checkout with a copy of the script in it, and a bare
repository beside it in GitHub's place. `claude`, `gh`, `just`, an editor and
the package's check are stand-ins that write down how they were called.
Nothing here reaches the network.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent

# Each stand-in adds a line to $CALLS: its name, its arguments, its input. What
# it answers is in files a test writes under $ANSWERS.
STAND_IN = """#!%s
import json, os, sys
from pathlib import Path
name, args = Path(sys.argv[0]).name, sys.argv[1:]
answers = Path(os.environ["ANSWERS"])
stdin = sys.stdin.read() if name == "claude" or args[:2] == ["release", "create"] else ""
with open(os.environ["CALLS"], "a") as calls:
    calls.write(json.dumps([name, args, stdin]) + "\\n")
def answer(what, default=""):
    path = answers / what
    return path.read_text() if path.exists() else default
if name == "claude":
    sys.stdout.write(answer("notes", "Slim draws a rounder button.\\n\\n- `slim_draw` is new.\\n"))
    sys.exit(int(answer("claude-exit", "0")))
if name == "just":
    sys.exit(int(answer(args[0] + "-exit", "0")))
if name == "editor":
    with open(args[0], "a") as notes:
        notes.write("\\nWritten by hand.\\n")
    sys.exit(0)
if name == "check-package":
    kind = args[1].lstrip("-")
    if kind == "commit" and answer("during-try"):
        os.system(answer("during-try"))
    sys.exit(int(answer("use-" + kind + "-exit", "0")))
if args[:2] == ["auth", "status"]:
    sys.exit(int(answer("auth-exit", "0")))
if args[:2] == ["release", "create"]:
    if answer("page-exit", "0") != "0":
        sys.exit(1)
    (answers / "pages").write_text(answer("pages") + " " + args[2])
    sys.exit(0)
if args[0] == "api":
    version = args[1].rsplit("/", 1)[1]
    if version in answer("pages").split():
        sys.exit(0)
    sys.stderr.write(answer("api-error", "gh: Not Found (HTTP 404)\\n"))
    sys.exit(1)
sys.exit("the stand-in for gh does not know " + " ".join(args))
""" % sys.executable

README = """# Slim

Slim draws.

    .package(url: "https://github.com/kocienda/slim.git", exact: "0.1.0")
"""

# A git hook that refuses while a test says so, by the name of what is refused.
HOOK = """#!/bin/sh
[ ! -e "$ANSWERS/refuse-%s" ]
"""


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        self.scratch = Path(tempfile.mkdtemp(prefix="slim-release-test."))
        self.addCleanup(shutil.rmtree, self.scratch)
        self.slim = self.scratch / "slim"
        self.github = self.scratch / "github.git"
        self.answers = self.scratch / "answers"
        self.calls_file = self.scratch / "calls"
        bin_dir = self.scratch / "bin"
        lab = self.scratch / "lab"
        for folder in (self.slim, self.answers, bin_dir, lab):
            folder.mkdir()
        for name in ("claude", "gh", "just", "editor", "check-package"):
            (bin_dir / name).write_text(STAND_IN)
            (bin_dir / name).chmod(0o755)

        # None of this Mac's git settings, and none of its own tools but git.
        os.symlink(shutil.which("git"), bin_dir / "git")
        self.env = {
            "PATH": f"{bin_dir}:/usr/bin:/bin", "HOME": str(self.scratch),
            "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.com",
            "ANSWERS": str(self.answers), "CALLS": str(self.calls_file), "LAB_ROOT": str(lab), "EDIT_OPENER": "editor",
        }
        self.bin = bin_dir

        self.git("init", "--quiet", "--bare", "-b", "main", str(self.github))
        self.git("init", "--quiet", "-b", "main")
        self.git("remote", "add", "origin", str(self.github))
        self.write("README.md", README)
        self.write("core/slim.h", "void slim_draw(void);\n")
        self.write("core/slim.c", "// one\n")
        (self.slim / "include/Slim").mkdir(parents=True)
        os.symlink("../../core/slim.h", self.slim / "include/Slim/slim.h")
        (self.slim / "scripts").mkdir()
        # What it says of itself: the folder it is in, and what slim is there.
        self.write("scripts/check-package.sh", 'check-package "$(cat core/slim.c)" "$@"\n')
        for name in ("release.py", "release-notes-prompt.md"):
            shutil.copy(SCRIPTS / name, self.slim / "scripts" / name)
        for hook, what in ((self.slim / ".git/hooks/pre-commit", "commit"),
                           (self.github / "hooks/update", '$(basename "$1")')):
            hook.write_text(HOOK % what)
            hook.chmod(0o755)
        self.commit("Draw something")
        self.push()

    # What a test does to the scratch checkout.

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.slim, env=self.env, check=True,
            capture_output=True, encoding="utf-8",
        ).stdout.strip()

    def write(self, path, text):
        (self.slim / path).parent.mkdir(parents=True, exist_ok=True)
        (self.slim / path).write_text(text)

    def commit(self, subject):
        self.git("add", "-A")
        self.git("commit", "--quiet", "-m", subject)

    def push(self):
        self.git("push", "--quiet", "origin", "main")

    def answer(self, what, text):
        (self.answers / what).write_text(text)

    def released(self, version):
        """`version` is out, and one more commit has been made since."""
        self.write(f"release-notes/{version}.md", f"# Slim {version}\n\nIt draws.\n")
        self.write("README.md", README.replace("0.1.0", version))
        self.commit(f"Release {version}")
        self.git("tag", "-a", version, "-m", f"Slim {version}")
        self.git("push", "--quiet", "origin", "main", version)
        self.answer("pages", version)
        self.write("core/slim.c", f"// after {version}\n")
        self.commit("Round the button")

    def change_header(self):
        self.write("core/slim.h", "void slim_draw(int radius);\n")
        self.commit("Give drawing a radius")

    # Running it.

    def run_release(self, *args, typed=""):
        done = subprocess.run(
            [sys.executable, "scripts/release.py", *args], cwd=self.slim, env=self.env,
            input=typed, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8",
            check=False,
        )
        self.assertNotIn("Traceback", done.stdout)
        return done.returncode, done.stdout

    def calls(self, name):
        if not self.calls_file.exists():
            return []
        lines = [json.loads(line) for line in self.calls_file.read_text().splitlines()]
        return [call for call in lines if call[0] == name]

    def snapshot(self):
        """Everything a read must leave alone, here and on GitHub."""
        files = {
            str(path.relative_to(self.slim)): path.read_bytes()
            for path in self.slim.rglob("*")
            if path.is_file() and ".git" not in path.relative_to(self.slim).parts
        }
        # `git status` may rewrite the index's timestamps, and changes no ref.
        return files, self.git("for-each-ref"), self.git("ls-remote", "origin"), self.git("status", "--porcelain")

    # Bless.

    def test_bless_says_a_first_version_could_be_released(self):
        before = self.snapshot()
        status, said = self.run_release("bless")
        self.assertEqual(status, 0, said)
        self.assertIn("0.0.1 (patch), 0.1.0 (minor), 1.0.0 (major)", said)
        self.assertEqual(self.calls("just"), [["just", ["ci"], ""]])
        self.assertEqual(self.calls("claude"), [])
        self.assertEqual(self.snapshot(), before)

    def test_bless_lists_everything_in_the_way_at_once(self):
        self.git("checkout", "--quiet", "-b", "side")
        self.write("stray name.txt", "stray\n")
        self.write("release-notes/0.1.0.md", "# Slim 0.1.0\n")
        self.answer("auth-exit", "1")
        self.answer("ci-exit", "1")
        (self.bin / "claude").unlink()
        self.env["LAB_ROOT"] = str(self.scratch / "absent")
        before = self.snapshot()
        status, said = self.run_release("bless")
        self.assertEqual(status, 1)
        for problem in ("This is side", "stray name.txt", "0.1.0.md has nothing in it",
                        "gh is not signed in", "The lab disk is not at", "The quick checks failed"):
            self.assertIn(problem, said)
        # The notes in progress are not a stray change, and need no drafting.
        self.assertNotIn("changes: release-notes", said)
        self.assertNotIn("claude is not installed", said)
        self.assertEqual(self.snapshot(), before)

    def test_missing_tools_are_in_the_way(self):
        (self.bin / "claude").unlink()
        (self.bin / "gh").unlink()
        status, said = self.run_release("bless")
        self.assertEqual(status, 1)
        self.assertIn("claude is not installed", said)
        self.assertIn("gh is not installed", said)

    def test_bless_names_the_headers_that_changed(self):
        self.released("0.1.0")
        status, said = self.run_release("bless")
        self.assertEqual(status, 0, said)
        self.assertNotIn("Public headers changed", said)
        self.change_header()
        status, said = self.run_release("bless")
        self.assertEqual(status, 0, said)
        self.assertIn("Public headers changed since 0.1.0: Slim/slim.h.", said)

    def test_main_behind_github_is_in_the_way(self):
        self.write("core/slim.c", "// two\n")
        self.commit("Pushed from elsewhere")
        self.push()
        self.git("reset", "--quiet", "--hard", "HEAD^")
        status, said = self.run_release("bless")
        self.assertEqual(status, 1)
        self.assertIn("main on GitHub has commits this checkout does not", said)

    def test_a_silent_github_is_in_the_way(self):
        shutil.rmtree(self.github)
        status, said = self.run_release("bless")
        self.assertEqual(status, 1)
        self.assertIn("GitHub did not answer", said)

    def test_nothing_new_is_in_the_way(self):
        self.released("0.1.0")
        self.git("reset", "--quiet", "--hard", "HEAD^")
        status, said = self.run_release("bless")
        self.assertEqual(status, 1)
        self.assertIn("no commits since 0.1.0", said)

    def test_a_version_off_main_is_in_the_way(self):
        self.git("checkout", "--quiet", "-b", "side")
        self.write("core/side.c", "// side\n")
        self.commit("Work on the side")
        self.git("tag", "-a", "0.1.0", "-m", "Slim 0.1.0")
        self.git("push", "--quiet", "origin", "0.1.0")
        self.answer("pages", "0.1.0")
        self.git("checkout", "--quiet", "main")
        status, said = self.run_release("bless")
        self.assertEqual(status, 1)
        self.assertIn("which is not in what would be released", said)

    def test_a_tagged_version_without_a_page_is_unfinished(self):
        self.released("0.1.0")
        self.git("reset", "--quiet", "--hard", "HEAD^")
        self.answer("pages", "")
        self.env["LAB_ROOT"] = str(self.scratch / "absent")
        status, said = self.run_release("bless")
        self.assertEqual(status, 0, said)
        self.assertIn("0.1.0 is tagged and lacks only its page", said)

    def test_a_page_nobody_could_see_is_in_the_way(self):
        self.released("0.1.0")
        self.answer("pages", "")
        self.answer("api-error", "gh: Bad Gateway (HTTP 502)\n")
        status, said = self.run_release("bless")
        self.assertEqual(status, 1)
        self.assertIn("did not say whether 0.1.0 has its page", said)

    def test_notes_that_are_not_the_next_version_are_in_the_way(self):
        self.released("0.1.0")
        self.write("release-notes/0.3.0.md", "# Slim 0.3.0\n\nIt draws.\n")
        status, said = self.run_release("bless")
        self.assertEqual(status, 1)
        self.assertIn("one of 0.1.1, 0.2.0, 1.0.0", said)
        self.write("release-notes/0.2.0.md", "# Slim 0.2.0\n\nIt draws.\n")
        status, said = self.run_release("bless")
        self.assertEqual(status, 1)
        self.assertIn("0.2.0, 0.3.0. Keep one.", said)

    # The number.

    def test_the_next_number_comes_from_the_newest_tag(self):
        self.released("0.9.0")
        self.released("0.10.0")
        self.git("tag", "v9.9.9")
        self.git("push", "--quiet", "origin", "v9.9.9")
        for component, version in (("patch", "0.10.1"), ("minor", "0.11.0"), ("major", "1.0.0")):
            with self.subTest(component):
                _, said = self.run_release(component, typed="n\n")
                self.assertIn(f"Releasing {version}, after 0.10.0.", said)
        _, said = self.run_release(typed="n\n")
        self.assertIn("Releasing 0.10.1, after 0.10.0.", said)

    def test_a_tag_only_here_is_not_a_version(self):
        self.released("0.1.0")
        self.git("tag", "-a", "0.1.1", "-m", "Slim 0.1.1")
        _, said = self.run_release(typed="n\n")
        self.assertIn("Releasing 0.1.1, after 0.1.0.", said)

    def test_a_patch_that_changes_a_header_is_asked_about(self):
        self.released("0.1.0")
        self.change_header()
        # Enter makes it a minor version, and no keeps it a patch.
        status, said = self.run_release("patch", typed="\n\nn\n")
        self.assertEqual(status, 0, said)
        self.assertIn("| -void slim_draw(void);", said)
        self.assertIn("| +void slim_draw(int radius);", said)
        self.assertTrue((self.slim / "release-notes/0.2.0.md").exists())
        (self.slim / "release-notes/0.2.0.md").unlink()
        status, said = self.run_release("patch", typed="n\n\nn\n")
        self.assertEqual(status, 0, said)
        self.assertTrue((self.slim / "release-notes/0.1.1.md").exists())

    def test_a_header_added_or_taken_out_is_a_change(self):
        self.write("core/old.h", "void old(void);\n")
        os.symlink("../../core/old.h", self.slim / "include/Slim/old.h")
        self.commit("Add an old header")
        self.released("0.1.0")
        (self.slim / "include/Slim/old.h").unlink()
        self.write("core/new.h", "void new(void);\n")
        os.symlink("../../core/new.h", self.slim / "include/Slim/new.h")
        self.commit("Trade one header for another")
        _, said = self.run_release("bless")
        self.assertIn("Slim/new.h, Slim/old.h.", said)
        _, said = self.run_release("patch", typed="n\nn\n")
        self.assertIn("| -void old(void);", said)
        self.assertIn("| +void new(void);", said)

    def test_only_a_patch_is_asked_about(self):
        self.released("0.1.0")
        self.change_header()
        _, said = self.run_release("minor", typed="n\n")
        self.assertNotIn("Is this a minor version", said)

    def test_a_first_release_without_a_component_is_asked_about(self):
        status, said = self.run_release(typed="\n\nn\n")
        self.assertEqual(status, 0, said)
        self.assertTrue((self.slim / "release-notes/0.1.0.md").exists())

    def test_another_component_does_not_replace_a_release_in_progress(self):
        self.released("0.1.0")
        self.write("release-notes/0.1.1.md", "# Slim 0.1.1\n\nMine.\n")
        status, said = self.run_release("minor")
        self.assertEqual(status, 1)
        self.assertIn("0.1.1 is in progress", said)
        self.assertFalse((self.slim / "release-notes/0.2.0.md").exists())

    # The draft.

    def test_the_notes_are_drafted_once_with_no_tools(self):
        self.released("0.1.0")
        self.change_header()
        status, said = self.run_release("minor", "mention", "the", "radius", typed="\nn\n")
        self.assertEqual(status, 0, said)
        notes = self.slim / "release-notes/0.2.0.md"
        self.assertEqual(notes.read_text(),
                         "# Slim 0.2.0\n\nSlim draws a rounder button.\n\n- `slim_draw` is new.\n")
        (_, args, prompt), = self.calls("claude")
        self.assertEqual(args[args.index("--tools") + 1], "")
        for part in ("The version is 0.2.0.", "mention the radius", "Round the button",
                     "+void slim_draw(int radius);", "The version before it is 0.1.0."):
            self.assertIn(part, prompt)
        self.assertNotIn("Draw something", prompt)

        # What a person then writes stays, and nothing is asked of claude.
        notes.write_text("# Slim 0.2.0\n\nMine.\n")
        status, said = self.run_release("minor", typed="n\n")
        self.assertEqual(status, 0, said)
        self.assertEqual(notes.read_text(), "# Slim 0.2.0\n\nMine.\n")
        self.assertEqual(len(self.calls("claude")), 1)

    def test_a_first_draft_is_made_from_the_readme(self):
        self.run_release("minor", typed="\n")
        (_, _, prompt), = self.calls("claude")
        self.assertIn("This is the first version.", prompt)
        self.assertIn("Slim draws.", prompt)
        self.assertIn("Draw something", prompt)

    def test_no_leaves_everything_as_it_was(self):
        before = self.snapshot()
        for typed, expected in (("n\n", 0), ("", 1)):
            with self.subTest(typed):
                status, said = self.run_release("minor", "say", "it's", "new", typed=typed)
                self.assertEqual(status, expected)
                self.assertIn("To carry on from here: just release minor say 'it'\\''s' new", said)
        self.assertEqual(self.calls("claude"), [])
        self.assertEqual(self.snapshot(), before)

    def test_a_failed_draft_writes_nothing(self):
        before = self.snapshot()
        for what, text in (("claude-exit", "1"), ("notes", "\n")):
            with self.subTest(what):
                self.answer("claude-exit", "0")
                self.answer(what, text)
                status, said = self.run_release("minor", typed="\n")
                self.assertEqual(status, 1)
                self.assertIn("claude gave no notes", said)
                self.assertEqual(self.snapshot(), before)

    # The check, before anything else.

    def test_a_release_is_refused_while_anything_is_in_the_way(self):
        self.write("stray.txt", "stray\n")
        self.write("release-notes/0.1.0.md", "# Slim 0.1.0\n\n")
        before = self.snapshot()
        status, said = self.run_release("minor", typed="\n\n\n")
        self.assertEqual(status, 1)
        self.assertIn("stray.txt", said)
        self.assertIn("0.1.0.md has nothing in it", said)
        self.assertEqual(self.calls("just"), [])
        self.assertEqual(self.snapshot(), before)

    def test_a_release_is_refused_when_the_quick_checks_fail(self):
        self.answer("ci-exit", "1")
        status, said = self.run_release("minor", typed="\n\n\n")
        self.assertEqual(status, 1)
        self.assertIn("the quick checks failed", said)
        self.assertEqual(self.calls("claude"), [])

    def test_an_option_it_does_not_have_is_refused(self):
        status, said = self.run_release("minor", "--redo")
        self.assertEqual(status, 1)
        self.assertIn("no option --redo", said)


    # The walk.

    # What is asked on the way: draft, show, commit, push, tag, page.
    ASKED = 6

    def on_github(self, ref):
        """The commit GitHub has for a branch or a tag, or None."""
        done = subprocess.run(
            ["git", "rev-parse", "-q", "--verify", f"{ref}^{{commit}}"], cwd=self.github,
            env=self.env, stdout=subprocess.PIPE, encoding="utf-8", check=False,
        )
        return done.stdout.strip() or None

    def full_checks(self):
        return self.calls("just").count(["just", ["ci-full"], ""])

    def uses(self):
        """Each use of the package: what slim was, and what was asked for."""
        return [args for _, args, _ in self.calls("check-package")]

    def pages(self):
        return [call for call in self.calls("gh") if call[1][0] == "release"]

    def assert_released(self, version):
        head = self.git("rev-parse", "HEAD")
        self.assertEqual(self.on_github("refs/heads/main"), head)
        self.assertEqual(self.on_github(f"refs/tags/{version}"), head)
        self.assertEqual(self.git("cat-file", "-t", version), "tag")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertIn(f'exact: "{version}")', (self.slim / "README.md").read_text())
        self.assertIn(version, (self.answers / "pages").read_text().split())

    def test_a_whole_release(self):
        before = self.git("rev-parse", "HEAD")
        status, said = self.run_release("minor", typed="\n" * self.ASKED)
        self.assertEqual(status, 0, said)
        self.assert_released("0.1.0")
        self.assertIn("Slim 0.1.0 is released.", said)
        head = self.git("rev-parse", "HEAD")
        self.assertEqual(self.git("rev-parse", "HEAD^"), before)
        self.assertEqual(self.git("diff", "--name-only", before), "release-notes/0.1.0.md")
        self.assertEqual(self.calls("just"), [["just", ["ci"], ""], ["just", ["ci-full"], ""]])
        self.assertEqual(self.uses(), [["// one", "--commit", head],
                                       ["// one", "--version", "0.1.0", "--commit", head]])
        (_, args, notes), = self.pages()
        self.assertEqual(args, ["release", "create", "0.1.0", "--verify-tag",
                                "--title", "Slim 0.1.0", "--notes-file", "-"])
        self.assertEqual(notes, "Slim draws a rounder button.\n\n- `slim_draw` is new.\n")

        # Then there is nothing to release, until there is.
        status, said = self.run_release()
        self.assertEqual(status, 1)
        self.assertIn("no commits since 0.1.0", said)
        self.write("core/slim.c", "// two\n")
        self.commit("Round the button")
        status, said = self.run_release(typed="\n" * self.ASKED)
        self.assertEqual(status, 0, said)
        self.assert_released("0.1.1")
        self.assertEqual(self.git("diff", "--name-only", "HEAD^"), "README.md\nrelease-notes/0.1.1.md")

    def test_no_at_any_question_and_then_carrying_on(self):
        # What is said no to, and how much is asked the next time: the notes
        # are shown again until they are committed.
        questions = (("draft", 6), ("show", 5), ("commit", 5), ("push", 3), ("tag", 2), ("page", 1))
        for number, (what, left) in enumerate(questions):
            with self.subTest(what):
                self.doCleanups()
                self.setUp()
                before = self.on_github("refs/heads/main")
                status, said = self.run_release("minor", typed="\n" * number + "n\n")
                self.assertEqual(status, 0, said)
                self.assertIn("To carry on from here: just release", said)
                self.assertEqual(self.on_github("refs/heads/main") != before, number > 3)
                self.assertEqual(self.on_github("refs/tags/0.1.0") is not None, number > 4)
                self.assertEqual(self.pages(), [])

                # A number is only needed until the notes have it in their name.
                again = ["minor"] if what == "draft" else []
                status, said = self.run_release(*again, typed="\n" * left)
                self.assertEqual(status, 0, said)
                self.assert_released("0.1.0")
                self.assertEqual((len(self.calls("claude")), self.full_checks(), len(self.pages())), (1, 1, 1))

    def test_a_failure_at_any_step_and_then_carrying_on(self):
        # What is set to fail, and how much is asked by then and after.
        failures = (
            ("claude-exit", 1, 6), ("refuse-commit", 3, 5), ("ci-full-exit", 3, 3),
            ("refuse-main", 4, 3), ("use-commit-exit", 4, 2), ("refuse-0.1.0", 5, 2),
            ("use-version-exit", 5, 1), ("page-exit", 6, 1),
        )
        for what, asked, left in failures:
            with self.subTest(what):
                self.doCleanups()
                self.setUp()
                self.answer(what, "1")
                status, said = self.run_release("minor", typed="\n" * asked)
                self.assertEqual(status, 1, said)
                self.assertNotIn("nobody to answer", said)
                tagged = what in ("use-version-exit", "page-exit")
                self.assertEqual(self.on_github("refs/tags/0.1.0") is not None, tagged)
                (self.answers / what).unlink()
                status, said = self.run_release(*(["minor"] if what == "claude-exit" else []), typed="\n" * left)
                self.assertEqual(status, 0, said)
                self.assert_released("0.1.0")
                self.assertEqual(self.full_checks(), 2 if what == "ci-full-exit" else 1)

    def test_only_the_commit_that_passed_is_pushed(self):
        # Work lands on main while the question about pushing waits.
        with subprocess.Popen(
            [sys.executable, "scripts/release.py", "minor"], cwd=self.slim, env=self.env,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        ) as run:
            run.stdin.write(b"\n" * 3)
            run.stdin.flush()
            said = b""
            while not re.search(rb"to main on GitHub:.*Run it\? \[Y/n\] ", said, re.S):
                more = run.stdout.read1()
                self.assertTrue(more, said.decode())
                said += more
            passed = self.git("rev-parse", "HEAD")
            self.write("core/slim.c", "// untested\n")
            self.commit("Land something else")
            run.communicate(b"\nn\n")
        self.assertEqual(self.on_github("refs/heads/main"), passed)

    def test_a_tag_that_was_never_pushed_is_moved(self):
        # Git set to push tags with their branch must not push this one early.
        self.git("config", "push.followTags", "true")
        self.answer("refuse-0.1.0", "")
        self.run_release("minor", typed="\n" * 5)
        first = self.git("rev-parse", "0.1.0^{commit}")
        (self.answers / "refuse-0.1.0").unlink()
        self.write("core/slim.c", "// fixed\n")
        self.commit("Fix the button")

        status, said = self.run_release(typed="\nn\n")
        self.assertEqual(status, 0, said)
        self.assertIsNone(self.on_github("refs/tags/0.1.0"))
        status, said = self.run_release(typed="\n\n")
        self.assertEqual(status, 0, said)
        self.assertIn(f"is on {first[:9]} and was never pushed", said)
        self.assert_released("0.1.0")
        self.assertEqual(self.full_checks(), 2)

    def test_a_tag_on_github_is_never_moved(self):
        # Somebody else's tag arrives while the package is being tried.
        other = self.git("rev-parse", "HEAD")
        self.answer("during-try", f"git --git-dir='{self.github}' tag 0.1.0 {other}")
        status, said = self.run_release("minor", typed="\n" * self.ASKED)
        self.assertEqual(status, 1)
        self.assertIn("a version is never moved", said)
        self.assertEqual(self.on_github("refs/tags/0.1.0"), other)
        self.assertEqual(self.pages(), [])

    def test_a_version_without_its_page_after_more_work(self):
        self.released("0.1.0")
        self.answer("pages", "")
        tagged = self.git("rev-parse", "0.1.0^{commit}")
        # Enter finishes it, from slim as it was at the version.
        status, said = self.run_release(typed="\n\n")
        self.assertEqual(status, 0, said)
        self.assertEqual(self.uses(), [["// one", "--version", "0.1.0", "--commit", tagged]])
        self.assertEqual([page[1][2] for page in self.pages()], ["0.1.0"])
        self.assertEqual(self.pages()[0][2], "It draws.\n")

        # No goes on to the next version.
        self.answer("pages", "")
        status, said = self.run_release(typed="n\n" + "\n" * self.ASKED)
        self.assertEqual(status, 0, said)
        self.assert_released("0.1.1")

    def test_the_notes_can_be_changed_before_they_are_committed(self):
        status, said = self.run_release("minor", typed="\ne\n" + "\n" * 5)
        self.assertEqual(status, 0, said)
        self.assert_released("0.1.0")
        self.assertIn("Written by hand.", self.git("show", "0.1.0:release-notes/0.1.0.md"))
        self.assertIn("Written by hand.", self.pages()[0][2])

    def test_only_the_install_line_of_the_readme_goes_with_the_notes(self):
        self.released("0.1.0")
        self.write("release-notes/0.1.1.md", "# Slim 0.1.1\n\nMine.\n")
        self.write("README.md", README.replace("0.1.0", "0.1.1"))
        status, said = self.run_release("bless")
        self.assertEqual(status, 0, said)
        self.write("README.md", README.replace("0.1.0", "0.1.1") + "More.\n")
        status, said = self.run_release("bless")
        self.assertEqual(status, 1)
        self.assertIn("uncommitted changes: README.md.", said)
        self.write("README.md", "# Slim\n")
        _, said = self.run_release("bless")
        self.assertIn("no line that adds the package", said)

    def test_slims_own_readme_names_the_version(self):
        shutil.copy(SCRIPTS.parent / "README.md", self.slim / "README.md")
        self.commit("Use slim's own README")
        for component, version in (("major", "1.0.0"), ("patch", "1.0.1")):
            status, said = self.run_release(component, typed="\n" * self.ASKED)
            self.assertEqual(status, 0, said)
            named = set(re.findall(r'slim\.git", exact: "([^"]*)"', (self.slim / "README.md").read_text()))
            self.assertEqual(named, {version})
            self.write("core/slim.c", f"// after {version}\n")
            self.commit("Do more")

    def test_the_lab_is_needed_only_for_a_commit_it_has_not_tested(self):
        self.run_release("minor", typed="\n\n\nn\n")
        self.env["LAB_ROOT"] = str(self.scratch / "absent")
        status, said = self.run_release(typed="\n" * 3)
        self.assertEqual(status, 0, said)
        self.assert_released("0.1.0")

    def test_checks_that_change_the_checkout_prove_nothing(self):
        (self.bin / "just").write_text('#!/bin/sh\n[ "$1" = ci ] || echo stray >stray.txt\n')
        status, said = self.run_release("minor", typed="\n" * self.ASKED)
        self.assertEqual(status, 1)
        self.assertIn("what passed is not the commit", said)
        self.assertNotEqual(self.on_github("refs/heads/main"), self.git("rev-parse", "HEAD"))

    # The dry run.

    WALK = ("claude -p", "git add", "git commit", "just ci-full",
            "git push --no-follow-tags origin RELEASE_COMMIT:refs/heads/main",
            "check-package.sh --commit", "git tag -a 0.1.0", "git push origin refs/tags/0.1.0",
            "check-package.sh --version 0.1.0", "gh release create 0.1.0", "Nothing was run.")

    def assert_shows_the_walk(self, said):
        places = [said.find(part) for part in self.WALK]
        self.assertNotIn(-1, places, said)
        self.assertEqual(places, sorted(places))

    def assert_only_read(self):
        self.assertEqual(self.calls("claude") + self.calls("just") + self.uses() + self.pages(), [])

    def test_a_dry_run_shows_every_step_and_runs_none(self):
        before = self.snapshot()
        status, said = self.run_release("minor", "--dry-run")
        self.assertEqual(status, 0, said)
        self.assert_shows_the_walk(said)
        self.assertNotIn("A real run would stop here", said)
        self.assert_only_read()
        self.assertEqual(self.snapshot(), before)

    def test_a_dry_run_goes_on_past_what_is_in_the_way(self):
        self.git("checkout", "--quiet", "-b", "side")
        self.write("stray.txt", "stray\n")
        self.answer("auth-exit", "1")
        before = self.snapshot()
        status, said = self.run_release("--dry-run", "minor")
        self.assertEqual(status, 0, said)
        for part in ("This is side", "stray.txt", "gh is not signed in", "A real run would stop here"):
            self.assertIn(part, said)
        self.assert_shows_the_walk(said)
        self.assert_only_read()
        self.assertEqual(self.snapshot(), before)

        # Nor does it need GitHub to answer.
        shutil.rmtree(self.github)
        status, said = self.run_release("--dry-run", "minor")
        self.assertEqual(status, 0, said)
        self.assertIn("GitHub did not answer", said)
        self.assert_shows_the_walk(said)


def main():
    """Run the tests side by side: each is mostly waiting for git."""
    names = sys.argv[1:] or unittest.TestLoader().getTestCaseNames(ReleaseTest)

    def run(name):
        result = unittest.TestResult()
        ReleaseTest(name).run(result)
        return name, result

    red = 0
    with ThreadPoolExecutor(8) as pool:
        for name, result in pool.map(run, names):
            # A failed subtest is in here with the rest.
            wrong = result.failures + result.errors
            red += bool(wrong)
            print(f"{'FAIL' if wrong else 'ok  '}  {name}")
            for _, trace in wrong:
                print(trace)
    print(f"{len(names) - red} pass, {red} fail")
    return 1 if red or not names else 0


if __name__ == "__main__":
    sys.exit(main())
