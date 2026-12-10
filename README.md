# latex-lean-snippets

The LaTeX package `leansnippets` shows Lean 4 code taken from your Lean repository instead of copied by hand: highlighted, and linked to the exact lines it came from.

![A snippet as typeset by leansnippets](docs/example.png)

Every snippet is read from one pinned commit of the repository, so the document shows exactly the code at that commit, each snippet links to its lines there, and uncommitted work never leaks in. A Python script writes the highlighted code as LaTeX files in `lean/generated/`, which you commit with the document; the LaTeX package typesets them. The document therefore needs neither shell escape nor Pygments nor the Lean repository to build.

See [`example/example.pdf`](example/example.pdf), built from [`example/`](example/), for the commands in use, with code from two repositories.

## Requirements

- XeLaTeX or LuaLaTeX, with the JuliaMono font (part of TeX Live) and the packages `fontspec`, `fvextra`, `xcolor` and `iftex`. pdfLaTeX is not supported.
- Python 3.11 or newer and git, to extract the snippets; the script uses only the standard library.
- A Lean 4 project in a git repository whose commits are pushed. Links follow GitHub's URLs; see [other hosts](#other-hosts).

## Quick start

1. Put the two files in your document's directory, next to the main `.tex` file:

   ```bash
   curl -LO https://raw.githubusercontent.com/seewoo5/latex-lean-snippets/main/leansnippets.sty
   curl -LO https://raw.githubusercontent.com/seewoo5/latex-lean-snippets/main/extract_snippets.py
   ```

   The script can live anywhere; the `.sty` file anywhere TeX finds it, such as `~/Library/texmf/tex/latex/` on macOS or `~/texmf/tex/latex/` on Linux.

2. List the snippets in `lean/snippets.toml`:

   ```toml
   [source]
   repository = "https://github.com/owner/repo"
   rev = ""  # filled in by --update-rev

   [[snippet]]
   id = "main-theorem"           # used as \leansnippet{main-theorem}
   file = "MyLib/Main.lean"      # path in the repository
   decl = "MyLib.main_theorem"   # the declaration to show
   ```

3. From the document's directory, pin the current head of the repository's default branch and extract the snippets:

   ```bash
   python3 extract_snippets.py --update-rev
   ```

   This fills in `rev` and writes `lean/generated/`. Commit `lean/generated/` with the document.

4. Use the snippets in the document:

   ```latex
   \usepackage{leansnippets}  % after the text font: the code font is scaled to its x-height
   \usepackage{hyperref}      % optional; without it there are no links
   ...
   \leansnippet{main-theorem}
   ```

5. Compile with XeLaTeX or LuaLaTeX, for example `latexmk -xelatex main.tex`.

After the Lean repository changes, run `python3 extract_snippets.py --update-rev` again: it lists the new commits and regenerates every snippet at the new head, and it updates `rev` only if all of them still extract.

## Where the code comes from

The script reads each file with `git show <rev>:<file>`, so the state of a working tree does not matter. It takes the repository from, in order:

