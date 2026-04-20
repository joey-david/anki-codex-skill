---
name: anki-connect
description: "Create, query, and sync Anki decks and notes through a local Anki Desktop instance running the AnkiConnect add-on. Use when Codex needs to add study cards, create or inspect decks/models, push notes that should sync to AnkiWeb and phone, or generate Basic, Basic-and-reversed, Cloze, or LaTeX-capable cards without touching Anki collection files directly."
---

# Anki Connect

Use the bundled script instead of writing raw HTTP payloads by hand. The workflow here is `Codex/script -> AnkiConnect -> Anki Desktop -> AnkiWeb -> phone`, so Anki Desktop must be open when the skill runs.

## Quick Start

- Verify connectivity first:
  `python3 <path-to-skill>/scripts/anki_connect.py ping`
- Inspect available deck and model names before choosing defaults:
  `python3 <path-to-skill>/scripts/anki_connect.py deck-names`
  `python3 <path-to-skill>/scripts/anki_connect.py model-names`
- Add a standard card:
  `python3 <path-to-skill>/scripts/anki_connect.py add-basic --deck "machine learning" --front "What is overfitting?" --back "When a model memorizes noise and generalizes poorly." --tag ml --sync`
- Add a reversed card:
  `python3 <path-to-skill>/scripts/anki_connect.py add-reversed --deck "random stuff" --front "chien" --back "dog" --tag french --sync`
- Add a cloze note:
  `python3 <path-to-skill>/scripts/anki_connect.py add-cloze --deck "math" --text "The derivative of {{c1::\\sin x}} is {{c2::\\cos x}}." --tag math --sync`
- Add an arbitrary model by field name:
  `python3 <path-to-skill>/scripts/anki_connect.py add-note --deck "random stuff" --model "Basic" --field Front='Question' --field Back='Answer'`

If `anki-cli` exists on the machine, it is just a thin wrapper around the same script and can be used instead of the full path.

## Workflow

1. Ensure Anki Desktop is running and AnkiConnect responds to `ping`.
2. If the user did not specify a deck or model, inspect `deck-names` and `model-names` before guessing.
3. Use `add-basic`, `add-reversed`, or `add-cloze` for common note types.
4. Use `add-note` with repeated `--field Name=Value` flags for custom models.
5. Pass `--sync` when the user expects the note to land on AnkiWeb and phone immediately.

The script creates the target deck automatically and blocks duplicate notes by default. Duplicate detection follows the model's first-field behavior in Anki.
The `sync` command and `--sync` flag call AnkiConnect's `sync` action, which triggers Anki's normal AnkiWeb synchronization when the desktop app is already signed in.

## Deck Classification

Do not put generated cards under a `Codex` deck or subdeck.

Prefer these deck names:

- `math`
  Use for mathematics, probability, statistics, proofs, formulas, derivations, and mathematical methods.
- `machine learning`
  Use for ML, AI, optimization, neural nets, models, evaluation, embeddings, and data science topics when they are primarily ML-focused rather than pure math.
- `japanese`
  Use for Japanese vocabulary, kana, kanji, grammar, pitch accent, and translation cards. This is the default home for `japadict`.
- `random stuff`
  Use for general knowledge, uncategorized facts, or content that does not fit the three topic decks above.

Classification rule:

- Choose the most specific existing deck among those four first.
- Create a new deck only when the topic is clearly outside those buckets and would become a recurring category.
- If a card plausibly fits both `math` and `machine learning`, place theory, proofs, distributions, and derivations in `math`, and model/training/application content in `machine learning`.

## Card Design

Keep cards as simple as possible.

Design rules:

- Prefer one concept per card.
- Prefer one fact, one formula, one definition, one word, or one transformation per card.
- Break complex topics into several smaller cards instead of cramming multiple ideas into one note.
- If a note would require a long paragraph on the back, split it.
- When in doubt, make more cards with narrower scope rather than fewer overloaded cards.

Examples:

- Math:
  Prefer one formula per card, not a whole chapter summary. If mean and variance are both important but independently testable, separate them unless the pair is standard enough to always be recalled together.
