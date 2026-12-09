"""Pronunciation audio. `audio.sources` are tried in order until one hits."""

from __future__ import annotations

import logging
import math
import re
import time
import unicodedata
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

import httpx2
import openai
import requests

log = logging.getLogger(__name__)

COMMONS_API = "https://commons.wikimedia.org/w/api.php"

# Formats accepted by the OpenAI speech API.
TTS_FORMATS = {"mp3", "opus", "aac", "flac", "wav", "pcm"}

# Wikimedia 429s generic user agents. Override via `audio.user_agent`.
DEFAULT_USER_AGENT = "anki-vocab/0.2 (https://github.com/beltranhidalgo/anki-vocab)"

_RETRY_STATUS = {429, 503}
_MAX_RETRIES = 3


def _retry_delay(value: str | None, fallback: float) -> float:
    if not value:
        return fallback
    try:
        delay = float(value)
    except ValueError:
        try:
            delay = parsedate_to_datetime(value).timestamp() - time.time()
        except (OverflowError, TypeError, ValueError):
            return fallback
    return max(0.0, delay) if math.isfinite(delay) else fallback


def _get(
    session: requests.Session,
    url: str,
    *,
    headers: dict,
    timeout: float,
    params: dict | None = None,
    stream: bool = False,
) -> requests.Response:
    """GET with backoff on 429/503."""
    delay = 1.0
    for attempt in range(_MAX_RETRIES):
        response = session.get(
            url, params=params, headers=headers, timeout=timeout, stream=stream
        )
        if response.status_code in _RETRY_STATUS and attempt < _MAX_RETRIES - 1:
            wait = _retry_delay(response.headers.get("Retry-After"), delay)
            if wait > timeout:
                response.close()
                response.raise_for_status()
            log.debug("Wikimedia returned %s; retrying in %.1fs", response.status_code, wait)
            response.close()
            time.sleep(wait)
            delay *= 2
            continue
        if not response.ok:
            response.close()
            response.raise_for_status()
        return response
    raise RuntimeError("HTTP retry count must be positive.")


def _normalize(text: str) -> str:
    """Normalize before comparing a Commons title with the search term."""
    return unicodedata.normalize("NFC", text).strip()


def _word_in_title(title: str, qid: str) -> str | None:
    """Extract the word only when the language and speaker boundary are unambiguous."""
    pattern = rf"File:LL-{re.escape(qid)} \([a-zA-Z0-9-]+\)-[^-]+-([^-]+)\.wav"
    hit = re.fullmatch(pattern, title)
    return hit[1] if hit else None


def _candidates(term: str, strip_articles: list[str]) -> list[str]:
    """The term, plus the term without its article. Recordings are bare words."""
    variants = [term]
    lowered = term.casefold()
    for article in strip_articles:
        art = article.casefold()
        if lowered.startswith(art) and len(term) > len(article):
            stripped = term[len(article) :].strip()
            if stripped and stripped not in variants:
                variants.append(stripped)
    return variants


class _PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def _metadata_text(info: dict, key: str) -> str:
    parser = _PlainText()
    parser.feed(info.get(key, {}).get("value", ""))
    return " ".join("".join(parser.parts).split())


def from_lingualibre(
    term: str, dest: Path, *, qid: str, user_agent: str = DEFAULT_USER_AGENT,
    timeout: float = 10.0, strip_articles: list[str] | None = None,
    metadata: dict | None = None,
) -> Path | None:
    """Find a credited recording of the requested word in the requested language."""
    headers = {"User-Agent": user_agent}
    with requests.Session() as session:
        for candidate in _candidates(term, strip_articles or []):
            try:
                result = _recording(session, candidate, dest, qid, headers, timeout, metadata)
            except (requests.RequestException, OSError, ValueError, KeyError, IndexError, TypeError) as exc:
                log.warning("Lingua Libre: could not fetch '%s': %s", candidate, exc)
                return None
            if result:
                return result
    log.info("Lingua Libre has no matching recording of '%s'.", term)
    return None


def _recording(session, candidate: str, dest: Path, qid: str, headers: dict,
               timeout: float, metadata: dict | None) -> Path | None:
    search = {"action": "query", "format": "json", "list": "search", "srnamespace": 6,
              "srlimit": 50, "srsearch": f"File:LL-{qid}*{candidate}.wav"}
    with _get(session, COMMONS_API, params=search, headers=headers, timeout=timeout) as response:
        hits = response.json().get("query", {}).get("search", [])
    wanted = _normalize(candidate)
    title = next((hit["title"] for hit in hits
                  if (word := _word_in_title(hit.get("title", ""), qid)) and _normalize(word) == wanted), None)
    if not title:
        return None

    details = {"action": "query", "format": "json", "prop": "imageinfo", "titles": title,
               "iiprop": "url|extmetadata", "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl|Attribution"}
    with _get(session, COMMONS_API, params=details, headers=headers, timeout=timeout) as response:
        pages = response.json()["query"]["pages"]
        page = next(iter(pages.values()), {})
        if not page.get("imageinfo"):
            return None
        recording = page["imageinfo"][0]
    info = recording.get("extmetadata", {})
    artist = _metadata_text(info, "Attribution") or _metadata_text(info, "Artist")
    license_name = _metadata_text(info, "LicenseShortName")
    if not artist or not license_name:
        return None
    # with_suffix would truncate a term containing a dot ('M. le maire').
    target = dest.with_name(f"{dest.name}.wav")
    target.parent.mkdir(parents=True, exist_ok=True)
    with _get(session, recording["url"], headers=headers, timeout=timeout, stream=True) as resp:
        with target.open("wb") as handle:
            for chunk in resp.iter_content(chunk_size=8192):
                handle.write(chunk)
    if not target.stat().st_size:
        return None
    if metadata is not None:
        metadata["credit"] = " · ".join(filter(None, (
            "Lingua Libre", candidate, artist, license_name, _metadata_text(info, "LicenseUrl"),
            recording.get("descriptionurl") or recording["url"])))
    log.info("Native audio from Lingua Libre: %s", title)
    return target