1. `--repo PATH` or the environment variable `LEAN_SNIPPETS_REPO` (for [another repository](#several-repositories), `--repo NAME=PATH`);
2. the git checkout that contains `snippets.toml`, if one of its remotes is `repository`, so a document kept inside the Lean repository (in `paper/`, say) needs no option;
3. a clone in `~/.cache/leansnippets/` (or `$XDG_CACHE_HOME/leansnippets/`), made on first use and fetched when the pinned commit is missing.

The Lean project may sit in a subdirectory of the repository: the script finds its `lean-toolchain` (or set `project_dir`). Every path in `snippets.toml` is relative to the root of the repository, as on GitHub. The links resolve for readers once `rev` is pushed and the repository is public.

## `snippets.toml`

```toml
[source]
repository = "https://github.com/owner/repo"   # any URL git accepts; links use https://host/owner/repo
rev = "<full SHA of a pushed commit>"
# project_dir = "lean"   # the Lake project's directory, if not found from lean-toolchain

[declarations]   # optional
roots = ["MyLib"]   # directories indexed for \leandecl (default: the whole project)

[defaults]       # optional: display options for every snippet; a snippet's own keys win
# docstring = false

[[snippet]]
id = "main-theorem"           # letters, digits and hyphens
file = "MyLib/Main.lean"
decl = "MyLib.main_theorem"   # full name, or a short name unambiguous in the file
# lines = [12, 30]            # instead of decl: these file lines
# proof = false               # the statement only, ending in `:= by ⋯`
# docstring = false           # without the doc comment above the declaration
# field_docstrings = false    # without the other doc comments, such as those of structure fields
# hide_attributes = ["simp"]  # without these attributes
# omit = [["have h1", "exact h2"]]  # these displayed lines become one `⋯` line
```

- An `omit` entry `["from", "to"]` hides the displayed line that starts with `from` (it must match exactly one line) through the next line that starts with `to`, ignoring indentation. An entry `[a, b]` hides file lines `a` to `b` instead; prefer text, since line numbers shift whenever the file is edited above the snippet.
- `hide_attributes` removes the named attributes from each `@[...]` and keeps the others; when none is left, the `@[...]` goes too, together with a line it leaves empty. For code written for a [Verso blueprint](https://github.com/leanprover/verso-blueprint), `hide_attributes = ["blueprint"]` and `field_docstrings = false` in `[defaults]` hide the blueprint markup.
- `[defaults]` may set `proof`, `docstring`, `field_docstrings` and `hide_attributes`.

## Several repositories

A document can show code from more than one repository. `[source]` is the main one; each other one gets a table `[sources.NAME]` with the same keys and its own `roots`, and a snippet with `source = "NAME"` is read from it:

```toml
[sources.analysis]
repository = "https://github.com/teorth/analysis"
rev = ""                # filled in by --update-rev --source analysis
roots = ["Analysis"]    # optional, like [declarations] roots for [source]

[[snippet]]
id = "six-ne-two"       # ids are shared by all repositories
source = "analysis"
file = "Analysis/Section_2_1.lean"
decl = "Nat.six_ne_two"
```

- Each repository has its own pinned commit: `--update-rev --source analysis` moves the `rev` of `[sources.analysis]`, and `--repo analysis=PATH` reads it from a local clone.
- The source line of a snippet from `[sources.NAME]` begins with the repository's `owner/repo`, linked to its pinned commit. A block that mixes repositories names each one.
- `\leandecl{Name}` looks in the current repository first, then in the only other one that has the name; if several have it, it warns.
- `\leansource{analysis}` makes `\leanfile`, `\leancommit`, `\mathlibline`, `\leanrepourl`, `\leanreponame` and the other repository commands refer to that repository until the end of the current group, as in `{\leansource{analysis}\leancommit}`; `\leansource{}` returns to `[source]`.

## The script

Run it from the document's directory, which contains `lean/snippets.toml`.

| Command | Effect |
| --- | --- |
| `python3 extract_snippets.py` | Write `lean/generated/` for the pinned `rev`. |
| `--check` | Exit with an error if `lean/generated/` is out of date, for CI. |
| `--update-rev [BRANCH]` | Pin the head of `BRANCH` (default: the default branch) and regenerate; `rev` changes only if every snippet extracts. |
| `--update-rev --source NAME` | The same for `[sources.NAME]`. |
| `--clean` | Delete every `.tex` file in `lean/generated/` and write all of them afresh. |
| `--repo PATH` | Read the Lean repository from this clone; `--repo NAME=PATH` for `[sources.NAME]` (repeatable). |
| `--config FILE` | Use another `snippets.toml`; outputs go to `generated/` next to it. |

Errors are reported for all snippets at once, and a failed run writes and deletes nothing. A successful run deletes the generated files of snippets that were removed or renamed.

It writes one `<id>.tex` per snippet, `source.tex` with each repository's URL, commit, commit date, and Lean and Mathlib versions, and `declarations.tex`, the index of declarations used by `\leandecl`.

## LaTeX commands

| Command | Result |
| --- | --- |
| `\leansnippet{id}` | The snippet, followed by a link to its lines at the pinned commit. |
| `\leansnippet{id1,id2,...}` | Several snippets in one code block, separated by blank lines, with one source line. |
| `\lean\|code\|` | Inline code (not inside the arguments of other commands). |
| `\leanname{Name}` | An identifier in code font, breakable at `.`, `_` and `/`. |
| `\leandecl[text]{Name}` | A declaration of the repository, linked to its line; full or unambiguous short name. |
| `\leanfile[text]{path}` | A file or directory of the repository, linked. |
| `\mathlib[text]{Name}` | A Mathlib declaration, linked to the Mathlib documentation. |
| `\mathlibline[text]{path}{line}` | A line of a Mathlib file, at the Mathlib commit of the pinned commit. |
| `\leancommit` | The short commit hash, linked to the repository at that commit. |
| `\leanrepourl`, `\leanreponame`, `\leanrev`, `\leanrevshort`, `\leanrevdate`, `\leanversion`, `\mathlibversion`, `\mathlibrev` | The repository URL, `owner/repo`, commit, short commit, commit date, Lean version, Mathlib version and Mathlib commit. |
| `\leansource{NAME}` | Until the end of the group, the commands above refer to `[sources.NAME]`; `\leansource{}` returns to `[source]`. |

### Customization

Redefine these after loading the package:

- `\leansnippetdir`: the directory of the generated files, `lean/generated/` by default (set it in the preamble);
- `\leancodesize`: the font size of displayed code, `\small` by default;
- `\LeanShowSourcefalse`: no source line below displayed snippets;
- `\LeanRepoFormat`: how a source line names a repository other than `[source]`, given its linked `owner/repo`; `#1:\space` by default;
- the colors `LeanBackground`, `LeanKeywordColor`, `LeanTacticColor`, `LeanDeclNameColor`, `LeanCommentColor`, `LeanStringColor` and `LeanSourceColor`, and the token styles `\LeanKeyword`, `\LeanSort`, `\LeanTactic`, `\LeanDeclName`, `\LeanComment`, `\LeanDocComment`, `\LeanString`, `\LeanAttribute` and `\LeanNumber`, each taking the token as its argument.

The package makes JuliaMono the document's monospaced font, so that `\texttt`, `\url` and Lean code match; JuliaMono covers the Unicode characters that Lean code uses.

### Other hosts

Links follow GitHub's URLs. For another host, redefine the URL macros after loading the package; for GitLab:

```latex
\renewcommand\LeanFileURL[1]{\leanrepourl/-/blob/\leanrev/#1}
\renewcommand\LeanLinesURL[3]{\LeanFileURL{#1}\#L#2-#3}
\renewcommand\LeanCommitURL{\leanrepourl/-/tree/\leanrev}
```

On Codeberg and other Forgejo or Gitea hosts, `\LeanFileURL` and `\LeanCommitURL` use `/src/commit/` instead of `/blob/` and `/tree/`. `\LeanLineURL{file}{line}`, used by `\leandecl`, is built from `\LeanFileURL`.

## Building and publishing

- `\leansnippet{a,b}` writes a temporary file `<jobname>.lsn`. Add `*.lsn` to `.gitignore`, and `push @generated_exts, 'lsn';` to your `latexmkrc` so that `latexmk -c` deletes it.
- For arXiv, upload `leansnippets.sty` and `lean/generated/` with the document, and select XeLaTeX with a [`00README.json`](https://info.arxiv.org/help/00README.html):

  ```json
  {"spec_version": 1, "process": {"compiler": "xelatex"},
   "sources": [{"filename": "main.tex", "usage": "toplevel"}]}
  ```

  arXiv does not offer LuaLaTeX.
- On Overleaf, upload the same files and choose XeLaTeX or LuaLaTeX as the compiler.
- In CI, `python3 extract_snippets.py --check` fails when `lean/generated/` does not match `snippets.toml`.

## Limitations

- Highlighting is lexical: comments, strings, numbers, keywords, and a fixed list of common tactics. The code is not elaborated.
- Declaration boundaries come from indentation, not from Lean: a declaration ends before the next line that starts at column 0 with a new command (a `--` comment does not count). Look over new snippets.
- pdfLaTeX is not supported; Lean's Unicode needs XeLaTeX or LuaLaTeX.

## Tests

```bash
python3 -m unittest discover tests
```

The tests build small Lean repositories with git in a temporary directory; the LaTeX tests run when `xelatex` and JuliaMono are installed.

## License

[MIT](LICENSE)
