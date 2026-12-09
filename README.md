# anki-vocab

Create bilingual vocabulary cards in Anki Desktop from a word and its context. For example, English *bank* can become Spanish *el banco* for a financial institution or *la orilla* for the edge of a river. Each sense can have its own card, examples and audio. You can review and edit an entry before adding it.

## Quick start

1. Open Anki Desktop and install AnkiConnect from **Tools → Add-ons → Get Add-ons** using code `2055492159`. Restart Anki and leave it open. [Anki Desktop](https://apps.ankiweb.net/) · [AnkiConnect](https://ankiweb.net/shared/info/2055492159)
2. Install the command-line tool with `uv tool install anki-vocab` or `pipx install anki-vocab`. Anki-vocab supports Python 3.10 and later. You can also install the wheel from the GitHub release with `uv tool install ./anki_vocab-0.2.0-py3-none-any.whl` after downloading it. [Install uv](https://docs.astral.sh/uv/getting-started/installation/) · [Release downloads](https://github.com/beltrixhb2/anki-vocab/releases)
3. Run the setup in a terminal. It asks for your OpenAI API key, language pair and destination, then creates the deck and note type in Anki. Generating entries uses your OpenAI API account. [Get an API key](https://platform.openai.com/api-keys)

```bash
anki-vocab --setup
```

With the default **English → Spanish** pair, try your first word. The preview lets you accept the entry, edit a field or skip it. The tool fetches audio after you accept.

```bash
anki-vocab bank -t "el banco" -c "a financial institution" --validate
```

To explore the available pairs, run `anki-vocab --list-presets`. To preview a generated entry without opening Anki, use `--dry-run`. This still calls the text-generation API.

The terminal shows the generation, audio lookup and resulting Anki note ID. [Example run for *maleta* with Spanish → French selected](https://raw.githubusercontent.com/beltrixhb2/anki-vocab/5226bb16ddabd10f70d484e4f7f805bd5e986c89/docs/images/terminal.png)

## Included language pairs

| Learn from | Available targets |
|---|---|
| English | Spanish (`en-es`), French (`en-fr`), Japanese (`en-ja`), German (`en-de`), Hindi (`en-hi`), Korean (`en-ko`), Italian (`en-it`), Mandarin Chinese (`en-zh`) |
| Spanish | French (`es-fr`), German (`es-de`), Mandarin Chinese (`es-zh`) |

The Mandarin presets use simplified characters and tone-marked pinyin. Japanese uses contextual kana, Hindi includes a transcription, and Korean includes a pronunciation in hangul. The Italian preset uses contemporary standard Italian. The Spanish preset uses widely understood forms and can take a region from your context. [Research behind the choice of pairs](https://github.com/beltrixhb2/anki-vocab/blob/dfc6bd03494607b33c0a95919c232218b0aec461/reports/Pares%20de%20idiomas%20m%C3%A1s%20estudiados.md)

To add a pair, initialise it once. The default deck and note type names include the pair so its templates stay together. These examples pin a translation and supply the intended sense.

```bash
anki-vocab --preset en-it --init
anki-vocab student -t "lo studente" -c "male university student" --preset en-it --validate

anki-vocab --preset es-zh --init
anki-vocab banco -t 银行 -c "entidad financiera" --preset es-zh --validate
```

## What ends up on the card

In this reviewed Spanish → French example, the front asks for *el embarazo*. The answer gives *la grossesse*, its pronunciation and gender, example sentences in both languages and a usage note in Spanish. The preview shows the bundled production template in text-only mode.

<p><img src="https://raw.githubusercontent.com/beltrixhb2/anki-vocab/5226bb16ddabd10f70d484e4f7f805bd5e986c89/docs/images/card-back.png" alt="Answer for el embarazo. La grossesse is feminine and pronounced /la ɡʁo.sɛs/. A Spanish usage note explains elle est enceinte." width="520"></p>

For another example, compare the prompt for *la maleta* with the answer *la valise*. [Front of the card](https://raw.githubusercontent.com/beltrixhb2/anki-vocab/5226bb16ddabd10f70d484e4f7f805bd5e986c89/docs/images/card-front.png) · [Answer to the same card](https://raw.githubusercontent.com/beltrixhb2/anki-vocab/5226bb16ddabd10f70d484e4f7f805bd5e986c89/docs/images/card-back-full.png)

| Field | What you study |
|---|---|
| Headword and sense hint | The term you want to recall and a clue when it has several meanings. |
| Pronunciation and audio | IPA or a script-specific reading, with a recording or synthetic pronunciation when available. |
| Grammar and construction | Gender, selected forms and patterns such as French *se souvenir de quelque chose*. |
| Definition and examples | The meaning in the target language and examples with translations into your language. |
| Usage and false friends | Notes in your language. For example, French *actuellement* usually means *currently*. |
| Related words and literal meanings | Useful synonyms, antonyms or the literal reading of an idiom when they apply. |

New decks generate **Production** cards (source → target) by default. You can also enable **Recognition** (target → source) and **Listening** (a word recording as the prompt). A listening card requires an actual recording. Enable either option during setup or in your configuration.

```yaml
cards:
  recognition: true
  listening: true
```

Topic tags come from the preset. English-source pairs use `topic::` and Spanish-source pairs use `tema::`. For example, searching Anki for `tag:tema::animales` brings together vocabulary about animals.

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

| Item | Default location |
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

Your configuration selects a preset and overrides the settings you want to customise.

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

A **profile** selects a deck and a note type. Give each profile its own `preset` to switch languages with `--profile de`.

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

| Key | What it does |
|---|---|
| `languages` | Names and codes, interpolated into the prompts. Use the English names. |
| `audio.lingualibre_qid` | Wikidata Q-ID of the target language, for native recordings. French `Q150`, German `Q188`, English `Q1860`, Italian `Q652`, Polish `Q809`, Russian `Q7737`, Japanese `Q5287`. Remove it to always synthesize. |
| `audio.strip_articles` | Leading strings to retry a lookup without: `"le "` finds *livre* for *le livre*. Empty for a language without articles. |
| `labels` | The nine card headings. Those naming target-language content go in the target language; `literal`, `false_friend` and `usage` go in yours. |
| `schema.pos` / `gender` / `register` | Enums, in the target language. The schema limits the choices. Review that the selected category fits the word. |
| `schema.forms` / `conjugation` | What the language inflects. Choose what a learner *cannot* derive, or what the rest of the paradigm follows from — for Polish two cases, not seven. |
| `rendered` | One row per property, in display order. Empty rows vanish, so a noun shows no conjugation table. |
| `prompt.prompt_extra` | What speakers of your language get wrong in this one. Include the constructions and false friends learners should watch for. |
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

## Running from source

```bash
git clone https://github.com/beltrixhb2/anki-vocab.git
cd anki-vocab
uv sync --locked
uv run anki-vocab --setup
uv run anki-vocab --list-presets
```

For project-specific settings, copy `config.example.yaml` to `config.yaml` and set `OPENAI_API_KEY` in your environment or a local `.env` file. A configuration in the current directory takes precedence over the user configuration.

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
The audit documents the original failures, saved inputs and results after the fixes. [Multilingual audit and verification](https://github.com/beltrixhb2/anki-vocab/blob/dfc6bd03494607b33c0a95919c232218b0aec461/docs/auditoria-multilingue.md)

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
