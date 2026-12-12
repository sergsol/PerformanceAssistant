"""Translation quality gates for the UI locale files (frontend/src/i18n/locales/*.json).

These can't prove a translation reads naturally (that needs a native speaker), but they
catch the mistakes that actually ship: a missing key, a lost {placeholder}, an untranslated
copy of English, or one language pasted into another (uk vs ru).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.schemas.request import Language

FRONTEND = Path(__file__).parents[2] / "frontend" / "src"
LOCALES_DIR = FRONTEND / "i18n" / "locales"
LANGS = ["en", "pl", "uk", "de", "ru"]
NON_EN = [lang for lang in LANGS if lang != "en"]
PLACEHOLDER = re.compile(r"\{(\w+)\}")


def load(lang: str) -> dict[str, str]:
    return json.loads((LOCALES_DIR / f"{lang}.json").read_text(encoding="utf-8"))


EN = load("en")

# Keys whose value may legitimately equal the English text (brand names, loanwords).
SAME_AS_ENGLISH_OK = {"app.name", "role.po.label", "role.prodm.label", "home.optional"}


def test_supported_languages_match_everywhere():
    """Locale files, the frontend switcher and the backend Literal must agree."""
    on_disk = sorted(p.stem for p in LOCALES_DIR.glob("*.json"))
    assert on_disk == sorted(LANGS)
    assert sorted(Language.__args__) == sorted(LANGS)
    index_ts = (FRONTEND / "i18n" / "index.tsx").read_text(encoding="utf-8")
    assert sorted(re.findall(r"code: '(\w+)'", index_ts)) == sorted(LANGS)


@pytest.mark.parametrize("lang", NON_EN)
def test_same_keys_as_english(lang: str):
    tr = load(lang)
    assert set(tr) - set(EN) == set(), f"{lang}: unknown keys"
    assert set(EN) - set(tr) == set(), f"{lang}: missing keys"


@pytest.mark.parametrize("lang", NON_EN)
def test_placeholders_preserved(lang: str):
    tr = load(lang)
    bad = {
        k: (set(PLACEHOLDER.findall(EN[k])), set(PLACEHOLDER.findall(v)))
        for k, v in tr.items()
        if set(PLACEHOLDER.findall(EN[k])) != set(PLACEHOLDER.findall(v))
    }
    assert not bad, f"{lang}: placeholders differ: {bad}"


@pytest.mark.parametrize("lang", LANGS)
def test_no_empty_or_padded_values(lang: str):
    for key, value in load(lang).items():
        assert value.strip(), f"{lang}.{key} is empty"
        assert value == value.strip(), f"{lang}.{key} has stray whitespace"
        assert "  " not in value, f"{lang}.{key} has a double space"


@pytest.mark.parametrize("lang", NON_EN)
def test_ui_strings_are_actually_translated(lang: str):
    tr = load(lang)
    untranslated = [
        k
        for k, v in tr.items()
        if v == EN[k] and not k.startswith("level.") and k not in SAME_AS_ENGLISH_OK
    ]
    assert not untranslated, f"{lang}: still English: {untranslated}"


@pytest.mark.parametrize("lang", NON_EN)
def test_band_names_are_distinct(lang: str):
    tr = load(lang)
    bands = {tr["band.Below"], tr["band.Meets"], tr["band.Exceeds"]}
    assert len(bands) == 3


@pytest.mark.parametrize("lang", ["uk", "ru"])
def test_cyrillic_locales_are_cyrillic(lang: str):
    tr = load(lang)
    for key in ("home.title", "home.intro", "assess.title", "assess.privacy", "error.network"):
        letters = re.findall(r"[^\W\d_]", tr[key])
        cyr = [c for c in letters if "Ѐ" <= c <= "ӿ"]
        assert len(cyr) / len(letters) > 0.8, f"{lang}.{key} is not mostly Cyrillic"


def test_ukrainian_and_russian_are_not_mixed_up():
    uk_text = " ".join(load("uk").values())
    ru_text = " ".join(load("ru").values())
    assert not re.search(r"[ыэёъ]", uk_text.lower()), "Russian-only letters in uk.json"
    assert not re.search(r"[іїєґ]", ru_text.lower()), "Ukrainian-only letters in ru.json"
    assert re.search(r"[іїє]", uk_text.lower())
    assert re.search(r"[ыэё]", ru_text.lower())


def test_polish_and_german_use_native_characters():
    assert re.search(r"[ąćęłńóśźż]", " ".join(load("pl").values()).lower())
    assert re.search(r"[äöüß]", " ".join(load("de").values()).lower())


@pytest.mark.parametrize("lang", NON_EN)
def test_no_leftover_english_sentences(lang: str):
    """Catch half-translated sentences such as 'Wybierz your role'."""
    stop = re.compile(r"\b(the|your|and|with|please|describe|select)\b", re.I)
    for key, value in load(lang).items():
        if key.startswith("level.") or key.startswith("role."):
            continue
        assert not stop.search(value), f"{lang}.{key} contains English words: {value!r}"


def test_locales_cover_every_role_and_level_in_the_ui():
    roles_ts = (FRONTEND / "data" / "roles.ts").read_text(encoding="utf-8")
    level_keys = set(re.findall(r"key: '([a-z_]+)'", roles_ts))
    group_ids = set(re.findall(r"id: '([a-z]+)'", roles_ts))
    for lang in LANGS:
        tr = load(lang)
        assert {k[len("level.") :] for k in tr if k.startswith("level.")} == level_keys
        assert {k.split(".")[1] for k in tr if k.startswith("role.")} == group_ids
