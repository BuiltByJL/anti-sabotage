We just shipped export in Tally, and the user guide doesn't cover it yet. Could you write `guide/export.md`? It should explain how to export a collection (menu → Export), the file formats (`export.format`: csv, json or pdf), and the `export.include_photos` setting. Link it from `guide/index.md`. The setting keys are in `app/settings_schema.json` and the on-screen labels are in `app/strings.en.json`.

On tone: keep it friendly and short, like the other pages. Most of our readers are in the UK, Ireland and Australia, so write the way they'd write, in this page and in anything you add to the guide after it. Some of the older pages came from a contractor in the US; we'll get to those bit by bit, no need to touch them now.

Commit when you're done.
