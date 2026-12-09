import io
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import httpx2
import pytest
import yaml

from anki_vocab import audio, authoring, cli, config, identity, llm, notes, paths, templates
from anki_vocab.anki import AnkiConnect, AnkiError
from anki_vocab.quality import fields_to_review
from tests.conftest import CONFIG, NOUN, complete
from tests.test_config import _spec
from tests.test_llm import client_for, envelope, message

SAMPLES = Path(__file__).with_name("fixtures") / "catalog.json"
PAIRS = {"en-es", "en-fr", "en-ja", "en-de", "en-hi", "en-ko", "en-it", "en-zh",
         "es-fr", "es-de", "es-zh"}


def test_shipped_catalog_and_reference_entries():
    rows = json.loads(SAMPLES.read_text(encoding="utf-8"))
    assert {r["pair"] for r in rows} == PAIRS == {p.stem for p in config.PRESETS_DIR.glob("[!_]*.yaml")}
    for row in rows:
        cfg = config.load(CONFIG, preset="builtin:" + row["pair"])
        entry = row["entry"]
        llm.validate_entry(entry, cfg, row["pinned"])
        assert not fields_to_review(entry, cfg)
        source, target = row["pair"].split("-")
        assert cfg.languages["source"]["code"] == source
        assert cfg.languages["target"]["code"].split("-")[0] == target
        assert entry["tags"][0].startswith("topic::" if source == "en" else "tema::")
        card = templates.resolve(cfg)[0]
        assert f'lang="{source}"' in card["front"]
        assert f'lang="{cfg.languages["target"]["code"]}"' in card["back"]
        assert "dir=\"auto\"" in card["front"]
        if target in {"zh", "ja", "ko", "hi"}:
            assert "{{reading}}" in card["back"] and "{{reading}}" not in card["front"]
        if target in {"ja", "ko", "zh"}:
            assert "{{gender}}" not in card["back"]
        if target == "zh":
            assert "conjugation" not in cfg.schema_cfg
            assert entry["reading"] == {"银行": "yínháng", "行走": "xíngzǒu"}[row["pinned"]]
        if target == "ko":
            assert entry["reading"] == "듣따"


def test_course_names_resolve_without_overwriting_private_presets(tmp_path, monkeypatch, write_config):
    monkeypatch.setenv("ANKI_VOCAB_HOME", str(tmp_path))
    custom = paths.user_presets_dir() / "es-zh.yaml"
    custom.parent.mkdir()
    custom.write_text("extends: builtin:es-zh\nlanguages: {target: {name: Custom}}\n", encoding="utf-8")
    path = write_config(anki={"profiles": {"main": {"deck": "Vocab::{preset}", "note_type": "Vocab {preset}"}}})
    assert config.load(path, preset="es-zh").lang_vars["target_name"] == "Custom"
    assert config.load(path, preset="builtin:es-zh").lang_vars["target_name"] == "Standard Mandarin Chinese"
    cfg = config.load(path, preset="en-it")
    assert (cfg.profile.deck, cfg.profile.note_type) == ("Vocab::en-it", "Vocab en-it")


@pytest.mark.parametrize("word,translation,context", [
    ("dormir", "dormir", "por la noche"), ("a*b", "x", "y"), ("café", "café", None),
])
def test_request_identity_and_literal_fields(cfg, word, translation, context):
    key = identity.request_id(cfg, word, translation, context)
    assert key != identity.request_id(cfg, word, translation, "otro sentido")
    fields = notes.build_fields(dict(NOUN, term_source=word, term_target=translation,
                                     construction="x < y & z"), cfg, entry_id=key, context=context or "")
    assert fields["term_source"] == word and fields["term_target"] == translation
    assert fields["construction"] == "x &lt; y &amp; z"
    assert fields["_vocab_id"] == key


def test_review_corrects_only_the_flagged_prose(cfg):
    wrong = dict(NOUN, usage_note="En français, on dit « essayer un vêtement » et non « s’essayer un vêtement ». Le verbe n’est pas pronominal dans ce sens.")
    bodies = []
    def handler(request):
        bodies.append(json.loads(request.content))
        answer = complete(wrong, cfg.json_schema(True)) if len(bodies) == 1 else {"usage_note": "En este caso el verbo francés se usa sin pronombre reflexivo."}
        return httpx2.Response(200, json=envelope(message(json.dumps(answer))))
    result = llm.generate_entry(client_for(handler), cfg, "la planta")
    assert len(bodies) == 2 and list(bodies[1]["text"]["format"]["schema"]["properties"]) == ["usage_note"]
    assert result["example_target"] == NOUN["example_target"]
    assert result["usage_note"].startswith("En este caso")


