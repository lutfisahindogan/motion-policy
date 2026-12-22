from pathlib import Path

import pytest

from motion_policy import PolicyError
from motion_policy.cli import main
from motion_policy.policy import TURKISH_LETTERS, check_files, load_denylist

DENYLISTED_WORD = sorted(load_denylist())[0]
TURKISH_WORD = "ba" + TURKISH_LETTERS[1] + "la"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("language-policy.toml").write_text("", encoding="utf-8")
    return tmp_path


def write(name: str, text: str) -> Path:
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def run(capsys, *names: str) -> tuple[int, str]:
    code = main(list(names))
    return code, capsys.readouterr().out


def test_clean_file_passes(repo, capsys):
    write("a.py", "value = 1  # plain English\n")

    assert run(capsys, "a.py") == (0, "")


def test_turkish_letter_in_a_comment_is_reported_with_its_word(repo, capsys):
    write("a.py", f"value = 1\n# {TURKISH_WORD}\n")

    assert run(capsys, "a.py") == (1, f"a.py:2: {TURKISH_WORD}\n")


@pytest.mark.parametrize("identifier", [f"{DENYLISTED_WORD}_id", f"get{DENYLISTED_WORD.title()}", DENYLISTED_WORD.upper()])
def test_denylisted_word_inside_an_identifier_is_reported(repo, capsys, identifier):
    write("a.py", f"{identifier} = 1\n")

    assert run(capsys, "a.py") == (1, f"a.py:1: {DENYLISTED_WORD}\n")


def test_denylisted_word_is_not_found_inside_a_longer_english_word(repo, capsys):
    write("a.py", f"{DENYLISTED_WORD}ically = 1\n")

    assert run(capsys, "a.py") == (0, "")


def test_denylisted_folder_name_is_reported_on_line_zero(repo, capsys):
    write(f"{DENYLISTED_WORD}/a.py", "value = 1\n")

    assert run(capsys, f"{DENYLISTED_WORD}/a.py") == (1, f"{DENYLISTED_WORD}/a.py:0: {DENYLISTED_WORD}\n")


def test_exempt_path_is_skipped(repo, capsys):
    Path("language-policy.toml").write_text('[[exempt]]\npath = "data/*"\nreason = "language data"\n', encoding="utf-8")
    write("data/words.txt", f"{TURKISH_WORD}\n")

    assert run(capsys, "data/words.txt") == (0, "")


def test_author_name_in_pyproject_is_exempt_but_the_rest_is_not(repo, capsys):
    name = "Ay" + TURKISH_LETTERS[4] + "e"
    write("pyproject.toml", f'[project]\nname = "x"\ndescription = "{TURKISH_WORD}"\nauthors = [{{ name = "{name}" }}]\n')

    assert run(capsys, "pyproject.toml") == (1, f"pyproject.toml:3: {TURKISH_WORD}\n")


def test_missing_policy_file_fails_loudly(repo, capsys):
    Path("language-policy.toml").unlink()
    write("a.py", "value = 1\n")

    assert main(["a.py"]) == 2
    assert "language-policy.toml is missing" in capsys.readouterr().err


def test_exempt_entry_without_a_reason_is_refused(repo):
    Path("language-policy.toml").write_text('[[exempt]]\npath = "data/*"\n', encoding="utf-8")

    with pytest.raises(PolicyError, match="path.*reason"):
        check_files([Path("a.py")], Path("language-policy.toml"))


def test_file_that_is_not_utf8_is_refused(repo):
    Path("a.bin").write_bytes(b"\xff\xfe\x00")

    with pytest.raises(PolicyError, match="a.bin"):
        check_files([Path("a.bin")], Path("language-policy.toml"))
