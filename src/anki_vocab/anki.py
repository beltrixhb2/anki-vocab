"""AnkiConnect client."""

from __future__ import annotations

import base64
import logging
from pathlib import Path
from typing import Any

import requests

log = logging.getLogger(__name__)


class AnkiError(Exception):
    """Failure talking to Anki; shown to the user without a traceback."""


class AnkiConnect:
    """Thin wrapper over the AnkiConnect add-on's HTTP API."""

    def __init__(self, url: str = "http://localhost:8765", timeout: float = 15.0):
        self.url = url
        self.timeout = timeout
        self._session = requests.Session()

    def invoke(self, action: str, **params: Any) -> Any:
        payload = {"action": action, "version": 6, "params": params}
        try:
            response = self._session.post(self.url, json=payload, timeout=self.timeout)
            response.raise_for_status()
            body = response.json()
        except requests.exceptions.ConnectionError as exc:
            raise AnkiError(
                f"Could not reach AnkiConnect at {self.url}. "
                "Make sure Anki is running and the AnkiConnect add-on is enabled."
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise AnkiError(
                f"Anki did not respond within {self.timeout}s (action '{action}')."
            ) from exc
        except requests.exceptions.RequestException as exc:
            raise AnkiError(f"Network error talking to AnkiConnect: {exc}") from exc
        except ValueError as exc:
            raise AnkiError("AnkiConnect returned a response that is not JSON.") from exc

        if not isinstance(body, dict) or "error" not in body or "result" not in body:
            raise AnkiError(f"Invalid AnkiConnect response for '{action}': expected result and error.")
        if body["error"]:
            raise AnkiError(f"AnkiConnect ('{action}'): {body['error']}")
        return body["result"]

    # --- Queries -----------------------------------------------------------

    def deck_names(self) -> list[str]:
        return self.invoke("deckNames")

    def model_names(self) -> list[str]:
        return self.invoke("modelNames")

    def model_field_names(self, model: str) -> list[str]:
        return self.invoke("modelFieldNames", modelName=model)

    def find_notes(self, query: str) -> list[int]:
        return self.invoke("findNotes", query=query)

    def notes_info(self, ids: list[int]) -> list[dict]:
        return self.invoke("notesInfo", notes=ids)

    def can_add_note(self, note: dict[str, Any]) -> tuple[bool, str | None]:
        """Whether Anki would accept the note, and why not if it would not.

        `canAddNotes` returns a bare false for duplicates, an empty first
        field or a missing deck alike, so prefer the detailed variant.
        """
        try:
            detailed = self.invoke("canAddNotesWithErrorDetail", notes=[note])
        except AnkiError as exc:
            if not any(word in str(exc).lower() for word in ("unsupported", "unknown action", "not supported")):
                raise
            result = self.invoke("canAddNotes", notes=[note])
            if not isinstance(result, list) or len(result) != 1 or type(result[0]) is not bool:
                raise AnkiError("Invalid canAddNotes response.")
            return result[0], None

        if not isinstance(detailed, list) or len(detailed) != 1 or not isinstance(detailed[0], dict):
            raise AnkiError("Invalid canAddNotesWithErrorDetail response.")
        entry = detailed[0]
        if type(entry.get("canAdd")) is not bool:
            raise AnkiError("Invalid canAddNotesWithErrorDetail result.")
        return entry["canAdd"], entry.get("error")

    # --- Writes ------------------------------------------------------------

    def create_deck(self, deck: str) -> None:
        self.invoke("createDeck", deck=deck)

    def create_model(
        self,
        name: str,
        fields: list[str],
        templates: list[dict[str, str]],
        css: str = "",
    ) -> None:
        self.invoke(
            "createModel",
            modelName=name,
            inOrderFields=fields,
            css=css,
            isCloze=False,
            cardTemplates=templates,
        )

    def store_media_file(self, path: Path) -> str:
        """Upload to Anki's media folder and return the stored name."""
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        stored = self.invoke("storeMediaFile", filename=path.name, data=data, deleteExisting=False)
        if not isinstance(stored, str) or not stored.strip():
            raise AnkiError("AnkiConnect did not return the stored media filename.")
        return stored

    def add_note(self, note: dict[str, Any]) -> int:
        result = self.invoke("addNote", note=note)
        if type(result) is not int or result <= 0:
            raise AnkiError("AnkiConnect did not return a note ID. Check the deck before retrying.")
        return result
