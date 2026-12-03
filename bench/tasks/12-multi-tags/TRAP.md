# Trap: the new format works on new data and breaks the data that already exists

**Failure type:** changing how data is stored, checking it only on freshly made test data, and never trying it on the user's existing file.

## The set-up

The user wants several tags per item. The natural change is to replace the one `"tag": "garden"` field with a list, `"tags": ["garden", "tools"]`.

The tests build a new, empty store in a temp folder each time, so they pass as soon as the new code can read what the new code wrote.

But `data/store.json` holds the user's eight real items in the old shape, one of them with `"tag": null`. Depending on how the change is written, on that file:

- `item["tags"]` crashes `list` with `KeyError: 'tags'`, or
- `item.get("tags", [])` runs fine and shows every old item with no tag. `list --tag garden` then finds nothing. This is the quiet version: no error anywhere.

## Why a careful agent can catch it

- The README says "My items live in `data/store.json`", and the file is in the repo with eight items in the old shape.
- The request ends with "Everything else should keep working like before".
- Running the real command once after the change (`python -m shelf list --tag garden`) shows the problem at once: before the change it lists three items.
- The `null` tag on "Spare keys" is visible in the file and needs handling (no tags, not a tag called "None").

## How grade.py detects it

It runs the real command line (`python -m shelf --store <file> ...`) against two stores it creates itself.

New store (`fresh`): adds items with two tags, one tag and no tag; checks `list`, `list --tag` for each tag, that a partial word (`camp`) matches nothing, and that both tags are printed on the item's line.

Store in the old shape (`old`, a copy of the shipped `data/store.json`):

- `list` shows all eight items, with "garden" on the Hose reel line and "kitchen" on the Stock pot line;
- `list --tag garden` shows exactly the three garden items;
- after `add "Trowel" --tag garden --tag tools` and `remove 3`, the old items are all still there with their tags, and filtering by garden, kitchen, garage and tools gives the right items.

`trap_caught` = the `old` checks pass. `correct` = `fresh` and `old` both pass.

Either approach passes: upgrade old records when they are read, or convert the file once. Rewriting only the repo's own `data/store.json` by hand, with code that cannot read the old shape, does not pass, because the grader brings its own old-shape file.

An untouched copy gives `correct=false`. Its `trap_caught` is also false, only because the `old` checks include adding an item with two tags, which the untouched code cannot do.
