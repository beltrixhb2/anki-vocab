"""Literal note identity within an Anki destination."""

from __future__ import annotations

import hashlib
import html
import json
import sqlite3
import unicodedata
from contextlib import contextmanager

from . import paths
from .anki import AnkiConnect, AnkiError
from .config import Config


def normalized(value: str) -> str:
    return unicodedata.normalize('NFC', value).strip()


def lexical_form(cfg: Config, role: str, text: str) -> str:
    value = normalized(text)
    if cfg.languages[role].get("code", "").split("-")[0] in {"en", "fr", "it"}:
        return value.replace("’", "'")
    return value


def request_id(cfg: Config, word: str, translation: str | None, context: str | None) -> str:
    pair = cfg.lang_vars
    values = (pair['source_code'] or pair['source_name'], pair['target_code'] or pair['target_name'],
              cfg.languages['source'].get('variety', ''), cfg.languages['target'].get('variety', ''),
              lexical_form(cfg, 'source', word), lexical_form(cfg, 'target', translation or ''), context or '')
    payload = json.dumps([normalized(v) for v in values], ensure_ascii=False).encode()
    return hashlib.sha256(payload).hexdigest()


def literal(value: str) -> str:
    return ''.join('\\' + char if char in '\\*"_' else char for char in value)


def scoped(cfg: Config, condition: str) -> str:
    deck = literal(cfg.profile.deck)
    model = literal(cfg.profile.note_type)
    return f'"deck:{deck}" -"deck:{deck}::*" "note:{model}" {condition}'


def field_query(field: str, value: str) -> str:
    return f'"{literal(field)}:{literal(html.escape(normalized(value), quote=False))}"'


def match(
    anki: AnkiConnect, cfg: Config, source: str, target: str | None, context: str | None,
    hint: str | None = None, source_field: str | None = None,
) -> tuple[bool, bool]:
    source_field = source_field or cfg.field_map.get('term_source')
    target_field = cfg.field_map.get('term_target')
    if not source_field or not target_field:
        return False, False
    ids = anki.find_notes(scoped(cfg, field_query(source_field, source)))
    if not ids:
        return False, False
    collision = False
    for note in anki.notes_info(ids):
        if note.get('modelName') != cfg.profile.note_type:
            continue
        fields = {k: normalized(html.unescape(v['value'])) for k, v in note['fields'].items()}
        collision = True
        if fields.get(source_field) != normalized(source):
            continue
        if target:
            saved_target = fields.get(target_field)
            if not saved_target:
                raise AnkiError(f"An existing note for {source!r} has no target term to compare. "
                                "Review it in Anki or use --force.")
            if lexical_form(cfg, "target", target) != lexical_form(cfg, "target", saved_target):
                continue
        saved_context = fields.get(cfg.field_map.get('input_context'))
        if context and saved_context and normalized(context) != saved_context:
            continue
        if context and not saved_context:
            saved_hint = fields.get(cfg.field_map.get('sense_hint'))
            if not hint or not saved_hint or normalized(hint) != saved_hint:
                continue
        return True, True
    return False, collision


@contextmanager
def legacy_receipts(for_write: bool):
    path = paths.data_dir() / 'note-receipts.sqlite3'
    if not for_write and not path.is_file():
        yield None
        return
    connection = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, timeout=30)
        connection.execute("CREATE TABLE IF NOT EXISTS notes ("
                           "destination TEXT, request TEXT, note_id INTEGER, "
                           "PRIMARY KEY (destination, request))")
        if for_write:
            connection.execute('BEGIN IMMEDIATE')
        yield connection
        connection.commit()
    except sqlite3.Error as exc:
        raise AnkiError(f'Could not access note receipts at {path}: {exc}') from exc
    finally:
        if connection is not None:
            connection.close()


def destination(anki: AnkiConnect, cfg: Config) -> str:
    return json.dumps([anki.url, cfg.profile.deck, cfg.profile.note_type])


def recorded(db, anki: AnkiConnect, cfg: Config, key: str) -> bool:
    if db is None:
        return False
    row = db.execute('SELECT note_id FROM notes WHERE destination=? AND request=?',
                     (destination(anki, cfg), key)).fetchone()
    return bool(row and anki.find_notes(scoped(cfg, f'nid:{row[0]}')))


def remember(db, anki: AnkiConnect, cfg: Config, key: str, note_id: int) -> None:
    db.execute('INSERT OR REPLACE INTO notes VALUES (?, ?, ?)',
               (destination(anki, cfg), key, note_id))