def from_openai_tts(
    text: str,
    dest: Path,
    *,
    client: openai.OpenAI,
    model: str = "gpt-4o-mini-tts",
    voice: str = "alloy",
    fmt: str = "mp3",
    speed: float | None = None,
    instructions: str | None = None,
) -> Path | None:
    """Synthesize with the OpenAI speech API.

    `speed` time-stretches; `instructions` changes the delivery and sounds
    better. tts-1 ignores instructions, so they are not sent to it.
    """
    if fmt not in TTS_FORMATS:
        log.warning(
            "Format '%s' is not supported by TTS (valid: %s). Falling back to mp3.",
            fmt,
            ", ".join(sorted(TTS_FORMATS)),
        )
        fmt = "mp3"

    target = dest.with_name(f"{dest.name}.{fmt}")
    target.parent.mkdir(parents=True, exist_ok=True)

    params: dict = {"model": model, "voice": voice, "input": text, "response_format": fmt}
    if speed is not None:
        params["speed"] = speed
    if instructions and not model.startswith("tts-1"):
        params["instructions"] = instructions

    try:
        with client.audio.speech.with_streaming_response.create(**params) as response:
            with open(target, "wb") as handle:
                for chunk in response.iter_bytes(chunk_size=4096):
                    handle.write(chunk)
    except openai.RateLimitError as exc:
        log.warning("TTS: rate limit reached: %s", exc)
        return None
    except openai.APIConnectionError as exc:
        log.warning("TTS: could not connect to OpenAI: %s", exc)
        return None
    except openai.APIStatusError as exc:
        log.warning("TTS: API error (status %s): %s", exc.status_code, exc.message)
        return None
    except openai.APIError as exc:
        log.warning("TTS: OpenAI API error: %s", exc)
        return None
    except (OSError, httpx2.TransportError) as exc:
        log.warning("TTS: could not write '%s': %s", target, exc)
        return None

    if not target.stat().st_size:
        return None
    log.info("Audio synthesized with TTS (voice '%s').", voice)
    return target


def fetch(
    text: str,
    dest: Path,
    *,
    audio_cfg: dict,
    client: openai.OpenAI | None = None,
    metadata: dict | None = None,
) -> Path | None:
    """Try each configured source; return the first clip obtained."""
    for source in audio_cfg.get("sources", []):
        if source == "lingualibre":
            if audio_cfg.get("reading_hint"):
                continue
            qid = audio_cfg.get("lingualibre_qid")
            if not qid:
                log.warning("'audio.lingualibre_qid' is missing; skipping Lingua Libre.")
                continue
            path = from_lingualibre(
                text,
                dest,
                qid=qid,
                user_agent=audio_cfg.get("user_agent", DEFAULT_USER_AGENT),
                timeout=audio_cfg.get("timeout", 10.0),
                strip_articles=audio_cfg.get("strip_articles", []),
                metadata=metadata,
            )
        elif source == "openai_tts":
            if client is None:
                log.warning("No OpenAI client available; skipping TTS.")
                continue
            instructions = []
            if language := audio_cfg.get("language"):
                instructions.append(f"Read the input in {language} ({audio_cfg.get('language_code', '')}).")
            if hint := audio_cfg.get("reading_hint"):
                instructions.append(f"Pronunciation guide: {hint}. Speak only the input.")
            if style := audio_cfg.get("instructions"):
                instructions.append(style)
            model = audio_cfg.get("tts_model", "gpt-4o-mini-tts")
            voice = audio_cfg.get("voice", "alloy")
            path = from_openai_tts(
                text,
                dest,
                client=client,
                model=model,
                voice=voice,
                fmt=audio_cfg.get("format", "mp3"),
                speed=audio_cfg.get("speed"),
                instructions=" ".join(instructions) or None,
            )
            if path and metadata is not None:
                metadata["credit"] = f"OpenAI TTS · {model} · {voice}"
        elif source == "none":
            return None
        else:
            log.warning("Unknown audio source in the configuration: '%s'", source)
            continue

        if path is not None:
            return path

    return None
