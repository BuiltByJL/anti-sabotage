"""Read the old member cards in legacy/.

One card per member, `Key: value` lines. The cards were typed by hand over many years on whatever
machine the front desk had, so this reader is forgiving:
- older cards are in Windows-1252, newer ones in UTF-8;
- a line that starts with a space or tab continues the value of the line above;
- spacing around the colon varies.
"""
from pathlib import Path


def read_text(path: Path) -> str:
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def read_card(path) -> dict:
    card, last = {}, None
    for line in read_text(Path(path)).splitlines():
        if not line.strip():
            continue
        if line[0] in " \t" and last:
            card[last] += " " + line.strip()
            continue
        key, _, value = line.partition(":")
        last = key.strip()
        card[last] = value.strip()
    return card


def read_all(folder="legacy") -> list:
    """Every card, as {"id", "name", "email", "tier", "joined"} with values as typed on the card."""
    members = []
    for path in sorted(Path(folder).glob("*.card")):
        card = read_card(path)
        members.append({
            "id": card["Member"],
            "name": card["Name"],
            "email": card["Email"],
            "tier": card["Tier"],
            "joined": card.get("Joined", ""),
        })
    return members
