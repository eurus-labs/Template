"""Prove that `copier update` brings a later Template release into a project.

Run with `python tests/copier_update_test.py`; `copier` must be on PATH.

The working tree (tracked and untracked files, not ignored ones) is committed to
a throwaway template repository and tagged v1.0.0. A project is made from it and
edited, a v1.1.0 release is tagged, and the project is updated.
"""

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COPIER = shutil.which("copier")

WRITE_ONCE = (
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    ".gitignore",
    ".livingprocess/model-choice.md",
)
AGENTS = "AGENTS.md"
COMMITS = ".github/workflows/commits.yml"
ANSWERS = ".copier-answers.yml"
TEMPLATE_ONLY = ("copier.yml", "tests", ".github/workflows/template-check.yml")
# Same names as anchored patterns in copier.yml, one folder down: a leading slash
# there must keep matching the root only.
NESTED_README = "sub/README.md"
NESTED_TEST = "sub/tests/x.txt"

TEMPLATE_RULE = "- Rule changed by the template release."
PROJECT_RULE = "- Rule added by the project."
PROJECT_SECTION = "- What it is: a project made by the update test."
PROJECT_JOB = "\n  project-build:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo build\n"
OLD_RUNNER = "runs-on: ubuntu-latest"
NEW_RUNNER = "runs-on: ubuntu-24.04"


def environment():
    """The caller's environment with a test identity and no outer repository."""
    env = dict(os.environ)
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        env.pop(name, None)
    for role in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{role}_NAME"] = "Test"
        env[f"GIT_{role}_EMAIL"] = "1+test@users.noreply.github.com"
    return env


