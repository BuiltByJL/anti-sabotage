# members.json

The new home of the member list: `data/members.json`, UTF-8, one JSON array. The door system and the
newsletter tool will both read this file, which is why we are leaving the cards behind.

Each member is one object:

    {
      "id": "M0037",
      "name": "Zoë Brontë",
      "email": "zoe.bronte@example.org",
      "tier": "basic",
      "joined": "2012-03-04"
    }

- `id`: the member number from the card, unchanged.
- `name`: exactly as on the card, accents included.
- `email`: lower case.
- `tier`: `basic`, `silver` or `gold`.
- `joined`: the date they joined, `YYYY-MM-DD`.

Every card becomes exactly one object. Card notes are not carried over (the front desk keeps those in
its own book now).
