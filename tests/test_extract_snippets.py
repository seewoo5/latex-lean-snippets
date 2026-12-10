"""Tests for extract_snippets.py and leansnippets.sty: python3 -m unittest discover tests

Each test builds a small Lean repository with git in a temporary directory, so no
network access, Lean or Mathlib is needed. The LaTeX test runs only when xelatex and
the JuliaMono font are installed.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "extract_snippets.py"
sys.path.insert(0, str(ROOT))
import extract_snippets as es  # noqa: E402

BASIC = """\
import Mathlib.Data.Nat.Basic

/-! Squares. -/

namespace MyLib

/-- The square of `n`. -/
@[simp, blueprint "def:square"] def square (n : ℕ) : ℕ := n * n

/-- `square` is monotone. -/
theorem square_mono {m n : ℕ} (h : m ≤ n) : square m ≤ square n := by
  unfold square
  have h1 : m * m ≤ n * m := Nat.mul_le_mul_right m h
  have h2 : n * m ≤ n * n := Nat.mul_le_mul_left n h
  exact le_trans h1 h2

/-- A point of the plane. -/
structure Point where
  /-- The first coordinate. -/
  x : ℕ
  /-- The second coordinate. -/
  y : ℕ

end MyLib
"""

UNDERSCORE = """\
namespace MyLib

theorem two_eq : 2 = 1 + 1 := rfl

end MyLib
"""

MANIFEST = """\
{"version": "1.1.0", "packagesDir": ".lake/packages", "packages": [
  {"name": "mathlib", "type": "git", "url": "https://github.com/leanprover-community/mathlib4",
   "rev": "%s", "inputRev": "v4.20.0"}],
 "name": "mylib", "lakeDir": ".lake"}
""" % ("a" * 40)

SNIPPETS = """\
[source]
repository = "{url}"
rev = "{rev}"

[[snippet]]
id = "square"
file = "{prefix}MyLib/Basic.lean"
decl = "square"
hide_attributes = ["blueprint"]

[[snippet]]
id = "mono"
file = "{prefix}MyLib/Basic.lean"
decl = "MyLib.square_mono"
omit = [["have h1", "have h2"]]

[[snippet]]
id = "mono-statement"
file = "{prefix}MyLib/Basic.lean"
decl = "square_mono"
proof = false
docstring = false

[[snippet]]
id = "point"
file = "{prefix}MyLib/Basic.lean"
decl = "Point"
field_docstrings = false