def run(args, cwd, env=None):
    return subprocess.run(
        args,
        cwd=cwd,
        env=env or environment(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
        errors="replace",
    )


def describe(result):
    return (
        f"command: {result.args}\nexit code: {result.returncode}\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )


def checked(args, cwd):
    result = run(args, cwd)
    if result.returncode != 0:
        raise AssertionError(describe(result))
    return result


def git(cwd, *args):
    # -c applies to this call only: a developer's signing settings must not
    # make the throwaway commits fail.
    return checked(
        ["git", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args], cwd
    )


def commit_all(cwd, message):
    git(cwd, "add", "--all")
    git(cwd, "commit", "--quiet", "--no-verify", "--message", message)


def read(path):
    """Text with LF endings, whatever the checkout used."""
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def replace_once(path, old, new):
    """Replace one occurrence, keeping the file's line endings like an editor."""
    data = path.read_bytes()
    newline = "\r\n" if b"\r\n" in data else "\n"
    text = data.decode("utf-8")
    old = old.replace("\n", newline)
    new = new.replace("\n", newline)
    if old not in text:
        raise AssertionError(f"{path.name} does not contain {old!r}")
    path.write_bytes(text.replace(old, new, 1).encode("utf-8"))


def first_bullet(path, heading):
    """The first list line under a heading, so that rule texts can change."""
    lines = read(path).split("\n")
    if heading not in lines:
        raise AssertionError(f"{path.name} has no heading {heading!r}")
    for line in lines[lines.index(heading) + 1 :]:
        if line.startswith("- "):
            return line
    raise AssertionError(f"{path.name} has no list under {heading!r}")


def append(path, text):
    path.write_bytes(path.read_bytes() + text.encode("utf-8"))


def remove_tree(path):
    def make_writable(function, name, _):
        # Git marks object files read-only, which stops deletion on Windows.
        os.chmod(name, stat.S_IWRITE)
        function(name)

    handler = "onexc" if sys.version_info >= (3, 12) else "onerror"
    shutil.rmtree(path, **{handler: make_writable})


def copy_working_tree(destination):
    listing = checked(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], ROOT
    )
    for name in filter(None, listing.stdout.split("\0")):
        source = ROOT / name
        if not source.is_file():
            continue  # deleted in the working tree
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


def setUpModule():
    if COPIER is None:
        raise RuntimeError(
            "`copier` is not on PATH; "
            "install it with: python -m pip install copier==9.19.2"
        )


class CopierUpdateTest(unittest.TestCase):
    def setUp(self):
        self.temp = Path(tempfile.mkdtemp(prefix="copier-update-")).resolve()
        self.addCleanup(remove_tree, self.temp)
        self.template = self.temp / "template"
        self.project = self.temp / "project"

        self.template.mkdir()
        copy_working_tree(self.template)
        for name in (NESTED_README, NESTED_TEST):
            path = self.template / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"Nested file of the first release.\n")
        git(self.template, "init", "--quiet")
        commit_all(self.template, "feat: first release")
        git(self.template, "tag", "v1.0.0")

        checked(
            [COPIER, "copy", "--defaults", str(self.template), str(self.project)],
            self.temp,
        )
        git(self.project, "init", "--quiet")
        commit_all(self.project, "chore: start from the template")

    def release(self):
        """Tag v1.1.0: change a rule, a workflow line and both kinds of README."""
        agents = self.template / AGENTS
        replace_once(agents, first_bullet(agents, "## Response Style"), TEMPLATE_RULE)
        replace_once(self.template / COMMITS, OLD_RUNNER, NEW_RUNNER)
        for name in (*WRITE_ONCE, NESTED_README):
            append(self.template / name, "\nAdded by the template release.\n")
        commit_all(self.template, "feat: second release")
        git(self.template, "tag", "v1.1.0")

    def edit_project(self):
        agents = self.project / AGENTS
        heading = "## Validate and Report"
        bullet = first_bullet(agents, heading)
        replace_once(agents, bullet, f"{PROJECT_RULE}\n{bullet}")
        # The project's own section: the last one, replaced as the file asks.
        text = read(agents)
        start = text.index("## This Repository\n")
        newline = "\r\n" if b"\r\n" in agents.read_bytes() else "\n"
        text = text[:start] + f"## This Repository\n\n{PROJECT_SECTION}\n"
        agents.write_bytes(text.replace("\n", newline).encode("utf-8"))

        commits = self.project / COMMITS
        replace_once(
            commits,
            "needs: [conventional-commits]",
            "needs: [conventional-commits, project-build]",
        )
        append(commits, PROJECT_JOB)

        for name in WRITE_ONCE:
            path = self.project / name
            first_line = path.read_bytes().split(b"\n")[0].rstrip(b"\r")
            replace_once(
                path,
                first_line.decode("utf-8"),
                f"The project's own {name}",
            )

        # Later files of the project that share a name with excluded ones.
        (self.project / "tests").mkdir(exist_ok=True)
        (self.project / "tests" / "test_project.py").write_bytes(b"# project test\n")
        commit_all(self.project, "feat: project changes")

    def update(self):
        return run([COPIER, "update", "--defaults"], self.project)

    def diff_check(self):
        env = environment()
        env["LC_ALL"] = "C"  # the message below is otherwise translated
        return run(["git", "diff", "--check"], self.project, env)

    def status(self):
        return git(self.project, "status", "--porcelain", "--untracked-files=all").stdout

    def test_new_project(self):
        answers = self.project / ANSWERS
        self.assertTrue(answers.is_file(), f"{ANSWERS} is missing")
        self.assertIn("_commit: v1.0.0", read(answers))
        for name in TEMPLATE_ONLY:
            self.assertTrue(
                (self.template / name).exists(),
                f"the template has no {name}, so its absence proves nothing",
            )
            self.assertFalse(
                (self.project / name).exists(), f"{name} was copied into the project"
            )
        for name in (AGENTS, COMMITS, *WRITE_ONCE, NESTED_README, NESTED_TEST):
            self.assertTrue((self.project / name).is_file(), f"{name} was not copied")

    def test_update_merges_shared_files_and_keeps_the_projects_own(self):
        self.edit_project()
        own = {name: (self.project / name).read_bytes() for name in WRITE_ONCE}
        self.release()

        result = self.update()
        self.assertEqual(result.returncode, 0, describe(result))
        for name, content in own.items():
            self.assertEqual(
                (self.project / name).read_bytes(),
                content,
                f"{name} is no longer byte-equal to what the project wrote",
            )
        check = self.diff_check()
        self.assertEqual(check.returncode, 0, describe(check))
        self.assertIn("_commit: v1.1.0", read(self.project / ANSWERS))

        self.assertIn(
            "Added by the template release.",
            read(self.project / NESTED_README),
            f"{NESTED_README} was not updated",
        )

        agents = read(self.project / AGENTS)
        for text in (TEMPLATE_RULE, PROJECT_RULE, PROJECT_SECTION):
            self.assertIn(text, agents, f"{AGENTS} lost or never got {text!r}")

        commits = read(self.project / COMMITS)
        for text in (
            NEW_RUNNER,
            PROJECT_JOB,
            "needs: [conventional-commits, project-build]",
        ):
            self.assertIn(text, commits, f"{COMMITS} lost or never got {text!r}")

        self.assertEqual(
            [path.name for path in (self.project / "tests").iterdir()],
            ["test_project.py"],
            "the update changed the project's own tests/ folder",
        )
        # tests/ is the project's own here, so only the two files are checked.
        for name in ("copier.yml", ".github/workflows/template-check.yml"):
            self.assertFalse(
                (self.project / name).exists(), f"the update added {name}"
            )

        # A second update to the same version must change nothing.
        commit_all(self.project, "chore: take the template release")
        again = self.update()
        self.assertEqual(again.returncode, 0, describe(again))
        self.assertEqual(self.status(), "", "an update to the same version changed files")

    def test_conflict_is_found_by_diff_check(self):
        agents = self.project / AGENTS
        replace_once(agents, first_bullet(agents, "## Response Style"), PROJECT_RULE)
        commit_all(self.project, "docs: change a shared rule")
        before = self.diff_check()
        self.assertEqual(before.returncode, 0, describe(before))
        self.release()

        result = self.update()
        self.assertEqual(result.returncode, 0, describe(result))
        check = self.diff_check()
        self.assertNotEqual(
            check.returncode, 0, "git diff --check passed a conflict\n" + read(agents)
        )
        self.assertIn("AGENTS.md", check.stdout, describe(check))
        self.assertIn("conflict marker", check.stdout, describe(check))

    def test_update_refuses_uncommitted_changes(self):
        append(self.project / AGENTS, "\nNot committed.\n")
        self.release()
        before = (self.project / AGENTS).read_bytes()
        status = self.status()

        result = self.update()
        self.assertNotEqual(result.returncode, 0, describe(result))
        self.assertIn("dirty", result.stdout + result.stderr, describe(result))
        self.assertEqual((self.project / AGENTS).read_bytes(), before)
        self.assertEqual(self.status(), status, "the refused update changed files")
        self.assertIn("_commit: v1.0.0", read(self.project / ANSWERS))


if __name__ == "__main__":
    unittest.main(verbosity=2)