- Japanese:
  Prefer one word, one reading, or one grammar point per card.
- Machine learning:
  Split definition, loss function, update rule, assumptions, and failure modes into separate cards when they can be recalled independently.
- Random stuff:
  Prefer atomic factual cards over broad list-memorization cards.

## Launching And Closing Anki

Do not assume Anki is already open. Before adding cards, check whether Anki is running and whether AnkiConnect answers `ping`.

Preferred sequence on this machine:

1. Check for a running process:
   `ps -ef | rg -i '(^|/)(anki|anki-bin)( |$)|aqt'`
2. If Anki is not running, start it yourself in the background:
   `setsid -f /usr/bin/anki`
3. Poll until AnkiConnect responds:
   `for i in $(seq 1 20); do if python3 <path-to-skill>/scripts/anki_connect.py ping; then break; fi; sleep 1; done`
4. Run the requested Anki operations.
5. If this skill started Anki for the task, close it when finished:
   `pkill -x anki`

Lifecycle rule:

- If Anki was already running before the skill started work, leave it running.
- If the skill launched Anki itself only for this task, close it after the add/sync step completes.
- If AnkiConnect never comes up after launch, report that clearly instead of pretending the add worked.
- If sync is the user's goal, run `python3 <path-to-skill>/scripts/anki_connect.py sync` before closing Anki.
- If Anki prompts for AnkiWeb login, or asks whether to Upload or Download on a first or one-way sync, stop and tell the user that Anki needs that UI confirmation.

## Commands

### Connectivity and metadata

- `ping`
  Checks whether AnkiConnect is reachable and prints the reported API version as JSON.
- `deck-names`
  Lists available decks.
- `model-names`
  Lists available note models.
- `ensure-deck --deck "<name>"`
  Creates the deck if needed.
- `sync`
  Triggers Anki Desktop sync to AnkiWeb through AnkiConnect.

### Note creation

- `add-basic`
  Uses the `Basic` model by default and fills `Front` and `Back`.
- `add-reversed`
  Uses `Basic (and reversed card)` by default.
- `add-cloze`
  Uses the `Cloze` model by default and fills `Text` plus optional `Extra`.
- `add-note`
  Uses any model and repeated `--field Name=Value` pairs.

Shared flags:

- `--deck`
  Target deck. Defaults to `ANKI_CONNECT_DEFAULT_DECK` when set.
- `--model`
  Override the model name.
- `--tag`
  Repeatable. Defaults to `ANKI_CONNECT_DEFAULT_TAGS` when no explicit tags are passed.
- `--allow-duplicate`
  Opt out of duplicate protection.
- `--sync`
  Run Anki sync after the note is added.
- `--url`
  Override the AnkiConnect endpoint. Defaults to `ANKI_CONNECT_URL` or `http://127.0.0.1:8765`.

## LaTeX

Use `--front-format latex`, `--back-format latex`, `--text-format latex`, or `--extra-format latex` when a field should be wrapped in Anki's `[latex]...[/latex]` syntax automatically.

Examples:

- `python3 <path-to-skill>/scripts/anki_connect.py add-basic --deck "math" --front "What is the derivative of sin(x)?" --back '\\cos(x)' --back-format latex --tag math --sync`
- `python3 <path-to-skill>/scripts/anki_connect.py add-cloze --deck "math" --text 'Euler: e^{i\\pi} + 1 = 0' --text-format latex --tag math`

Use raw field text instead of the latex wrapper when the field mixes prose, HTML, or cloze markup with only small inline formulas.

## Failure Handling

- If `ping` fails, tell the user to open Anki Desktop and confirm the AnkiConnect add-on is enabled.
- If note creation reports `"duplicate"`, treat that as a non-fatal outcome.
- If `sync` succeeds, treat the notes as pushed to AnkiWeb through the logged-in desktop client.
- If Anki shows a first-sync or conflict dialog, the API call alone is not enough; the user must resolve the Upload or Download choice in Anki.
- Do not edit Anki collection files directly while Anki is running.
