[![CI](https://github.com/lutfisahindogan/motion-policy/actions/workflows/ci.yml/badge.svg)](https://github.com/lutfisahindogan/motion-policy/actions/workflows/ci.yml)

# motion-policy

The shared language-policy check of the motion projects (rules R1 and R2): a pre-commit hook, `no-turkish`, that
fails on Turkish in code. It checks every text file and every file and folder name for:

- the twelve Turkish letters (the cedilla, breve, dotless and dotted i, umlaut and diaeresis forms, both cases) anywhere;
- Turkish words written in plain ASCII, from the denylist `src/motion_policy/denylist.txt`. Identifiers are split at
  `_`, `-`, digits and camelCase, so `get_<word>_id` and `<Word>List` both report `<word>`; a longer word that merely
  contains a listed one is not reported.

The product and person names in `src/motion_policy/names.txt` are never reported. The machine-wide commit check of
orchestrator-gates imports this package from this checkout, so a change here applies to every commit on the machine.

Each finding is one line, `file:line: token` (line `0` for a file or folder name), and the exit code is 1. A missing
or malformed `language-policy.toml`, or no file to check, is exit 2 with one `error:` line.

## Use

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/lutfisahindogan/motion-policy
    rev: v0.1.1
    hooks:
      - id: no-turkish
```

```toml
# language-policy.toml, at the repo root: the exempt paths, each with its reason (fnmatch patterns)
[[exempt]]
path = "src/my_tool/turkish.py"
reason = "language data: Turkish number words"
```

The file is required; a repo with nothing exempt keeps it empty. Two things are exempt everywhere: the author and
maintainer names in `pyproject.toml`, and the git history (only the working tree is read).

## Choices

- **Denylist, no detector.** A word-frequency detector needs a maintained library: `wordfreq`, the usual one, last
  released in 2023, and language detectors are unreliable on single identifier tokens. A short curated list, seeded from
  the MOT-13 rename map and the old voiceover names, has no noise and grows by one line per word found.
- **No dependencies, `argparse` for the one command.** The hook installs into a fresh environment on every machine, so
  it stays small; a typed CLI library earns nothing for a command that takes file names.
- **The hook repo is public.** pre-commit in the CI of another repo clones it by URL; a private repo would need a
  token secret in every project.

## Develop

```sh
uv sync
uv run pytest -q
uv run no-turkish $(git ls-files)
```