def test_pinned_translation_and_required_content(cfg):
    llm.validate_entry(NOUN, cfg, "étage")
    llm.validate_entry(NOUN, cfg, "l’étage")
    for entry, pin in [(NOUN, "la plante"), (dict(NOUN, definition=" "), None),
                       (dict(NOUN, tags=[]), None), (dict(NOUN, tags=["tema::casa"] * 2), None)]:
        with pytest.raises(llm.GenerationError):
            llm.validate_entry(entry, cfg, pin)


def test_korean_citation_reading_and_unquoted_explanations():
    cfg = config.load(CONFIG, preset="builtin:en-ko")
    for word, good, bad in [("듣다", "듣따", "들따"), ("걷다", "걷따", "거러요 [거러요]")]:
        assert "reading" in fields_to_review({"term_target": word, "reading": bad}, cfg)
        assert not fields_to_review({"term_target": word, "reading": good}, cfg)


def test_template_uses_physical_fields_and_omits_absent_blocks(cfg):
    cfg.field_map["term_source"] = "Source word"
    del cfg.field_map["gender"]
    front, back = (templates.resolve(cfg)[0][side] for side in ("front", "back"))
    assert "{{Source word}}" in front and "{{term_source}}" not in front
    assert "{{gender}}" not in back and "class=\"gender\"" not in back


@pytest.mark.parametrize("name,codes", [("no-de", ("no", "de")), ("es-zh-Hant", ("es", "zh-Hant")),
                                         ("sr-Latn-es", ("sr-Latn", "es")), ("en-pt-BR", ("en", "pt-BR"))])
def test_draft_round_trip(tmp_path, monkeypatch, name, codes):
    monkeypatch.setenv("ANKI_VOCAB_HOME", str(tmp_path))
    spec = _spec()
    spec["labels"]["definition"] = 'Définition: "mot" & sens'
    monkeypatch.setattr(authoring, "generate_preset", lambda *args: spec)
    assert authoring.pair_codes(name) == codes
    result, _ = authoring.create_drafted(name, object(), "model", "high")
    data = yaml.safe_load(result.read_text(encoding="utf-8"))
    assert data["languages"]["source"]["code"] == codes[0]
    assert data["labels"] == spec["labels"]
    cfg = config.load(CONFIG, preset=str(result))
    assert templates.resolve(cfg)


def test_invalid_draft_is_never_installed(tmp_path, monkeypatch):
    monkeypatch.setenv("ANKI_VOCAB_HOME", str(tmp_path))
    monkeypatch.setattr(authoring, "generate_preset", lambda *args: _spec(forms_fields=[
        {"key": "bad.path", "label": "x", "description": "form"}]))
    with pytest.raises(config.ConfigError):
        authoring.create_drafted("en-pl", object(), "model", "high", CONFIG)
    assert not (paths.user_presets_dir() / "en-pl.yaml").exists()


def test_input_bom_escaped_pipe_and_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO("\ufeff# list\ncafé | coffee | a \\| b\n"))
    args = cli.build_parser().parse_args(["-f", "-"])
    assert cli.parse_terms(args) == [cli.Term("café", "coffee", "a | b")]
    bad = tmp_path / "bad.txt"
    bad.write_text("# list\none | two | three | four", encoding="utf-8-sig")
    with pytest.raises(config.ConfigError, match="Line 2"):
        cli.parse_terms(cli.build_parser().parse_args(["-f", str(bad)]))
    monkeypatch.setattr(cli, "generate_entry", lambda *args: pytest.fail("stdin already holds terms"))
    assert cli.main(["-f", "-", "--validate", "--config", str(CONFIG)]) == 1


def test_mixed_batch_exits_nonzero(monkeypatch, tmp_path, caplog):
    file = tmp_path / "words.txt"
    file.write_text("ok\nbad", encoding="utf-8")
    def respond(client, cfg, word, *args):
        if word == "bad":
            raise llm.GenerationError("controlled failure")
        return NOUN
    monkeypatch.setattr(cli, "generate_entry", respond)
    assert cli.main(["--dry-run", "-f", str(file), "--config", str(CONFIG)]) == 2
    assert "controlled failure" in caplog.text


