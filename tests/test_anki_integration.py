import html
import json
import os
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from anki_vocab import audio, authoring, cli, config, notes, templates
from anki_vocab.anki import AnkiConnect, AnkiError
from tests.conftest import CONFIG, NOUN
from tests.test_config import _spec
from tests.test_multilingual import SAMPLES


@pytest.fixture
def collection(monkeypatch, tmp_path):
    if packages := os.getenv("ANKI_AUDIT_PACKAGES"):
        monkeypatch.setattr(sys, "path", [*sys.path, packages])
    pytest.importorskip("anki.collection")
    from anki.collection import Collection
    from anki.lang import set_lang

    monkeypatch.setenv("ANKI_VOCAB_HOME", str(tmp_path / "home"))
    set_lang("en_US")
    col = Collection(str(tmp_path / "test.anki2"))
    try:
        yield col
    finally:
        col.close()


@pytest.fixture
def bridge(collection, monkeypatch):
    addon = os.getenv("ANKI_AUDIT_ADDON")
    if not addon:
        pytest.skip("Set ANKI_AUDIT_ADDON to run against the installed AnkiConnect add-on.")
    pkg = ModuleType("test_vocab_addon")
    pkg.__path__ = [addon]
    monkeypatch.setitem(sys.modules, pkg.__name__, pkg)
    from test_vocab_addon.legacy import Legacy
    from test_vocab_addon.runtime import Runtime
    from test_vocab_addon.services import Services

    owner = SimpleNamespace()
    owner.runtime = Runtime(owner)
    api = Legacy(owner, Services(owner.runtime, collection, "anki-vocab-test"))
    def invoke(self, action, **params):
        if action == "notesInfo":
            params.setdefault("query", None)
        try:
            return api.call(action, api.normalize_params(action, params))
        except Exception as exc:
            raise AnkiError(str(exc)) from exc
    monkeypatch.setattr(AnkiConnect, "invoke", invoke)
    return AnkiConnect()


def test_add_review_and_replay_all_shipped_pairs(bridge, collection, monkeypatch, write_config):
    path = write_config(anki={"profiles": {"main": {"deck": "Test::{preset}", "note_type": "Test {preset}"}}},
                        cards={"recognition": True, "listening": True})
    rows = json.loads(SAMPLES.read_text(encoding="utf-8"))
    for row in rows:
        opts = ["--config", str(path), "--preset", "builtin:" + row["pair"]]
        assert cli.main([*opts, "--init"]) == 0
        args = [*opts, row["word"], "-t", row["pinned"], "-c", row["context"], "--no-audio"]
        monkeypatch.setattr(cli, "generate_entry", lambda *a: row["entry"])
        if row["pair"] == "es-fr":
            explanation = "En «je l’essaie», je es la persona que se prueba la prenda y l’ representa la prenda."
            answers = iter(("e", "usage_note", explanation, "y"))
            monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
            assert cli.main([*args, "--validate"]) == 0
        else:
            assert cli.main(args) == 0
        monkeypatch.setattr(cli, "generate_entry", lambda *a: pytest.fail("Repeated request spent a model call"))
        assert cli.main(args) == 0
        ids = collection.find_notes(f'"deck:Test::{row["pair"]}"')
        assert len(ids) == 1
        note = collection.get_note(ids[0])
        if row["pair"] == "es-fr":
            assert note["usage_note"] == explanation
        production, recognition = sorted(note.cards(), key=lambda c: c.ord)
        assert [production.ord, recognition.ord] == [0, 1]
        assert html.escape(row["entry"]["term_source"], quote=False) in production.question()
        assert html.escape(row["pinned"], quote=False) in recognition.question()
        if reading := row["entry"].get("reading"):
            assert reading in production.answer()
    assert collection.note_count() == len(rows)


