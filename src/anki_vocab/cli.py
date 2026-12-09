"""Command line interface."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import html
import logging
import re
import sys
import tempfile
from collections import Counter
from contextlib import nullcontext
from dataclasses import dataclass
from pathlib import Path

import openai
from dotenv import load_dotenv

from . import audio as audio_mod
from . import authoring
from . import config as config_mod
from . import llm as llm_mod
from . import notes as notes_mod
from . import identity, paths, templates
from . import wizard
from .anki import AnkiConnect, AnkiError
from .config import Config, ConfigError
from .llm import GenerationError, generate_entry

log = logging.getLogger("anki_vocab")


@dataclass
class Term:
    """One entry to process."""

    word: str
    translation: str | None = None
    context: str | None = None


# --- Input -----------------------------------------------------------------


def parse_terms(args: argparse.Namespace) -> list[Term]:
    """A single term, a file, or stdin.

    Line format: `word | translation | context`. Blanks and `#` are skipped.
    """
    if args.word is not None:
        if args.file or not args.word.strip():
            raise ConfigError("Supply one nonempty word or a file.")
        return [Term(args.word.strip(), args.translation, args.context)]

    if args.translation or args.context:
        raise ConfigError("For batch input, put the translation and context on each line.")
    from_stdin = args.file == "-" or (not args.file and not sys.stdin.isatty())
    if not from_stdin and not args.file:
        return []
    if from_stdin and args.validate and not args.dry_run:
        raise ConfigError("--validate needs stdin for confirmation. Put the terms in a file and use -f FILE.")

    source = sys.stdin if from_stdin else open(args.file, encoding="utf-8-sig")
    try:
        terms = []
        for number, line in enumerate(source, 1):
            line = (line.removeprefix("\ufeff") if number == 1 else line).strip()
            if not line or line.startswith("#"):
                continue
            parts = [part.replace(r"\|", "|").strip() or None
                     for part in re.split(r"(?<!\\)\|", line)]
            if len(parts) > 3 or not parts[0]:
                raise ConfigError(f"Line {number}: expected word | translation | context. Use \\| for a literal pipe.")
            parts.extend([None] * (3 - len(parts)))
            terms.append(Term(*parts))
        return terms
    finally:
        if not from_stdin:
            source.close()


# --- Anki setup ------------------------------------------------------------


def _check_pair(cfg: Config, current: dict) -> None:
    expected = cfg.lang_vars["source_code"] + "/" + cfg.lang_vars["target_code"]
    markers = {html.unescape(pair) for card in current.values()
               for pair in re.findall(r'data-anki-vocab-pair="([^"]*)"', card["Front"])}
    if markers:
        if other := sorted(markers - {expected}):
            raise AnkiError(
                f"Note type '{cfg.profile.note_type}' uses {', '.join(other)}, but the preset uses "
                f"{expected}. Choose a separate note type for this pair."
            )
        return
    legacy = current.get("Production", {}).get("Back", "")
    if 'class="term fr"' in legacy and 'class="titre"' in legacy:
        for field, label in (("definition", "definition"), ("usage_note", "usage"), ("literal", "literal")):
            pattern = (r'<div class="titre">([^<{]+)</div>\s*<div class="contenu">\s*{{'
                       + re.escape(field) + r'}}')
            heading = re.search(pattern, legacy)
            if heading and cfg.labels.get(label) and html.unescape(heading[1]) != cfg.labels[label]:
                log.warning("Legacy note type '%s' uses the heading '%s' and has no language-pair "
                            "marker. Check the pair and preview changes with --update-templates --dry-run.",
                            cfg.profile.note_type, html.unescape(heading[1]))
                return


def ensure_deck_and_model(anki: AnkiConnect, cfg: Config, create: bool) -> list[str]:
    """Check, and optionally create, the deck and the note type."""
    profile = cfg.profile
    exists = profile.note_type in anki.model_names()
    if exists:
        current = anki.invoke("modelTemplates", modelName=profile.note_type)
        _check_pair(cfg, current)
    elif not create:
        raise AnkiError(f"Note type '{profile.note_type}' does not exist in Anki. Run --init.")
    if profile.deck not in anki.deck_names():
        if not create:
            raise AnkiError(f"Deck '{profile.deck}' does not exist in Anki. Run --init.")
        anki.create_deck(profile.deck)

    if not exists:
        fields = cfg.anki_field_order
        cards = [{"Name": card["name"], "Front": card["front"], "Back": card["back"]}
                 for card in templates.resolve(cfg)]
        if not cards:
            front = cfg.field_map.get("term_source", fields[0])
            cards = [{"Name": "Card 1", "Front": "{{" + front + "}}",
                      "Back": "{{FrontSide}}<hr id=answer>" + "".join(
                          "{{" + f + "}}<br>" for f in fields
                          if f not in {front, cfg.field_map.get("entry_id")})}]
        anki.create_model(profile.note_type, fields, cards, cfg.note_type_cfg.get("css", ""))

    fields = anki.model_field_names(profile.note_type)
    check_field_mapping(cfg, fields)
    return fields


def update_templates(anki: AnkiConnect, cfg: Config, preview: bool) -> None:
    name = cfg.profile.note_type
    fields = anki.model_field_names(name)
    current = anki.invoke("modelTemplates", modelName=name)
    _check_pair(cfg, current)
    wanted = {c["name"]: {"Front": c["front"], "Back": c["back"]}
              for c in templates.resolve(cfg, fields)}
    if not wanted or set(current) != set(wanted):
        raise AnkiError("The names of the existing card templates differ from the preset. Review them in Anki before updating.")
    css = cfg.note_type_cfg.get("css", "")
    old_css = anki.invoke("modelStyling", modelName=name)["css"]
    changes = [(f"{card}/{side}", current[card][side], value)
               for card, sides in wanted.items() for side, value in sides.items()]
    for label, before, after in [*changes, ("CSS", old_css, css)]:
        if before != after:
            print("\n".join(difflib.unified_diff(before.splitlines(), after.splitlines(),
                                                  "Anki/" + label, "Preset/" + label, lineterm="")))
    if not preview:
        if current != wanted:
            anki.invoke("updateModelTemplates", model={"name": name, "templates": wanted})
        if css != old_css:
            anki.invoke("updateModelStyling", model={"name": name, "css": css})


def check_field_mapping(cfg: Config, model_fields: list[str]) -> None:
    """Reconcile the config against the real note type, before any AI call.

    Extra and missing fields are survivable. A renamed first field is not:
    Anki identifies a note by it and would reject every note as empty.
    """
    if not model_fields:
        raise AnkiError(f"Note type '{cfg.profile.note_type}' has no fields.")
    mapped = cfg.anki_field_order
    mapped_set = set(mapped)
    present = set(model_fields)

    if missing := [f for f in mapped if f not in present]:
        log.warning(
            "Note type '%s' has no field named %s — that data will not reach "
            "your cards. Rename them in field_map (in your config.yaml) if your "
            "note type calls them something else.",
            cfg.profile.note_type, ", ".join(f"'{f}'" for f in missing),
        )

    if unfilled := [f for f in model_fields if f not in mapped_set]:
        log.debug("Fields left empty (nothing in the config maps to them): %s",
                  ", ".join(unfilled))

    if model_fields[0] not in mapped_set:
        raise AnkiError(
            f"The first field of note type '{cfg.profile.note_type}' is "
            f"'{model_fields[0]}', and nothing in field_map writes to it. Anki "
            "identifies a note by its first field, so every note would be "
            "rejected as empty. Add a mapping for it to your config.yaml, e.g.\n"
            f"    field_map:\n      <schema path>: {model_fields[0]}"
        )

# --- Processing ------------------------------------------------------------


def _known_request(anki: AnkiConnect, cfg: Config, term: Term, key: str,
                   model_fields: list[str]) -> bool:
    check = cfg.anki.get("duplicate_check", {})
    if not check.get("enabled", True):
        return False
    id_field = cfg.field_map.get("entry_id")
    if id_field in model_fields:
        if anki.find_notes(identity.scoped(cfg, identity.field_query(id_field, key))):
            return True
        if model_fields[0] == id_field:
            return False
    with identity.legacy_receipts(for_write=False) as db:
        if identity.recorded(db, anki, cfg, key):
            return True
    if id_field in model_fields or not term.translation or not term.context:
        return False
    field = check.get("field")
    field = cfg.field_map.get(field, field)
    if field not in model_fields:
        return False
    return identity.match(anki, cfg, term.word, term.translation, term.context, source_field=field)[0]


def fetch_audio(entry: dict, cfg: Config, audio_cfg: dict, fallback: str,
                media_dir: Path, anki: AnkiConnect, client: openai.OpenAI) -> tuple[str | None, str]:
    text = notes_mod.audio_text(entry, cfg, fallback, audio_cfg.get("text_field", ""))
    if not text or not audio_cfg.get("sources"):
        return None, ""
    basename = notes_mod.audio_basename(entry, cfg, fallback or text, audio_cfg.get("filename_template", ""))
    options = dict(audio_cfg, language=cfg.lang_vars["target_name"], language_code=cfg.lang_vars["target_code"])
    reading = entry.get(audio_cfg.get("reading_field", ""))
    if reading:
        options["reading_hint"] = f'{entry.get("term_target", "")} is pronounced {reading}'
    metadata = {}
    media_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=media_dir, prefix=".clip-") as staging:
        local = audio_mod.fetch(text, Path(staging) / basename, audio_cfg=options, client=client, metadata=metadata)
        if local is None or not local.is_file() or not local.stat().st_size:
            log.warning("No audio for '%s'.", text)
            return None, ""
        digest = hashlib.sha256(local.read_bytes()).hexdigest()[:32]
        final = media_dir / f"{basename}_{digest}{local.suffix}"
        local.replace(final)
        return anki.store_media_file(final), metadata.get("credit", "")


def _review(term: Term, cfg: Config, entry: dict, field_values, dry_run: bool) -> bool:
    while True:
        print(f"\n--- Preview: {term.word} ---")
        for name, value in field_values().items():
            if value and name != cfg.field_map.get("entry_id"):
                print(f"  {name}: {value}")
        print(f"  tags: {', '.join(notes_mod.normalize_tags(entry.get(cfg.raw.get('tags_from', 'tags'))))}")
        if dry_run:
            return False
        choice = input("Add this note to Anki? [y/n/e to edit]: ").strip().lower()
        if choice in ("n", "no", ""):
            return False
        if choice in ("y", "yes"):
            return True
        if choice in ("e", "edit"):
            editable = [key for key, spec in cfg.json_schema()["properties"].items() if spec["type"] == "string"]
            print("Editable fields: " + ", ".join(editable))
            field = input("Field: ").strip()
            if field not in editable:
                continue
            value = input("Replacement: ").strip()
            changed = dict(entry, **{field: value or None})
            try:
                llm_mod.validate_entry(changed, cfg, term.translation)
            except GenerationError as exc:
                print(exc)
            else:
                entry.update(changed)


def _admissible(anki: AnkiConnect, cfg: Config, note: dict, term: Term, entry: dict,
                model_fields: list[str], force: bool) -> bool:
    first = model_fields[0]
    if not note["fields"].get(first, "").strip():
        raise AnkiError(f"The first field '{first}' is empty.")
    allow = force
    if not force:
        duplicate, collision = identity.match(anki, cfg, entry.get("term_source", term.word),
                                              entry.get("term_target"), term.context, entry.get("sense_hint"))
        if duplicate:
            return False
        allow = collision and first == cfg.field_map.get("term_source")
    note["options"]["allowDuplicate"] = allow
    ok, reason = anki.can_add_note(note)
    if not ok:
        if not allow and reason and "duplicate" in reason.lower():
            return False
        raise AnkiError(reason or "Anki rejected the note without an explanation.")
    return True


def process_term(term: Term, cfg: Config, anki: AnkiConnect | None, client: openai.OpenAI,
                 model_fields: list[str] | None, media_dir: Path, args: argparse.Namespace) -> str:
    log.info("--- %s ---", term.word)
    key = identity.request_id(cfg, term.word, term.translation, term.context)
    if anki and not args.force and _known_request(anki, cfg, term, key, model_fields):
        return "duplicate"

    entry = generate_entry(client, cfg, term.word, term.translation, term.context)
    allowed = set(model_fields) if model_fields else None

    def fields(**media):
        return notes_mod.build_fields(entry, cfg, input_word=term.word, context=term.context or "",
                                      entry_id=key, allowed=allowed, **media)

    if args.validate or args.dry_run:
        if not _review(term, cfg, entry, fields, args.dry_run):
            return "previewed" if args.dry_run else "cancelled"

    # Built without audio first, so a duplicate costs no download.
    note = notes_mod.build_note(fields(), entry, cfg.profile, cfg)
    if not _admissible(anki, cfg, note, term, entry, model_fields, args.force):
        return "duplicate"
    if not args.no_audio:
        credits = []
        media = {}
        for role, name, options, fallback in (
            ("audio", "audio_filename", cfg.audio, term.word),
            ("example_audio", "example_audio_filename", dict(cfg.audio, **cfg.audio.get("example", {})), ""),
        ):
            if role == "example_audio" and not cfg.audio.get("example"):
                continue
            if cfg.field_map.get(role) not in model_fields:
                if role == "audio" and cfg.audio.get("required"):
                    raise AnkiError("This profile requires word audio, but its note type has no mapped audio field.")
                continue
            media[name], credit = fetch_audio(entry, cfg, options, fallback, media_dir, anki, client)
            if role == "audio" and not media[name] and cfg.audio.get("required"):
                raise AnkiError("Word audio is required by this profile. Retry when a recording is available.")
            if credit and credit not in credits:
                credits.append(credit)
        note["fields"] = fields(audio_credit=" · ".join(credits), **media)

    legacy = model_fields[0] != cfg.field_map.get("entry_id")
    with identity.legacy_receipts(for_write=True) if legacy else nullcontext() as db:
        if legacy and not args.force:
            if identity.recorded(db, anki, cfg, key) or not _admissible(anki, cfg, note, term, entry, model_fields, False):
                return "duplicate"
        try:
            note_id = anki.add_note(note)
        except AnkiError as exc:
            if not args.force and "duplicate" in str(exc).lower():
                return "duplicate"
            raise
        if legacy:
            identity.remember(db, anki, cfg, key, note_id)
    log.info("Note added (id %s).", note_id)
    return "added"


# --- main ------------------------------------------------------------------


def new_preset(args: argparse.Namespace) -> int:
    """The --new-preset command."""
    if args.blank:
        print(f"Wrote {authoring.create_blank(args.new_preset)}")
        return 0

    try:
        client = openai.OpenAI()
    except openai.OpenAIError as exc:
        raise ConfigError(
            f"{exc} Set OPENAI_API_KEY, or use --blank to write an empty skeleton."
        ) from exc

    # Drafting a preset happens before there is a config to read.
    try:
        config_path = config_mod.find_config(args.config)
    except ConfigError:
        if args.config or args.profile:
            raise
        config_path = None
    model = llm_mod.DEFAULT_MODEL
    if config_path:
        model = config_mod.draft_model(config_path, args.profile, args.new_preset, model)

    path, spec = authoring.create_drafted(
        args.new_preset, client, model, args.effort or authoring.DEFAULT_EFFORT, config_path, args.profile
    )

    print(f"Wrote {path}")
    print(f"  {spec['source_name']} → {spec['target_name']}")
    print(f"  {len(spec['pos_enum'])} categories, {len(spec['gender_enum'])} genders, "
          f"{len(spec['forms_fields'])} inflected forms, "
          f"{len(spec['conjugation_fields'])} verb forms, {len(spec['tags'])} tags")
    print("\nIt is a draft. Check it with a dozen terms before trusting it:")
    print(f'  anki-vocab "<a noun>" --preset {args.new_preset} --dry-run --no-audio')
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anki-vocab",
        description=(
            "Generate bilingual vocabulary entries with AI and add them to Anki. "
            "Language, deck and fields are defined in config.yaml."
        ),
    )
    parser.add_argument("word", nargs="?", help="Term to add.")
    parser.add_argument("-t", "--translation", help="Translation, if you want to pin it.")
    parser.add_argument("-c", "--context", help="Context used to disambiguate.")
    parser.add_argument(
        "-f", "--file",
        help="File with one term per line ('word | translation | context'). "
             "Use '-' to read from stdin.",
    )
    parser.add_argument("--config", help="Path to your YAML configuration file.")
    parser.add_argument("-p", "--profile", help="Profile from anki.profiles to use.")
    parser.add_argument(
        "--preset",
        help="Language-pair preset to use, overriding the 'preset' key in the config.",
    )
    parser.add_argument(
        "--list-presets", action="store_true",
        help="List the language-pair presets shipped with the package and exit.",
    )
    parser.add_argument(
        "--new-preset", metavar="NAME",
        help="Draft a preset for a language pair with the model "
             "(e.g. --new-preset it-pl) and exit.",
    )
    parser.add_argument(
        "--blank", action="store_true",
        help="With --new-preset: write an empty commented skeleton instead of "
             "asking the model to draft it.",
    )
    parser.add_argument(
        "--effort", default=None,
        help="Reasoning effort for --new-preset (low/medium/high/xhigh). "
             "Defaults to high: it is one call that shapes every future card.",
    )
    parser.add_argument(
        "--setup", action="store_true",
        help="Interactive first-time setup: API key, language pair, deck. Then exit.",
    )
    parser.add_argument(
        "--init", action="store_true",
        help="Create the missing deck and note type in Anki, then exit.",
    )
    parser.add_argument("--update-templates", action="store_true",
                        help="Update existing card templates and CSS. Add --dry-run to inspect the diff.")
    parser.add_argument(
        "--validate", action="store_true",
        help="Show the note and ask for confirmation before adding it.",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Generate and show the note without writing anything to Anki.",
    )
    parser.add_argument("--no-audio", action="store_true", help="Do not look up or generate audio.")
    parser.add_argument("--force", action="store_true", help="Add even if it looks like a duplicate.")
    parser.add_argument("-v", "--verbose", action="store_true", help="Detailed tracing.")
    parser.add_argument("--log-file", help="Also write the log to this file.")
    return parser


def setup_logging(verbose: bool, log_file: str | None) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stderr)]
    if log_file:
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(levelname)s: %(message)s" if not verbose else "%(levelname)s [%(name)s] %(message)s",
        handlers=handlers,
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging(args.verbose, args.log_file)
    # The environment wins, then a .env beside the project, then the user's.
    load_dotenv(Path.cwd() / ".env")
    load_dotenv(paths.env_file())

    if args.setup:
        if not wizard.is_interactive():
            log.error("--setup needs a terminal to ask questions.")
            return 1
        try:
            return wizard.run()
        except ConfigError as exc:
            log.error("%s", exc)
            return 1

    if args.list_presets:
        for name in config_mod.available_presets():
            print(name)
        return 0

    if args.new_preset:
        try:
            return new_preset(args)
        except (ConfigError, GenerationError, OSError) as exc:
            log.error("%s", exc)
            return 1

    try:
        cfg = config_mod.load(args.config, args.profile, args.preset)
        log.debug(
            "Configuration: %s (preset %s, profile '%s')",
            cfg.path, cfg.preset_path or "none", cfg.profile.name,
        )

        if args.update_templates:
            if args.init or args.word or args.file:
                raise ConfigError("--update-templates is a separate command.")
            anki = AnkiConnect(cfg.anki.get("url", "http://localhost:8765"), timeout=cfg.anki.get("timeout", 15))
            update_templates(anki, cfg, args.dry_run)
            return 0
        if args.init and args.dry_run:
            raise ConfigError("Use --init to create the deck and note type, or --dry-run to preview an entry.")
        terms = [] if args.init else parse_terms(args)
        if not args.init and not terms:
            raise ConfigError("Nothing to process. Pass a word or use --file.")
        anki = None if args.dry_run else AnkiConnect(
            cfg.anki.get("url", "http://localhost:8765"), timeout=cfg.anki.get("timeout", 15))
        model_fields = ensure_deck_and_model(anki, cfg, create=args.init) if anki else None
        if args.init:
            log.info("Ready: deck '%s' and note type '%s'.", cfg.profile.deck, cfg.profile.note_type)
            return 0

        try:
            client = openai.OpenAI()
        except openai.OpenAIError as exc:
            log.error("%s Set OPENAI_API_KEY in the environment or in a .env file.", exc)
            return 1

        # Anki keeps its own copy, so a temp dir is enough unless archiving.
        archive = cfg.audio.get("archive_dir")
        need_temp = not (archive or args.no_audio or args.dry_run)
        with tempfile.TemporaryDirectory(prefix="anki-vocab-") if need_temp else nullcontext() as tmp:
            media_dir = Path(archive or tmp).expanduser() if archive or tmp else None
            counts = Counter()
            for term in terms:
                try:
                    status = process_term(term, cfg, anki, client, model_fields, media_dir, args)
                    counts[status] += 1
                    if status in ("duplicate", "cancelled"):
                        log.info("%s: %s", term.word, status)
                except (GenerationError, AnkiError, OSError) as exc:
                    log.error("'%s': %s", term.word, exc)
                    counts["failed"] += 1

        if len(terms) > 1:
            log.info("Summary: %s (%d terms).", ", ".join(f"{n} {s}" for s, n in counts.items()), len(terms))
        if counts["failed"]:
            return 1 if counts["failed"] == len(terms) else 2
        return 0

    except EOFError:
        log.error("Confirmation input ended; processing stopped.")
        return 1
    except (ConfigError, AnkiError, OSError, UnicodeError) as exc:
        log.error("%s", exc)
        return 1
    except KeyboardInterrupt:
        print()
        log.info("Interrupted.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
