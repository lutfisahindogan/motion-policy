"""The language-policy check: Turkish letters and denylisted Turkish words in text."""

import fnmatch
import re
import tomllib
import unicodedata
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path

from motion_policy import PolicyError

POLICY_FILE = "language-policy.toml"
# Escapes keep this source free of the letters it looks for.
TURKISH_LETTERS = "\u00e7\u011f\u0131\u00f6\u015f\u00fc\u00c7\u011e\u0130\u00d6\u015e\u00dc"
WORD_WITH_TURKISH_LETTER = re.compile(rf"\w*[{TURKISH_LETTERS}]\w*")
IDENTIFIER_PART = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
PATH_LINE = 0  # a finding in a file or folder name has no line


@dataclass(frozen=True)
class Finding:
    path: Path
    line: int
    token: str

    def __str__(self) -> str:
        return f"{self.path.as_posix()}:{self.line}: {self.token}"


def load_denylist() -> frozenset[str]:
    text = files("motion_policy").joinpath("denylist.txt").read_text(encoding="utf-8")
    return frozenset(text.split())


def load_exempt_patterns(policy_path: Path) -> list[str]:
    if not policy_path.is_file():
        raise PolicyError(f"{policy_path} is missing; every repo lists its exempt paths there, even if the list is empty")
    try:
        policy = tomllib.loads(policy_path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise PolicyError(f"{policy_path}: {error}") from error
    unknown_sections = policy.keys() - {"exempt"}
    if unknown_sections:
        raise PolicyError(f"{policy_path}: unknown section {sorted(unknown_sections)[0]!r}; only [[exempt]] is allowed")
    entries = policy.get("exempt", [])
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise PolicyError(f"{policy_path}: `exempt` must be a list of [[exempt]] tables")
    patterns = []
    for entry in entries:
        if entry.keys() != {"path", "reason"} or not all(isinstance(value, str) and value for value in entry.values()):
            raise PolicyError(f"{policy_path}: every [[exempt]] needs a non-empty `path` and `reason` and nothing else")
        patterns.append(entry["path"])
    return patterns


def is_exempt(path: Path, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(path.as_posix(), pattern) for pattern in patterns)


def denylisted_tokens(text: str, denylist: frozenset[str]) -> list[str]:
    parts = (part.lower() for part in IDENTIFIER_PART.findall(text))
    return [part for part in parts if part in denylist]


def author_names(path: Path, text: str) -> list[str]:
    """Person names in package metadata are exempt: the authors and maintainers of a pyproject.toml."""
    if path.name != "pyproject.toml":
        return []
    try:
        project = tomllib.loads(text).get("project", {})
    except tomllib.TOMLDecodeError as error:
        raise PolicyError(f"{path}: {error}") from error
    return [person["name"] for person in project.get("authors", []) + project.get("maintainers", []) if "name" in person]


def check_file(path: Path, denylist: frozenset[str]) -> list[Finding]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise PolicyError(f"{path}: not valid UTF-8 ({error.reason})") from error
    # Composed form, so a letter written as base plus combining mark is still seen.
    text, path_text = (unicodedata.normalize("NFC", value) for value in (text, path.as_posix()))
    for name in author_names(path, text):
        text = text.replace(name, "")
    path_words = WORD_WITH_TURKISH_LETTER.findall(path_text) + denylisted_tokens(path_text, denylist)
    findings = [Finding(path, PATH_LINE, word) for word in dict.fromkeys(path_words)]
    for number, line in enumerate(text.splitlines(), start=1):
        words = WORD_WITH_TURKISH_LETTER.findall(line) + denylisted_tokens(line, denylist)
        findings += [Finding(path, number, word) for word in dict.fromkeys(words)]
    return findings


def check_files(paths: list[Path], policy_path: Path) -> list[Finding]:
    denylist = load_denylist()
    patterns = load_exempt_patterns(policy_path)
    findings = []
    for path in paths:
        if not is_exempt(path, patterns):
            findings += check_file(path, denylist)
    return findings
