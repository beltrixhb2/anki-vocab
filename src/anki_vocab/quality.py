"""Narrow checks for learner-facing text that warrants a second look."""

from __future__ import annotations

import re
import unicodedata

from .config import Config


_WORDS = {
    "en": "the this that these those for with which when someone something means often used because rather usually you your does only should",
    "es": "el los las una unos unas para por con cuando quien quienes alguien algo significa suele usa porque mientras hay del al pero puede verbo",
    "fr": "le les des du une pour avec dans quand signifie souvent dit utilise parce mais plutôt ne pas est verbe français on",
    "de": "der die das den dem des für mit bei wenn jemand bedeutet wird oft weil nicht sich man ist werden einem einen einer auf",
    "it": "il lo gli uno una per con quando qualcuno significa spesso viene perché invece nel nello nella non questo usa",
}
_WORDS = {lang: frozenset(words.split()) for lang, words in _WORDS.items()}
_SCRIPTS = {"zh": ("CJK",), "ja": ("CJK", "HIRAGANA", "KATAKANA"),
            "ko": ("HANGUL",), "hi": ("DEVANAGARI",)}


def _looks_like_target(text: str, source: str, target: str) -> bool:
    prose = re.sub(r"""«[^»]+»|“[^”]+”|„[^“]+“|"[^"]+"|‘[^’]+’|(?<!\w)'[^']+'(?!\w)""", " ", text)
    if target in _SCRIPTS:
        letters = [c for c in prose if c.isalpha()]
        native = sum(unicodedata.name(c, "").startswith(_SCRIPTS[target]) for c in letters)
        return len(letters) >= 20 and native / len(letters) > 0.8
    words = re.findall(r"[^\W\d_]+", prose.casefold())
    if len(words) < 8 or target not in _WORDS:
        return False
    hits = set(words)
    target_hits = hits & (_WORDS[target] - _WORDS[source])
    source_hits = hits & (_WORDS[source] - _WORDS[target])
    return len(target_hits) >= 4 and len(source_hits) <= 1


def fields_to_review(entry: dict, cfg: Config) -> dict[str, str]:
    source = cfg.lang_vars["source_code"].split("-")[0]
    target = cfg.lang_vars["target_code"].split("-")[0]
    issues = {}
    if source in _WORDS and target != source:
        for field in ("usage_note", "false_friend", "example_source", "example_2_source", "literal"):
            text = entry.get(field)
            if isinstance(text, str) and _looks_like_target(text, source, target):
                issues[field] = f"Rewrite the prose in {cfg.lang_vars['source_name']}. Preserve quoted target words."
    spec = cfg.schema_cfg.get("reading")
    if isinstance(spec, dict) and spec.get("pattern") and isinstance(entry.get("reading"), str):
        if not re.fullmatch(spec["pattern"], entry["reading"]):
            issues["reading"] = spec.get("description", "Correct the reading of the headword.")
        if target == "ko" and entry["reading"]:
            headword = unicodedata.normalize("NFD", entry.get("term_target") or "")
            reading = unicodedata.normalize("NFD", entry["reading"])
            if headword.endswith("ᆮ다") and not reading.endswith("ᆮ따"):
                issues["reading"] = "In this dictionary form the final ㄷ before 다 is retained and the onset of 다 becomes ㄸ. Give only the full headword's pronunciation in Hangul."
    return issues