def test_audio_approval_content_collisions_and_force(bridge, collection, monkeypatch, write_config, tmp_path):
    archive = tmp_path / "audio"
    path = write_config(cards={"recognition": True, "listening": True}, audio={"archive_dir": str(archive)})
    opts = ["--config", str(path)]
    assert cli.main([*opts, "--init"]) == 0
    assert cli.main([*opts, "--init", "--preset", "es-de"]) == 1
    entry = dict(NOUN, term_source="alquilar", term_target="louer", example_target="Je loue un vélo.")
    monkeypatch.setattr(cli, "generate_entry", lambda *a: entry.copy())
    def clip(text, dest, **kwargs):
        file = dest.with_name(dest.name + ".wav")
        file.write_bytes(text.encode())
        return file
    monkeypatch.setattr(audio, "fetch", clip)
    assert cli.main([*opts, "alquilar"]) == 0
    first = collection.get_note(collection.find_notes("")[0])
    original = first["example_audio"][7:-1]
    inside = Path(collection.media.dir()) / original
    assert inside.read_bytes() == (archive / original).read_bytes() == "Je loue un vélo.".encode()
    assert len(first.cards()) == 3
    before = set(archive.iterdir())
    entry.update(term_source="arrendar", example_target="Nous louons la maison.")
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    assert cli.main([*opts, "arrendar", "--validate"]) == 0
    assert set(archive.iterdir()) == before and collection.note_count() == 1
    answers = iter(("e", "usage_note", "Arrendar un inmueble.", "y"))
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    assert cli.main([*opts, "arrendar", "--validate"]) == 0
    second = collection.get_note(collection.find_notes('"term_source:arrendar"')[0])
    assert second["usage_note"] == "Arrendar un inmueble."
    next_name = second["example_audio"][7:-1]
    assert next_name != original
    assert (Path(collection.media.dir()) / next_name).read_bytes() == "Nous louons la maison.".encode()
    assert inside.read_bytes() == "Je loue un vélo.".encode()
    assert cli.main([*opts, "arrendar", "--force", "--no-audio"]) == 0
    assert collection.note_count() == 3


@pytest.mark.parametrize("legacy", [False, True])
def test_preview_an_unqualified_word_after_a_pinned_sense(bridge, collection, monkeypatch, legacy):
    cfg = config.load(CONFIG, preset="en-es")
    options = ["--config", str(CONFIG), "--preset", "en-es"]
    if legacy:
        bridge.create_deck(cfg.profile.deck)
        bridge.create_model(cfg.profile.note_type, ["term_source", "term_target", "sense_hint"],
                            [{"Name": "Production", "Front": "{{term_source}}", "Back": "{{term_target}}"}])
    assert cli.main([*options, "--init"]) == 0
    args = [*options, "bank", "--no-audio"]
    river = {"term_source": "bank", "term_target": "la orilla", "sense_hint": "edge of a river"}
    finance = dict(river, term_target="el banco", sense_hint="financial institution")
    monkeypatch.setattr(cli, "generate_entry", lambda *a: river.copy())
    assert cli.main([*args, "-t", "la orilla", "-c", "edge of a river"]) == 0

    prompts = []

    def accept(prompt):
        prompts.append(prompt)
        return "y"

    monkeypatch.setattr("builtins.input", accept)
    assert cli.main([*args, "--validate"]) == 0
    assert len(prompts) == 1
    assert collection.note_count() == 1
    monkeypatch.setattr(cli, "generate_entry", lambda *a: finance.copy())
    assert cli.main([*args, "--validate"]) == 0
    assert len(prompts) == 2
    assert {collection.get_note(n)["term_target"] for n in collection.find_notes("")} == {"la orilla", "el banco"}
    monkeypatch.setattr(cli, "generate_entry", lambda *a: pytest.fail("Identical request was regenerated"))
    assert cli.main(args) == 0
    assert collection.note_count() == 2