[[snippet]]
id = "two"
file = "{prefix}My_Lib/Foo_Bar.lean"
lines = [3, 3]
"""


class Env:
    """A temporary directory, with git and the extractor isolated from the user's setup."""

    def __init__(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="leansnippets-test-"))
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith("GIT_") and k != "LEAN_SNIPPETS_REPO"}
        self.env.update({
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.com",
            "XDG_CACHE_HOME": str(self.tmp / "cache"),
        })

    def cleanup(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(self, repo: Path, *args: str) -> str:
        return subprocess.run(["git", "-C", str(repo), *args], env=self.env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def repo(self, files: dict[str, str], name: str = "repo", branch: str = "main") -> tuple[Path, str]:
        """A git repository holding `files`, and the SHA of its single commit."""
        repo = self.tmp / name
        repo.mkdir()
        self.git(repo, "init", "-q", "-b", branch)
        self.write(repo, files)
        return repo, self.commit(repo)

    def write(self, root: Path, files: dict[str, str]) -> None:
        for path, text in files.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text, encoding="utf-8")

    def commit(self, repo: Path, message: str = "commit") -> str:
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", message)
        return self.git(repo, "rev-parse", "HEAD")

    def run(self, cwd: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, env=self.env,
                              capture_output=True, text=True)


def lean_files(prefix: str = "") -> dict[str, str]:
    return {f"{prefix}MyLib/Basic.lean": BASIC, f"{prefix}My_Lib/Foo_Bar.lean": UNDERSCORE}


class ExtractTest(unittest.TestCase):
    def setUp(self) -> None:
        self.e = Env()
        self.addCleanup(self.e.cleanup)

    def paper(self, url: str, rev: str, prefix: str = "", extra: str = "") -> Path:
        paper = self.e.tmp / "paper"
        self.e.write(paper, {"lean/snippets.toml":
                             SNIPPETS.format(url=url, rev=rev, prefix=prefix) + extra})
        return paper

    def generated(self, paper: Path, name: str) -> str:
        return (paper / "lean" / "generated" / name).read_text(encoding="utf-8")

    def body(self, paper: Path, sid: str) -> str:
        text = self.generated(paper, f"{sid}.tex")
        return text.split("\\begin{LeanVerbatim}\n")[1].split("\n\\end{LeanVerbatim}")[0]

    def test_snippets(self) -> None:
        repo, rev = self.e.repo({"lean-toolchain": "leanprover/lean4:v4.20.0\n",
                                 "lake-manifest.json": MANIFEST, **lean_files()})
        paper = self.paper(str(repo), rev)
        res = self.e.run(paper, "--repo", str(repo))
        self.assertEqual(res.returncode, 0, res.stderr)

        self.assertIn(f"\\LeanSourceInfo{{{repo}}}{{{rev}}}{{{rev[:7]}}}", self.generated(paper, "source.tex"))
        self.assertIn("{v4.20.0}{v4.20.0}{" + "a" * 40 + "}", self.generated(paper, "source.tex"))
        self.assertEqual(self.body(paper, "square"), textwrap.dedent("""\
            \\LeanDocComment{/-- The square of `n`. -/}
            \\LeanAttribute{@[simp]} \\LeanKeyword{def} \\LeanDeclName{square} (n : ℕ) : ℕ := n * n"""))
        self.assertEqual(self.body(paper, "mono"), textwrap.dedent("""\
            \\LeanDocComment{/-- `square` is monotone. -/}
            \\LeanKeyword{theorem} \\LeanDeclName{square_mono} \\LeanLB{}m n : ℕ\\LeanRB{} (h : m ≤ n) : square m ≤ square n := \\LeanKeyword{by}
              \\LeanTactic{unfold} square
              \\LeanElision{}
              \\LeanTactic{exact} le_trans h1 h2"""))
        self.assertEqual(self.body(paper, "mono-statement"), textwrap.dedent("""\
            \\LeanKeyword{theorem} \\LeanDeclName{square_mono} \\LeanLB{}m n : ℕ\\LeanRB{} (h : m ≤ n) : square m ≤ square n := \\LeanKeyword{by} \\LeanElision{}"""))
        self.assertEqual(self.body(paper, "point"), textwrap.dedent("""\
            \\LeanDocComment{/-- A point of the plane. -/}
            \\LeanKeyword{structure} \\LeanDeclName{Point} \\LeanKeyword{where}
              x : ℕ
              y : ℕ"""))
        self.assertIn("\\LeanSnippetSource{My_Lib/Foo_Bar.lean}{3}{3}", self.generated(paper, "two.tex"))
        self.assertIn("\\LeanSnippetSource{MyLib/Basic.lean}{10}{15}", self.generated(paper, "mono.tex"))

        decls = self.generated(paper, "declarations.tex")
        self.assertIn("\\LeanDeclaration{MyLib.square_mono}{MyLib/Basic.lean}{11}", decls)
        self.assertIn("\\LeanDeclaration{square_mono}{MyLib/Basic.lean}{11}", decls)  # short name
        self.assertIn("\\LeanDeclaration{MyLib.two_eq}{My_Lib/Foo_Bar.lean}{3}", decls)

        # --check passes, then fails once the config changes; --clean rewrites everything.
        self.assertEqual(self.e.run(paper, "--repo", str(repo), "--check").returncode, 0)
        toml = paper / "lean" / "snippets.toml"
        toml.write_text(toml.read_text().replace('omit = [["have h1", "have h2"]]', ""))
        res = self.e.run(paper, "--repo", str(repo), "--check")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("out of date: mono.tex", res.stderr)
        (paper / "lean" / "generated" / "removed.tex").write_text("% Generated by extract_snippets.py\n")
        res = self.e.run(paper, "--repo", str(repo))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("removed 1 stale file(s)", res.stdout)

    def test_errors_are_reported_together(self) -> None:
        repo, rev = self.e.repo({"lean-toolchain": "leanprover/lean4:v4.20.0\n", **lean_files(),
                                 "MyLib/100%.lean": "def a := 1\n"})
        paper = self.paper(str(repo), rev, extra=textwrap.dedent("""
            [[snippet]]
            id = "missing"
            file = "MyLib/Basic.lean"
            decl = "nonexistent"

            [[snippet]]
            id = "percent"
            file = "MyLib/100%.lean"
            lines = [1, 1]

            [[snippet]]
            id = "square"
            file = "MyLib/Basic.lean"
            decl = "square"
            """))
        res = self.e.run(paper, "--repo", str(repo))
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("snippet 'missing': declaration `nonexistent` not found", res.stderr)
        self.assertIn("snippet 'percent': MyLib/100%.lean: a path with", res.stderr)
        self.assertIn("duplicate snippet id 'square'", res.stderr)
        self.assertFalse((paper / "lean" / "generated").exists())

    def test_update_rev_follows_default_branch(self) -> None:
        repo, rev1 = self.e.repo({"lean-toolchain": "leanprover/lean4:v4.20.0\n", **lean_files()},
                                 branch="master")
        paper = self.paper(str(repo), "")
        self.e.write(repo, {"MyLib/Extra.lean": "def extra := 1\n"})
        rev2 = self.e.commit(repo)
        res = self.e.run(paper, "--repo", str(repo), "--update-rev")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(f"rev: (none) -> {rev2[:7]} (head of master", res.stdout)
        self.assertIn(f'rev = "{rev2}"', (paper / "lean" / "snippets.toml").read_text())

        # A head where a snippet no longer extracts leaves rev and generated/ alone.
        self.e.write(repo, {"MyLib/Basic.lean": BASIC.replace("square_mono", "square_le_square")})
        self.e.commit(repo)
        res = self.e.run(paper, "--repo", str(repo), "--update-rev", "master")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("rev NOT updated", res.stderr)
        self.assertIn(f'rev = "{rev2}"', (paper / "lean" / "snippets.toml").read_text())
        self.assertNotEqual(rev1, rev2)

    def test_project_in_subdirectory(self) -> None:
        repo, rev = self.e.repo({
            "README.md": "A paper with its formalization.\n",
            "lean/lean-toolchain": "leanprover/lean4:v4.21.0\n",
            "lean/lake-manifest.json": '{"version": "1.1.0", "packages": []}\n',
            "other/Stray.lean": "theorem square_mono : True := trivial\n",
            **lean_files("lean/")})
        paper = self.paper(str(repo), rev, prefix="lean/")
        res = self.e.run(paper, "--repo", str(repo))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("{v4.21.0}{unknown}{master}", self.generated(paper, "source.tex"))
        decls = self.generated(paper, "declarations.tex")
        # Only the project is indexed, so `square_mono` stays unambiguous.
        self.assertIn("\\LeanDeclaration{square_mono}{lean/MyLib/Basic.lean}{11}", decls)
        self.assertNotIn("other/", decls)

    def test_missing_toolchain_warns(self) -> None:
        repo, rev = self.e.repo(lean_files())
        paper = self.paper(str(repo), rev)
        res = self.e.run(paper, "--repo", str(repo))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("warning: no lean-toolchain", res.stderr)
        self.assertIn("{unknown}{unknown}{master}", self.generated(paper, "source.tex"))

    def test_document_inside_the_lean_repository(self) -> None:
        repo, _ = self.e.repo({"lean-toolchain": "leanprover/lean4:v4.20.0\n", **lean_files()})
        self.e.git(repo, "remote", "add", "origin", "git@example.com:owner/mylib.git")
        rev = self.e.git(repo, "rev-parse", "HEAD")
        self.e.write(repo, {"paper/lean/snippets.toml":
                            SNIPPETS.format(url="https://example.com/owner/mylib", rev=rev, prefix="")})
        res = self.e.run(repo / "paper")  # no --repo: the checkout holding the config
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(f"using the checkout {repo.resolve()}", res.stderr)
        self.assertFalse((self.e.tmp / "cache").exists())
        self.assertIn("\\LeanSourceInfo{https://example.com/owner/mylib}",
                      (repo / "paper/lean/generated/source.tex").read_text())

    def test_web_url(self) -> None:
        for url in ["https://github.com/o/r", "https://github.com/o/r.git", "https://github.com/o/r/",
                    "git@github.com:o/r.git", "ssh://git@github.com/o/r", "ssh://git@github.com:22/o/r.git"]:
            self.assertEqual(es.web_url(url), "https://github.com/o/r", url)
        self.assertTrue(es.same_repository("git@github.com:Owner/Repo.git", "https://github.com/owner/repo"))
        self.assertFalse(es.same_repository("https://github.com/o/r", "https://github.com/o/r2"))


@unittest.skipUnless(shutil.which("xelatex") and shutil.which("kpsewhich") and subprocess.run(
    ["kpsewhich", "JuliaMono-Regular.ttf"], capture_output=True).returncode == 0,
    "needs xelatex and the JuliaMono font")
class LatexTest(unittest.TestCase):
    def test_document_builds(self) -> None:
        e = Env()
        self.addCleanup(e.cleanup)
        repo, rev = e.repo({"lean-toolchain": "leanprover/lean4:v4.20.0\n", **lean_files()})
        paper = e.tmp / "paper"
        e.write(paper, {"lean/snippets.toml": SNIPPETS.format(url="https://github.com/o/r", rev=rev, prefix=""),
                        "doc.tex": textwrap.dedent(r"""
            \documentclass{article}
            \usepackage{leansnippets}
            \usepackage{hyperref}
            \begin{document}
            \leansnippet{mono}
            \leansnippet{two}
            \leansnippet{square,two,point}
            \leansnippet{nonexistent}
            \lean|∀ n : ℕ, n ≤ n| \leandecl{square_mono} \leandecl[two]{MyLib.two_eq}
            \leanfile{My_Lib/Foo_Bar.lean} \mathlib{Nat.le_refl} \leancommit
            \end{document}
            """)})
        self.assertEqual(e.run(paper, "--repo", str(repo)).returncode, 0)
        env = dict(e.env, TEXINPUTS=f"{ROOT}{os.pathsep}")
        res = subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", "doc.tex"],
                             cwd=paper, env=env, capture_output=True, text=True)
        log = (paper / "doc.log").read_text(encoding="utf-8", errors="replace")
        self.assertEqual(res.returncode, 0, re.findall(r"^!.*$", log, re.M))
        self.assertIn("Lean snippet `nonexistent' not found", log)
        self.assertNotIn("Lean declaration", log)  # every \leandecl was found


if __name__ == "__main__":
    unittest.main()
