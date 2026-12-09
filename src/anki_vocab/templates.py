"""Resolve language labels and field mappings before sending templates to Anki."""

from __future__ import annotations

import html
import re

from .config import Config, ConfigError, apply_labels


def _fields(text: str, aliases: dict[str, str], names: set[str]) -> str:
    parts = []
    start = 0
    active = True
    sections = []
    for match in re.finditer(r'{{([^{}]+)}}', text):
        if active:
            parts.append(text[start:match.start()])
        start = match.end()
        token = match[1].strip()
        if not token:
            raise ConfigError('Empty Anki template field.')
        marker = token[0] if token[0] in '#^/' else ''
        expression = token[len(marker):]
        prefix, separator, field = expression.rpartition(':')
        name = aliases.get(field, field)
        present = name in names or bool(re.fullmatch(r'c\d+|Card\d+', name))
        if marker == '/':
            if not sections or sections[-1][0] != field:
                raise ConfigError(f'Unmatched closing section in card template: {field}')
            _, active, retained = sections.pop()
            if not retained:
                continue
        elif marker:
            sections.append((field, active, present))
            if not present:
                active = active and marker == '^'
                continue
        if active and not present and not marker:
            raise ConfigError(f"Unknown card field '{field}'. Map it or put optional content inside a field conditional.")
        if active:
            parts.append('{{' + marker + prefix + separator + name + '}}')
    if sections:
        raise ConfigError(f'Unclosed section in card template: {sections[-1][0]}')
    if active:
        parts.append(text[start:])
    return ''.join(parts)


def resolve(cfg: Config, model_fields: list[str] | None = None) -> list[dict[str, str]]:
    physical = set(cfg.anki_field_order if model_fields is None else model_fields)
    names = physical | {'FrontSide', 'Tags', 'Type', 'Deck', 'Subdeck', 'Card', 'CardFlag'}
    aliases = {**cfg.field_map, **{'_card_' + k: v for k, v in cfg.card_gates.items()}}
    labels = {key: html.escape(str(value)) for key, value in cfg.labels.items()}
    for key in ('source_code', 'target_code'):
        labels[key] = html.escape(cfg.lang_vars[key], quote=True)
    labels['reading_code'] = html.escape(cfg.languages['target'].get('reading_code', cfg.lang_vars['target_code']), quote=True)
    cards = []
    for card in cfg.note_type_cfg.get('cards', []):
        rendered = {'name': apply_labels(card['name'], cfg.labels)}
        for side in ('front', 'back'):
            raw = card[side].replace('[[details]]', cfg.note_type_cfg.get('details', ''))
            rendered[side] = _fields(apply_labels(raw, labels), aliases, names)
            if unresolved := re.search(r'\[\[([\w.-]+)\]\]', rendered[side]):
                raise ConfigError(f"Missing card label '{unresolved[1]}' in {card['name']}.")
        cards.append(rendered)
    return cards