@pytest.mark.parametrize("legacy", [False, True])
def test_senses_literals_and_legacy_scheduling(bridge, collection, monkeypatch, legacy):
    cfg = config.load(CONFIG)
    base = ["--config", str(CONFIG)]
    if legacy:
        bridge.create_deck(cfg.profile.deck)
        fields = [f for f in cfg.anki_field_order if f not in {"_vocab_id", "context", "target_hint", "audio_source"}]
        cards = [{"Name": c["name"], "Front": c["front"] + "<small>Old layout</small>", "Back": c["back"]}
                 for c in templates.resolve(cfg, fields)]
        bridge.create_model(cfg.profile.note_type, fields, cards)
    assert cli.main([*base, "--init"]) == 0
    rows = [("dormir", "dormir", "por la noche"), ("probar", "essayer", "ropa"),
            ("probar", "goûter", "comida"), ("tomar", "prendre", ""), ("mar", "mer", ""),
            ("*", "étoile", ""), ('a_"b', "c < d", ""), ("A&B", "lettres", "")]
    for source, target, sense in rows:
        args = [*base, source, "-t", target, "--no-audio"]
        if sense:
            args.extend(["-c", sense])
        monkeypatch.setattr(cli, "generate_entry", lambda *a: dict(NOUN, term_source=source, term_target=target, sense_hint=sense))
        assert cli.main(args) == 0
        monkeypatch.setattr(cli, "generate_entry", lambda *a: pytest.fail("Identical request was regenerated"))
        assert cli.main(args) == 0
    assert collection.note_count() == len(rows)
    note = collection.get_note(collection.find_notes('"term_source:dormir"')[0])
    assert note["term_source"] == note["term_target"] == "dormir"
    if legacy:
        previous = note.cards()[0]
        previous.reps = 7
        collection.update_card(previous)
        before = collection.models.by_name(cfg.profile.note_type)["tmpls"][0]["qfmt"]
        assert cli.main([*base, "--update-templates", "--dry-run"]) == 0
        assert collection.models.by_name(cfg.profile.note_type)["tmpls"][0]["qfmt"] == before
        assert cli.main([*base, "--update-templates"]) == 0
        assert collection.get_card(previous.id).reps == 7
        assert note.id == collection.get_card(previous.id).nid
        assert 'lang="es"' in collection.get_card(previous.id).question()


@pytest.mark.parametrize("code,pos,gender,forms,verb", [
    ("zh", "名词", "", "", ""), ("th", "คำนาม", "", "", ""), ("vi", "danh từ", "", "", ""),
    ("ja", "名詞", "", "", "過去形"), ("ko", "명사", "", "", "과거형"),
    ("tr", "isim", "", "çoğul", "geçmiş zaman"), ("fi", "substantiivi", "", "genetiivi", "imperfekti"),
    ("ar", "اسم", "مذكر", "الجمع", "المضارع"), ("pl", "rzeczownik", "żeński", "liczba mnoga", "czas przeszły"),
])
def test_authored_templates_compile_in_anki(collection, tmp_path, code, pos, gender, forms, verb):
    def rows(label):
        return [{"key": "form", "label": label, "description": label}] if label else []
    spec = _spec(target_name=code, pos_enum=[pos], register_enum=[], gender_enum=[gender] if gender else [],
                 forms_fields=rows(forms), conjugation_fields=rows(verb))
    path = tmp_path / f"es-{code}.yaml"
    path.write_text(authoring.to_yaml(path.stem, spec, "es", code), encoding="utf-8")
    cfg = config.load(CONFIG, preset=str(path))
    cfg.field_map["term_source"] = "Origen"
    model = collection.models.new("Authored")
    for field in cfg.anki_field_order:
        collection.models.add_field(model, collection.models.new_field(field))
    for card in templates.resolve(cfg):
        template = collection.models.new_template(card["name"])
        template["qfmt"], template["afmt"] = card["front"], card["back"]
        collection.models.add_template(model, template)
    collection.models.add_dict(model)
    note = collection.new_note(collection.models.by_name("Authored"))
    for key, value in notes.build_fields(dict(NOUN, term_source="слово", term_target=pos), cfg, entry_id="test").items():
        note[key] = value
    collection.add_note(note, collection.decks.id("Test"))
    assert "слово" in note.cards()[0].question() and pos in note.cards()[0].answer()


def test_replay_the_five_original_audit_entries(bridge, collection, monkeypatch, write_config):
    path = write_config(anki={"profiles": {"main": {"deck": "Test::{preset}", "note_type": "Test {preset}"}}})
    report = Path(__file__).resolve().parents[1] / "docs" / "auditoria-multilingue.md"
    fence = chr(96) * 3
    rows = json.loads(report.read_text(encoding="utf-8").split("\n" + fence + "json\n", 1)[1].split("\n" + fence, 1)[0])
    for pair in {r["pair"] for r in rows}:
        assert cli.main(["--config", str(path), "--preset", pair, "--init"]) == 0
    for attempt in range(2):
        for row in rows:
            def generate(*args):
                assert attempt == 0
                return row["entry"]
            monkeypatch.setattr(cli, "generate_entry", generate)
            assert cli.main(["--config", str(path), "--preset", row["pair"], row["word"],
                             "-t", row["pinned"], "-c", row["context"], "--no-audio"]) == 0
        targets = {collection.get_note(n)["term_target"] for n in collection.find_notes("")}
        assert targets == {"dormir", "essayer", "goûter", "anrufen", "warten"}
        assert collection.note_count() == 5


