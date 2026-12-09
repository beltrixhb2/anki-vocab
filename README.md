<h1 align="center">anki-vocab</h1>

<p align="center">
  Turn a word and its context into bilingual Anki cards with examples, grammar,<br>
  pronunciation and audio for the language you are learning.
</p>

<p align="center">
  <img src="docs/images/card-back.png" alt="The back of a generated card" width="420">
</p>

```bash
$ anki-vocab maleta --preset es-fr
```

<p align="center">
  <img src="docs/images/terminal.png" alt="Terminal output for a single run" width="720">
</p>

Most vocabulary tools give you a translation. A translation is the easy half. What
actually stops you speaking is the other half: whether *l'étage* is masculine, that
*se souvenir* takes **de** and conjugates with **être**, that *constipé* does not
mean constipated, that *Je doute que...* wants the subjunctive. This tool puts that
on the card, and fills nothing it cannot fill honestly.

---

## Quick start

Three commands. You need Anki with the
[AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on (*Tools → Add-ons →
Get Add-ons*, code `2055492159`, then restart Anki) and an
[OpenAI API key](https://platform.openai.com/api-keys).

```bash
uv tool install anki-vocab     # or: pipx install anki-vocab
anki-vocab --setup             # asks for the key, the pair, the deck
anki-vocab suitcase            # the default pair is English → Spanish
```

Setup lets you choose a pair and creates its deck and note type when Anki is open.
With the suggested names, each new pair gets its own deck and templates. Initialise a
pair once, then add terms to it.

```bash
anki-vocab --list-presets
anki-vocab --preset en-it --init
anki-vocab student -t "lo studente" -c "male university student" --preset en-it
anki-vocab --preset es-zh --init
anki-vocab banco -t 银行 -c "entidad financiera" --preset es-zh --validate
```

## Included language pairs

| Learn from | Available targets |
|---|---|
| English | Spanish (`en-es`), French (`en-fr`), Japanese (`en-ja`), German (`en-de`), Hindi (`en-hi`), Korean (`en-ko`), Italian (`en-it`), Mandarin Chinese (`en-zh`) |
| Spanish | French (`es-fr`), German (`es-de`), Mandarin Chinese (`es-zh`) |

The eight English-source pairs follow the public Duolingo course counts on 9 December
2026. Spanish and French also lead among English-source learners in Loecsen. See the
[research report with both rankings and the reproducible query](reports/Pares%20de%20idiomas%20más%20estudiados.md).

Both Mandarin pairs teach standard spoken Mandarin in simplified characters, with
tone-marked Hanyu Pinyin, traditional forms when they differ and classifiers where
useful. Japanese uses contextual kana, Hindi includes a transcription of the spoken
Devanagari headword, and the Korean preset uses standard South Korean spelling and
Hangul pronunciation. Italian uses contemporary standard Italian. The Spanish preset
uses widely understood forms and honours a region supplied in the context.

A personal preset with the same name takes precedence. Use `--preset builtin:es-zh`
to select the shipped version explicitly. Additional pairs can be [drafted locally](#adding-a-language).

<details>
<summary>Running from a clone instead</summary>

```bash
git clone https://github.com/beltranhidalgo/anki-vocab
cd anki-vocab
uv sync
cp config.example.yaml config.yaml   # a config.yaml in the cwd wins over the user's
cp .env.example .env
uv run anki-vocab --init
```

Every command below then becomes `uv run anki-vocab ...`.
</details>

---

## What ends up on the card

You are shown the term in your own language, with a hint only when it is
ambiguous:

<p align="center">
  <img src="docs/images/card-front.png" alt="The front of a card" width="600">
</p>

And you answer with everything the word actually needs:

<p align="center">
  <img src="docs/images/card-back-full.png" alt="The back of the same card" width="420">
</p>

Each pair defines its own fields. Empty optional sections disappear from the card.

| | |
|---|---|
| **term** + **sense hint** | The word, and a disambiguator on the *front* when the source term is ambiguous — *probar* is `essayer` for clothes, `goûter` for food. Without it the card is unanswerable. |
| **gender** | Stated explicitly. You cannot tell that *l'étage* is masculine from the article. |
| **IPA** + **audio** | IPA or a script-specific reading for the target expression. Recording credits identify the spoken form, speaker and licence, or the synthetic voice. |
| **construction** | What the term governs: `se souvenir de qqch`, `douter que + subjonctif`. The single biggest source of interference from your own language. |
| **definition** + **two examples** | Both examples illustrate the same sense and have translations in the learner’s language. The first example has its own audio when available. |
| **forms** / **conjugation** | Only what cannot be guessed: the auxiliary, the past participle, irregular future and subjunctive stems. Not a paradigm dump. |
| **false friend** | Only when the trap is real. *constipé* is not constipated. |
| **usage note** | Register, when *not* to use it, the mistake your language makes here. |
| **synonyms** / **antonyms** | Left empty when nothing is genuinely close. |
| **literal** | For idioms: *il pleut des cordes* → "llueve cuerdas". |

Three card templates are created, and only **Production** (source → target) generates
cards by default. **Recognition** (target → source) and **Listening** (audio only)
exist in the note type and switch on from your config:

```yaml
cards:
  recognition: true
  listening: true
```

### Tags are a closed vocabulary

The model cannot invent a tag. `tags` is an array whose `enum` lists 36 allowed
values, enforced by the API. Free-form tags produce a long tail of near-unique
labels that group nothing — the deck this was built from had 98 tagged notes and 98
distinct tag strings. A fixed set is what makes `tag:tema::animales` a filter you can
actually study from. Spanish-source pairs use `tema::` and English-source pairs use `topic::`.

---

## How it works

1. Anki checks the exact request in its deck and note type. A pinned translation or context distinguishes senses. Exact repeats can skip the model call.
2. The model generates the entry. Local checks validate required text, the pinned translation, tags and script-specific readings. For a suspect reading or an explanation clearly written in the target language, the tool requests one correction of the affected fields.
3. With `--validate`, inspect the text, edit an individual field, accept it or skip it. `--dry-run` shows the text without contacting Anki or producing audio.
4. Anki checks that it can add the note. For accepted entries, the tool looks for an exact, credited Lingua Libre recording or synthesises the text. Mandarin and Japanese headwords use their contextual reading to guide supported speech models. A content hash distinguishes different clips for the same headword.
5. The tool adds the note with its tags. A listening card requires an actual word clip. The batch exit code is `0` for success, `2` for mixed results and `1` when all terms fail. An interrupt exits with `130`.

Older note types with the source word as their first field can retain multiple senses.
For those types a local SQLite file records accepted requests alongside their Anki note IDs.
New types keep the request identity on the note itself.


---

## Where things live

| | |
|---|---|
| Your config | `~/.config/anki-vocab/config.yaml` |
| Your API key | `~/.config/anki-vocab/.env`, mode `600` |
| Your own presets | `~/.config/anki-vocab/presets/` |
| Archived audio | nowhere by default — Anki keeps its own copy |
| Bundled presets | inside the package, read-only |

A `config.yaml` in the current directory wins over the user one, which is what makes
working from a clone comfortable. `ANKI_VOCAB_HOME` moves the whole lot somewhere
else. On Windows the base is `%APPDATA%`.

Your own presets are searched **before** the bundled ones, so a file named
`es-fr.yaml` in your presets directory replaces the shipped French pair without
touching the installation. Nothing is ever written inside the package, because an
upgrade replaces it.

The API key is read from `OPENAI_API_KEY` first, then a `.env` in the current
directory, then the user one — so a project can override the global key.

## Configuration

Two files. Yours is short.

### `config.yaml` — yours

```yaml
preset: es-fr

anki:
  url: http://localhost:8765
  default_profile: main
  profiles:
    main:
      deck: "Français"
      note_type: "Vocab v2"

cards:
  recognition: false
  listening: false

llm:
  model: gpt-5.6-luna
  strict_schema: true

audio:
  sources: [lingualibre, openai_tts]
  tts_model: gpt-4o-mini-tts
  voice: alloy
  speed: 1.1
  archive_dir: audio_archive
```

A **profile** is one destination: a deck plus a note type, chosen with `--profile`.
Give each its own `preset` and switching language is just `--profile de`:

```yaml
  profiles:
    fr: { deck: "Français", note_type: "Vocab FR", preset: es-fr }
    de: { deck: "Deutsch",  note_type: "Vocab DE", preset: es-de }
```

Anything from the preset can be overridden here. Your file is deep-merged on top of
it, key by key, so you can change one description without copying the rest.

Under `llm`: `strict_schema` (default true), `reasoning_effort` and
`max_output_tokens` are optional. Under `audio`: `instructions` asks the TTS model to
change its delivery, which sounds better than `speed` alone.

### `presets/*.yaml` — the project's

The shared template, field mapping and schema live in `_base.yaml`. The English-source
labels and topic tags live in `_en.yaml`. Presets can inherit multiple files in order,
as in `extends: [es-fr, _en]`.

A `null` removes something inherited, so a language with no gender writes `gender:`
and nothing after it. Card headings are `[[name]]` placeholders filled from `labels`
— Anki's own syntax is `{{field}}`, so braces would collide.

---

## Adding a language

### Let the model draft it

```bash
anki-vocab --new-preset it-pl
```

The model designs the pair: which categories the language has, what morphology
belongs on a card, and what a speaker of *your* language gets wrong in it. It runs at
high reasoning effort, since this one call shapes every future card in that language.
Names can include a script or region, such as `es-zh-Hant`, `en-pt-BR` or `sr-Latn-es`.

```
Wrote ~/.config/anki-vocab/presets/it-pl.yaml
  Italian → Polish
  12 categories, 8 genders, 4 inflected forms, 4 verb forms, 37 tags
```

For Italian → Polish it worked out that Polish masculine splits three ways, that the
genitive singular and nominative plural are the two forms the whole declension
follows from, and that every verb needs its aspect pair — a category Italian does not
have.

**It is a draft.** A competent one, but expect rough edges: a category list that runs
long, two things merged into one field, a convention it forgot to restate. Read it,
then run a dozen terms through `--dry-run` before trusting it. Use `--blank` for an
empty commented skeleton instead.

### Then point your config at it

```yaml
anki:
  default_profile: polaco
  profiles:
    polaco:
      deck: "Polski"
      note_type: "Vocab PL"
      preset: it-pl
```

```bash
anki-vocab --init
anki-vocab "il cane" --dry-run
```

### What a preset actually contains

Worth knowing whether you write it by hand or edit a draft.

| Key | What it does |
|---|---|
| `languages` | Names and codes, interpolated into the prompts. Use the English names. |
| `audio.lingualibre_qid` | Wikidata Q-ID of the target language, for native recordings. French `Q150`, German `Q188`, English `Q1860`, Italian `Q652`, Polish `Q809`, Russian `Q7737`, Japanese `Q5287`. Remove it to always synthesize. |
| `audio.strip_articles` | Leading strings to retry a lookup without: `"le "` finds *livre* for *le livre*. Empty for a language without articles. |
| `labels` | The nine card headings. Those naming target-language content go in the target language; `literal`, `false_friend` and `usage` go in yours. |
| `schema.pos` / `gender` / `register` | Enums, in the target language. These are enforced by the API and cannot come back wrong. |
| `schema.forms` / `conjugation` | What the language inflects. Choose what a learner *cannot* derive, or what the rest of the paradigm follows from — for Polish two cases, not seven. |
| `rendered` | One row per property, in display order. Empty rows vanish, so a noun shows no conjugation table. |
| `prompt.prompt_extra` | What speakers of your language get wrong in this one. The highest-value part of the file. |
| `prompt.source_language_reminder` | One sentence, **written in your language**, naming the three fields that must come back in it. |

That last one matters more than it looks. Three fields — `sense_hint`,
`false_friend`, `usage_note` — explain things *to* you and belong in your language,
not the one you are learning. The reminder is interpolated into their descriptions,
next to the value being generated, which is where it carries weight. Stating the same
rule in English does not reliably work.

---

## Command reference

```
anki-vocab [word] [options]

  word                  Term to add
  -t, --translation     Pin the translation
  -c, --context         Context, to disambiguate
  -f, --file            One term per line: "word | translation | context".
                        Use '-' for stdin

  --config PATH         Configuration file
  -p, --profile NAME    Profile from anki.profiles
  --preset NAME         Language pair, overriding the profile's own
  --list-presets        List available pairs
  --new-preset NAME     Draft a new pair with the model (es-it, it-pl, ...)
  --blank               With --new-preset: an empty skeleton instead
  --effort LEVEL        Reasoning effort for --new-preset (default: high)

  --setup               Interactive first-time setup, then exit
  --init                Create the missing deck and note type, then exit
  --update-templates    Update an existing type’s templates and CSS (combine with --dry-run for a diff)
  --validate            Show each note, optionally edit a field, then confirm
  --dry-run             Generate and print, write nothing
  --no-audio            Skip audio
  --force               Add even if it looks like a duplicate
  -v, --verbose         Detailed tracing
  --log-file PATH       Also write the log to a file
```

---

## Existing decks and review

`--init` creates missing decks and note types. To update the rendering for an existing
type, inspect the diff with `anki-vocab --update-templates --dry-run` and apply it
with `anki-vocab --update-templates`. This updates the templates and styling for the
existing fields. Anki keeps the note IDs, cards and review history. A shared type
affects every deck using it. To store newer fields such as `reading` or `audio_source`
in an older type, add the field in Anki or choose a separate type for the pair.
Deck and note type names in a profile may contain `{preset}`, as in the setup defaults.

For a batch, use one UTF-8 line per entry in the form `word | translation | context`.
A literal pipe is written as `\|`. Interactive confirmation reads from the terminal;
use a named input file with `--validate`.

A saved entry can still contain a wrong sense, translation, pronunciation or explanation.
The automatic language check covers recognisable long passages and leaves short quotations
alone. Use `--validate` to correct a field before adding it. Audio availability and
regional accent depend on the recording or speech model used.

Set `audio.required: true` to leave a term pending when its word audio is unavailable.
The batch reports a failure for that term so you can retry it. An explicit `--no-audio`
still creates text cards.

---

## Project layout

```
config.yaml            your settings
config.example.yaml    a starting point
src/anki_vocab/
  presets/_base.yaml   shared by every language pair
  presets/_en.yaml     English-source labels and tags
  presets/*.yaml       bundled pairs
  cli.py               argument parsing and the per-term pipeline
  config.py            loading, preset inheritance, validation
  schema.py            the schema DSL → JSON Schema
  llm.py               entry generation
  authoring.py         drafting a new preset
  audio.py             Lingua Libre + TTS
  anki.py              AnkiConnect
  notes.py             entry → Anki note
tests/                 offline tests and opt-in Anki integration tests
```

```bash
uv run pytest
```

Continuous integration runs them on Linux, macOS and Windows against Python 3.10
and 3.13. Tagging `v*` publishes to PyPI through trusted publishing, so no token is
stored in the repository.

The offline suite includes recorded responses for each shipped pair. Install the optional
Anki engine to run the template compilation tests. On a Mac with Anki Desktop and
AnkiConnect installed, run the add-on tests on disposable collections using Python 3.13.
The [multilingual audit and verification](docs/auditoria-multilingue.md) includes the
original failures, saved inputs and results after the fixes.

```bash
ANKI_AUDIT_PACKAGES=/Applications/Anki.app/Contents/Resources/app_packages \
ANKI_AUDIT_ADDON="$HOME/Library/Application Support/Anki2/addons21/2055492159" \
uv run --python 3.13 python -m pytest -q tests/test_anki_integration.py
```

---

## Credits

Pronunciations from [Lingua Libre](https://lingualibre.org/), a Wikimedia project
recording native speakers, via Wikimedia Commons. Generation uses the
[OpenAI API](https://platform.openai.com/). Cards land in
[Anki](https://apps.ankiweb.net/) through
[AnkiConnect](https://ankiweb.net/shared/info/2055492159).

## Licence

MIT.