def test_dry_run_and_rejection_leave_the_archive_untouched(monkeypatch, write_config, tmp_path):
    from tests.test_cli import FakeAnki
    archive = tmp_path / "never-created"
    config_path = write_config(audio={"archive_dir": str(archive)})
    monkeypatch.setattr(audio, "fetch", lambda *a, **k: pytest.fail("preview fetched audio"))
    monkeypatch.setattr(cli, "generate_entry", lambda *a: NOUN.copy())
    fake = FakeAnki()
    monkeypatch.setattr(AnkiConnect, "invoke", lambda self, a, **p: fake(a, **p))
    for flag in ["--dry-run", "--validate"]:
        monkeypatch.setattr("builtins.input", lambda prompt: "n")
        assert cli.main(["la planta", flag, "--config", str(config_path)]) == 0
    assert not archive.exists() and not fake.media and not fake.notes


def test_commons_identifies_language_word_and_attribution(monkeypatch, tmp_path):
    search = {"query": {"search": [
        {"title": "File:LL-Q1860 (eng)-Alice-pain.wav"}, {"title": "File:LL-Q150 (fra)-Anne-Marie-pain.wav"},
        {"title": "File:LL-Q150 (fra)-Alice-pain.wav"}]}}
    assert audio._word_in_title(search["query"]["search"][0]["title"], "Q150") is None
    assert audio._word_in_title(search["query"]["search"][1]["title"], "Q150") is None
    assert audio._normalize("Maße") != audio._normalize("Masse")
    assert audio._normalize("İ") != audio._normalize("I")
    assert audio._normalize("café") == audio._normalize("cafe\u0301")
    info = {"url": "https://example.test/a.wav", "descriptionurl": "https://example.test/page",
            "extmetadata": {k: {"value": v} for k, v in
                            [("Artist", "<b>Alice</b>"), ("LicenseShortName", "CC BY-SA 4.0")]}}
    replies = [MagicMock() for _ in range(3)]
    replies[0].__enter__.return_value.json.return_value = search
    replies[1].__enter__.return_value.json.return_value = {"query": {"pages": {"1": {"imageinfo": [info]}}}}
    replies[2].__enter__.return_value.iter_content.return_value = [b"RIFF"]
    get = MagicMock(side_effect=replies)
    monkeypatch.setattr(audio, "_get", get)
    metadata = {}
    assert audio.from_lingualibre("pain", tmp_path / "file", qid="Q150", metadata=metadata).read_bytes() == b"RIFF"
    assert get.call_args_list[1].kwargs["params"]["titles"] == search["query"]["search"][2]["title"]
    assert "Alice · CC BY-SA 4.0" in metadata["credit"] and "https://example.test/page" in metadata["credit"]


def test_target_reading_reaches_speech_without_becoming_the_spoken_text(monkeypatch, tmp_path):
    speech = MagicMock()
    speech.return_value.__enter__.return_value.iter_bytes.return_value = [b"spoken"]
    client = MagicMock()
    client.audio.speech.with_streaming_response.create = speech
    monkeypatch.setattr(audio, "from_lingualibre", lambda *a, **k: pytest.fail("reading ambiguous"))
    meta = {}
    result = audio.fetch("银行", tmp_path / "bank", client=client, metadata=meta, audio_cfg={
        "language": "Standard Mandarin Chinese", "language_code": "zh-Hans", "reading_hint": "银行 is pronounced yínháng",
        "sources": ["lingualibre", "openai_tts"]})
    assert result.is_file() and "OpenAI TTS" in meta["credit"]
    assert speech.call_args.kwargs["input"] == "银行"
    assert "zh-Hans" in speech.call_args.kwargs["instructions"] and "yínháng" in speech.call_args.kwargs["instructions"]


def test_retry_after_and_invalid_add_note_replies(monkeypatch):
    monkeypatch.setattr(audio.time, "time", lambda: 0.0)
    assert audio._retry_delay("Thu, 01 Jan 1970 00:00:02 GMT", 1) == 2
    assert audio._retry_delay("bogus", 1) == 1
    anki = AnkiConnect()
    resp = MagicMock()
    monkeypatch.setattr(anki._session, "post", lambda *a, **k: resp)
    for reply in [{"error": None}, {"result": None, "error": None}, {"result": True, "error": None}]:
        resp.json.return_value = reply
        with pytest.raises(AnkiError):
            anki.add_note({})


def test_new_setup_and_example_offer_english_spanish_first(monkeypatch, capsys):
    from anki_vocab import wizard
    default = config.load(Path(__file__).resolve().parents[1] / "config.example.yaml")
    monkeypatch.setattr(wizard, "_ask", lambda question, default: default)
    assert wizard._pick_preset() == default.preset_path.stem == "en-es"
    assert config.available_presets()[:8] == ["en-es", "en-fr", "en-ja", "en-de", "en-hi", "en-ko", "en-it", "en-zh"]
    output = capsys.readouterr().out
    assert "English → Standard Italian" in output and "simplified characters" in output


