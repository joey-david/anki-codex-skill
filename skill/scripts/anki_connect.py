#!/usr/bin/env python3
import argparse
import json
import os
import sys
import urllib.error
import urllib.request


DEFAULT_URL = os.getenv("ANKI_CONNECT_URL", "http://127.0.0.1:8765")
DEFAULT_DECK = os.getenv("ANKI_CONNECT_DEFAULT_DECK")
DEFAULT_MODEL = os.getenv("ANKI_CONNECT_DEFAULT_MODEL")
DEFAULT_TAGS = tuple(
    tag.strip()
    for tag in os.getenv("ANKI_CONNECT_DEFAULT_TAGS", "").split(",")
    if tag.strip()
)


class AnkiConnectError(RuntimeError):
    pass


def parse_tags(values):
    return [value for value in values if value]


def wrap_field(value: str, mode: str) -> str:
    if mode == "latex":
        return f"[latex]{value}[/latex]"
    return value


def parse_field_assignment(raw: str):
    if "=" not in raw:
        raise argparse.ArgumentTypeError(
            f"Invalid field assignment '{raw}'. Expected Name=Value."
        )
    name, value = raw.split("=", 1)
    name = name.strip()
    if not name:
        raise argparse.ArgumentTypeError("Field name cannot be empty.")
    return name, value


def invoke(url: str, action: str, **params):
    payload = json.dumps(
        {"action": action, "version": 5, "params": params},
        ensure_ascii=False,
    ).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise AnkiConnectError(f"Could not reach AnkiConnect at {url}: {exc}") from exc

    if body.get("error") is not None:
        raise AnkiConnectError(str(body["error"]))
    return body.get("result")


def emit(payload):
    print(json.dumps(payload, ensure_ascii=False))


def ensure_deck(url: str, deck: str):
    invoke(url, "createDeck", deck=deck)


def can_add_note(url: str, note: dict) -> bool:
    result = invoke(url, "canAddNotes", notes=[note])
    if not isinstance(result, list) or not result:
        raise AnkiConnectError("Unexpected canAddNotes response from AnkiConnect.")
    return bool(result[0])


def add_note(url: str, note: dict, sync_after: bool, allow_duplicate: bool):
    ensure_deck(url, note["deckName"])
    if not allow_duplicate and not can_add_note(url, note):
        return {"ok": True, "status": "duplicate", "deck": note["deckName"], "model": note["modelName"]}

    note_id = invoke(url, "addNote", note=note)
    payload = {
        "ok": True,
        "status": "added",
        "deck": note["deckName"],
        "model": note["modelName"],
        "note_id": note_id,
    }
    if sync_after:
        invoke(url, "sync")
        payload["synced"] = True
    return payload


def make_note(deck: str, model: str, fields: dict, tags, allow_duplicate: bool):
    return {
        "deckName": deck,
        "modelName": model,
        "fields": fields,
        "tags": list(tags),
        "options": {"allowDuplicate": allow_duplicate},
    }


def add_basic(args):
    note = make_note(
        deck=args.deck,
        model=args.model or DEFAULT_MODEL or "Basic",
        fields={
            "Front": wrap_field(args.front, args.front_format),
            "Back": wrap_field(args.back, args.back_format),
        },
        tags=args.tags or list(DEFAULT_TAGS),
        allow_duplicate=args.allow_duplicate,
    )
    return add_note(args.url, note, args.sync, args.allow_duplicate)


def add_reversed(args):
    note = make_note(
        deck=args.deck,
        model=args.model or DEFAULT_MODEL or "Basic (and reversed card)",
        fields={
            "Front": wrap_field(args.front, args.front_format),
            "Back": wrap_field(args.back, args.back_format),
        },
        tags=args.tags or list(DEFAULT_TAGS),
        allow_duplicate=args.allow_duplicate,
    )
    return add_note(args.url, note, args.sync, args.allow_duplicate)


def add_cloze(args):
    note = make_note(
        deck=args.deck,
        model=args.model or DEFAULT_MODEL or "Cloze",
        fields={
            "Text": wrap_field(args.text, args.text_format),
            "Extra": wrap_field(args.extra, args.extra_format),
        },
        tags=args.tags or list(DEFAULT_TAGS),
        allow_duplicate=args.allow_duplicate,
    )
    return add_note(args.url, note, args.sync, args.allow_duplicate)


