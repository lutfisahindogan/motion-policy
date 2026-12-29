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


def _load_words(name: str) -> frozenset[str]:
    return frozenset(files("motion_policy").joinpath(name).read_text(encoding="utf-8").split())


def load_denylist() -> frozenset[str]:
    return _load_words("denylist.txt")


def load_names() -> frozenset[str]:
    """Product and person names, which are not Turkish text."""
    return _load_words("names.txt")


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


def turkish_tokens(text: str, denylist: frozenset[str], names: frozenset[str]) -> list[str]:
    """Every Turkish word of `text`, repeats included."""
    # Composed form, so a letter written as base plus combining mark is still seen.
    text = unicodedata.normalize("NFC", text)
    words = WORD_WITH_TURKISH_LETTER.findall(text) + denylisted_tokens(text, denylist)
    return [word for word in words if word not in names]


def author_names(path: Path, text: str) -> list[str]:
    """Person names in package metadata are exempt: the authors and maintainers of a pyproject.toml."""
    if path.name != "pyproject.toml":
        return []
    try:
        project = tomllib.loads(text).get("project", {})
    except tomllib.TOMLDecodeError as error:
        raise PolicyError(f"{path}: {error}") from error
    return [person["name"] for person in project.get("authors", []) + project.get("maintainers", []) if "name" in person]


def check_file(path: Path, denylist: frozenset[str], names: frozenset[str]) -> list[Finding]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise PolicyError(f"{path}: not valid UTF-8 ({error.reason})") from error
    text = unicodedata.normalize("NFC", text)
    for name in author_names(path, text):
        text = text.replace(name, "")
    findings = [Finding(path, PATH_LINE, word) for word in dict.fromkeys(turkish_tokens(path.as_posix(), denylist, names))]
    for number, line in enumerate(text.splitlines(), start=1):
        findings += [Finding(path, number, word) for word in dict.fromkeys(turkish_tokens(line, denylist, names))]
    return findings


def check_files(paths: list[Path], policy_path: Path) -> list[Finding]:
    denylist = load_denylist()
    names = load_names()
    patterns = load_exempt_patterns(policy_path)
    findings = []
    for path in paths:
        if not is_exempt(path, patterns):
            findings += check_file(path, denylist, names)
    return findings