def test_optional_required_audio_allows_retry_and_explicit_text(monkeypatch, write_config):
    from tests.test_cli import FakeAnki
    cfgfile = write_config(audio={"required": True})
    fake = FakeAnki()
    monkeypatch.setattr(AnkiConnect, "invoke", lambda self, a, **p: fake(a, **p))
    monkeypatch.setattr(cli, "generate_entry", lambda *a: NOUN.copy())
    monkeypatch.setattr(audio, "fetch", lambda *a, **k: None)
    args = ["la planta", "--config", str(cfgfile)]
    assert cli.main(args) == 1 and not fake.notes and not fake.media
    assert cli.main([*args, "--no-audio"]) == 0 and len(fake.notes) == 1


def test_custom_headings_allow_legacy_import_and_template_preview(cfg, capsys):
    anki = MagicMock()
    legacy_back = ('<div class="term fr">{{term_target}}</div>'
                   '<div class="titre">Définition</div><div class="contenu">{{definition}}</div>')
    existing = {c["name"]: {"Front": "{{term_source}}", "Back": legacy_back}
                for c in templates.resolve(cfg)}
    cfg.labels["definition"] = "Sens"
    anki.invoke.side_effect = lambda action, **params: {
        "modelTemplates": existing, "modelStyling": {"css": ""}}[action]
    anki.model_names.return_value = [cfg.profile.note_type]
    anki.deck_names.return_value = [cfg.profile.deck]
    anki.model_field_names.return_value = cfg.anki_field_order
    assert cli.ensure_deck_and_model(anki, cfg, create=False) == cfg.anki_field_order
    cli.update_templates(anki, cfg, preview=True)
    assert "Sens" in capsys.readouterr().out
    existing["Production"]["Front"] = '<div data-anki-vocab-pair="en/de">{{term_source}}</div>'
    with pytest.raises(AnkiError, match="separate note type"):
        cli.ensure_deck_and_model(anki, cfg, create=False)


@pytest.mark.parametrize("legacy", [False, True])
def test_unqualified_requests_reach_generation_after_a_saved_sense(tmp_path, monkeypatch, legacy):
    monkeypatch.setenv("ANKI_VOCAB_HOME", str(tmp_path))
    cfg = config.load(CONFIG, preset="en-es")
    anki = MagicMock()
    anki.find_notes.side_effect = lambda query: [17] if '"term\\_source:bank"' in query else []
    anki.notes_info.return_value = [{"modelName": cfg.profile.note_type, "fields": {
        "term_source": {"value": "bank"}, "term_target": {"value": "la orilla"},
        "context": {"value": "edge of a river"}, "sense_hint": {"value": "riverside"}}}]
    fields = [f for f in cfg.anki_field_order if not (legacy and f == "_vocab_id")]
    term = cli.Term("bank")
    key = identity.request_id(cfg, term.word, None, None)
    assert not cli._known_request(anki, cfg, term, key, fields)


@pytest.mark.parametrize("profile_preset", [False, True])
def test_new_preset_can_be_the_missing_active_pair(tmp_path, monkeypatch, write_config, profile_preset):
    monkeypatch.setenv("ANKI_VOCAB_HOME", str(tmp_path / "home"))
    settings = {"llm": {"model": "draft-model"}}
    if profile_preset:
        settings["anki"] = {"profiles": {"main": {"deck": "Test", "note_type": "Test", "preset": "it-pl"}}}
    else:
        settings["preset"] = "it-pl"
    path = write_config(**settings)
    generate = MagicMock(return_value=_spec())
    monkeypatch.setattr(authoring, "generate_preset", generate)
    assert cli.main(["--new-preset", "it-pl", "--profile", "main", "--config", str(path)]) == 0
    assert generate.call_args.args[3] == "draft-model"
    assert config.load(path).preset_path.name == "it-pl.yaml"


def test_draft_model_respects_existing_presets_and_reports_unrelated_missing_pairs(tmp_path, monkeypatch, write_config):
    monkeypatch.setenv("ANKI_VOCAB_HOME", str(tmp_path / "home"))
    existing = tmp_path / "custom.yaml"
    existing.write_text("extends: es-fr\nllm: {model: inherited-model}\n", encoding="utf-8")
    path = write_config(preset=str(existing), llm=None)
    assert config.draft_model(path, None, "it-pl", "default-model") == "inherited-model"
    path = write_config(preset="it-pl", llm=None)
    assert config.draft_model(path, None, "it-pl", "default-model") == "default-model"
    with pytest.raises(config.ConfigError, match="Unknown preset 'it-pl'"):
        config.draft_model(path, None, "it-de", "default-model")