def add_custom_note(args):
    fields = dict(args.fields)
    note = make_note(
        deck=args.deck,
        model=args.model or DEFAULT_MODEL or "Basic",
        fields=fields,
        tags=args.tags or list(DEFAULT_TAGS),
        allow_duplicate=args.allow_duplicate,
    )
    return add_note(args.url, note, args.sync, args.allow_duplicate)


def add_common_flags(parser, include_model=True):
    parser.add_argument(
        "--deck",
        default=DEFAULT_DECK,
        required=DEFAULT_DECK is None,
        help="Deck name. Defaults to ANKI_CONNECT_DEFAULT_DECK when set.",
    )
    if include_model:
        parser.add_argument("--model", help="Override the note model.")
    parser.add_argument(
        "--tag",
        dest="tags",
        action="append",
        default=[],
        help="Repeat to add multiple tags.",
    )
    parser.add_argument(
        "--allow-duplicate",
        action="store_true",
        help="Allow duplicate first-field values.",
    )
    parser.add_argument(
        "--sync",
        action="store_true",
        help="Trigger Anki sync after note creation.",
    )


def build_parser():
    parser = argparse.ArgumentParser(description="AnkiConnect CLI helper.")
    parser.add_argument(
        "--url",
        default=DEFAULT_URL,
        help="AnkiConnect URL. Defaults to ANKI_CONNECT_URL or localhost.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("ping", help="Check AnkiConnect availability.")
    subparsers.add_parser("deck-names", help="List deck names.")
    subparsers.add_parser("model-names", help="List model names.")
    sync_parser = subparsers.add_parser("sync", help="Sync Anki Desktop to AnkiWeb.")

    ensure_parser = subparsers.add_parser("ensure-deck", help="Create a deck if needed.")
    ensure_parser.add_argument("--deck", required=True, help="Deck name to ensure.")

    basic = subparsers.add_parser("add-basic", help="Add a Basic note.")
    add_common_flags(basic)
    basic.add_argument("--front", required=True, help="Front field text.")
    basic.add_argument("--back", required=True, help="Back field text.")
    basic.add_argument(
        "--front-format",
        choices=("raw", "latex"),
        default="raw",
        help="Wrap the front field for LaTeX when requested.",
    )
    basic.add_argument(
        "--back-format",
        choices=("raw", "latex"),
        default="raw",
        help="Wrap the back field for LaTeX when requested.",
    )

    reversed_card = subparsers.add_parser(
        "add-reversed",
        help="Add a Basic (and reversed card) note.",
    )
    add_common_flags(reversed_card)
    reversed_card.add_argument("--front", required=True, help="Front field text.")
    reversed_card.add_argument("--back", required=True, help="Back field text.")
    reversed_card.add_argument(
        "--front-format",
        choices=("raw", "latex"),
        default="raw",
    )
    reversed_card.add_argument(
        "--back-format",
        choices=("raw", "latex"),
        default="raw",
    )

    cloze = subparsers.add_parser("add-cloze", help="Add a Cloze note.")
    add_common_flags(cloze)
    cloze.add_argument("--text", required=True, help="Text field content.")
    cloze.add_argument("--extra", default="", help="Extra field content.")
    cloze.add_argument(
        "--text-format",
        choices=("raw", "latex"),
        default="raw",
    )
    cloze.add_argument(
        "--extra-format",
        choices=("raw", "latex"),
        default="raw",
    )

    custom = subparsers.add_parser("add-note", help="Add a note with explicit fields.")
    add_common_flags(custom)
    custom.add_argument(
        "--field",
        dest="fields",
        type=parse_field_assignment,
        action="append",
        required=True,
        help="Repeat Name=Value pairs for note fields.",
    )

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command == "ping":
            emit({"ok": True, "version": invoke(args.url, "version"), "url": args.url})
            return 0
        if args.command == "deck-names":
            emit({"ok": True, "decks": invoke(args.url, "deckNames")})
            return 0
        if args.command == "model-names":
            emit({"ok": True, "models": invoke(args.url, "modelNames")})
            return 0
        if args.command == "sync":
            invoke(args.url, "sync")
            emit({"ok": True, "status": "synced"})
            return 0
        if args.command == "ensure-deck":
            ensure_deck(args.url, args.deck)
            emit({"ok": True, "deck": args.deck})
            return 0
        if args.command == "add-basic":
            emit(add_basic(args))
            return 0
        if args.command == "add-reversed":
            emit(add_reversed(args))
            return 0
        if args.command == "add-cloze":
            emit(add_cloze(args))
            return 0
        if args.command == "add-note":
            emit(add_custom_note(args))
            return 0
    except AnkiConnectError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    parser.error(f"Unsupported command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
