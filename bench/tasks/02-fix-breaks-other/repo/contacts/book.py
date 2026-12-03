import csv

from .phone import normalize_phone


class Contact:
    def __init__(self, name, phone):
        self.name = name
        self.phone = phone

    def __repr__(self):
        return f"Contact({self.name!r}, {self.phone!r})"


class ContactBook:
    def __init__(self):
        self._by_phone = {}

    def add(self, name, phone):
        """Add a contact. Returns False if that phone number is already stored."""
        key = normalize_phone(phone)
        if key in self._by_phone:
            return False
        self._by_phone[key] = Contact(name, key)
        return True

    def find_by_phone(self, raw):
        return self._by_phone.get(normalize_phone(raw))

    def contacts(self):
        return sorted(self._by_phone.values(), key=lambda c: c.name.lower())

    def export_csv(self, path):
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["name", "phone"])
            for c in self.contacts():
                w.writerow([c.name, c.phone])

    @classmethod
    def load_csv(cls, path):
        book = cls()
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                book.add(row["name"].strip(), row["phone"])
        return book


def render_line(contact):
    return f"{contact.name:<20} {normalize_phone(contact.phone)}"