@pytest.mark.parametrize("legacy", [False, True])
def test_concurrent_requests_for_one_sense_only_add_once(bridge, collection, monkeypatch, legacy):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier, Lock

    cfg = config.load(CONFIG)
    if legacy:
        bridge.create_deck(cfg.profile.deck)
        bridge.create_model(cfg.profile.note_type, ["term_source", "term_target", "sense_hint"],
                            [{"Name": "Production", "Front": "{{term_source}}", "Back": "{{term_target}}"}])
    assert cli.main(["--config", str(CONFIG), "--init"]) == 0
    gate = Barrier(2, timeout=10)
    lock = Lock()
    call = AnkiConnect.invoke
    def dispatch(self, action, **params):
        with lock:
            return call(self, action, **params)
    def generate(*args):
        gate.wait()
        return dict(NOUN, term_source="probar", term_target="goûter", sense_hint="comida")
    monkeypatch.setattr(AnkiConnect, "invoke", dispatch)
    if legacy:
        bridge.add_note({"deckName": cfg.profile.deck, "modelName": cfg.profile.note_type,
                         "fields": {"term_source": "probar", "term_target": "essayer", "sense_hint": "ropa"},
                         "options": {"allowDuplicate": False}})
    monkeypatch.setattr(cli, "generate_entry", generate)
    args = ["--config", str(CONFIG), "probar", "-t", "goûter", "-c", "comida", "--no-audio"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: cli.main(args), range(2)))
    assert results == [0, 0]
    assert len(collection.find_notes('"term_target:goûter"')) == 1


def test_mixed_scripts_and_literal_html_in_rendered_cards(bridge, collection, monkeypatch, write_config):
    pairs = [
        ("es", "fr", "el piso", "l’étage"), ("es", "de", "la medida", "das Maß"),
        ("es", "pl", "el libro", "książka"), ("en", "sv", "the house", "huset"),
        ("es", "fi", "en la casa", "talossa"), ("es", "tr", "la luz", "ışık"),
        ("es", "ar", "vengo mañana", "آتي غدًا"), ("he", "en", "שלום", "hello"),
        ("en", "fa", "I go", "می\u200cروم"), ("es", "hi", "el libro", "किताब"),
        ("es", "zh-Hans", "el banco", "银行"), ("es", "ja", "el puente", "橋"),
        ("ja", "es", "学校", "la escuela"), ("es", "ko", "la escritura coreana", "한글"),
        ("es", "th", "el idioma", "ภาษา"), ("en", "vi", "the horse", "ngựa"),
        ("es", "sw", "las personas", "watu"), ("en", "ru", "the lock", "замо́к"),
        ("es", "el", "la luz", "φως"), ("en", "bn", "the bridge", "সেতু"),
        ("es", "am", "el café", "ቡና"),
    ]
    for source, target, term, translated in pairs:
        name = f"Render {source}-{target}"
        path = write_config(languages={"source": {"name": source, "code": source},
                                       "target": {"name": target, "code": target}},
                            anki={"profiles": {"main": {"deck": name, "note_type": name}}})
        args = ["--config", str(path)]
        assert cli.main([*args, "--init"]) == 0
        monkeypatch.setattr(cli, "generate_entry", lambda *a: dict(
            NOUN, term_source=term, term_target=translated, construction="x <sujet> & y"))
        assert cli.main([*args, term, "--no-audio"]) == 0
        note = collection.get_note(collection.find_notes(f'"deck:{name}"')[0])
        question, answer = note.cards()[0].question(), note.cards()[0].answer()
        assert term in question and f'lang="{source}" dir="auto"' in question
        assert translated in answer and f'lang="{target}" dir="auto"' in answer
        assert "x &lt;sujet&gt; &amp; y" in answer
