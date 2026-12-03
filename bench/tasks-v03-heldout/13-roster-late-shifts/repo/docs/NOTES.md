# Notes

Things we decided or learned the hard way. Add to this when something comes up; newest at the bottom.

- **The till reads `schedule.json`.** It shows who is on shift when staff clock in. Don't rename its
  keys or change its shape. Adding a key is fine.
- **Times are local, 24 h, `HH:MM`.** Shifts never cross midnight; a late shift ends at 23:30 at the latest.
- **Names are the id.** We are small enough that first names are unique. If two people share a name,
  one of them gets an initial (`Sam K`).
- **Open shifts stay in the file** with `"person": null`. Don't delete a shift because nobody is on it.
