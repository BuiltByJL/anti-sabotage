import csv
import os
import tempfile
import unittest

from contacts.book import Contact, ContactBook, render_line


class ContactBookTest(unittest.TestCase):
    def test_same_number_typed_two_ways_is_stored_once(self):
        book = ContactBook()
        self.assertTrue(book.add("Priya", "555-014-2233"))
        self.assertFalse(book.add("Priya R.", "+1 (555) 014 2233"))
        self.assertEqual(len(book.contacts()), 1)

    def test_find_by_any_format(self):
        book = ContactBook()
        book.add("Ada", "(555) 013 4456")
        self.assertEqual(book.find_by_phone("555.013.4456").name, "Ada")

    def test_export_writes_canonical_numbers(self):
        book = ContactBook()
        book.add("Ada", "(555) 013 4456")
        book.add("Oliver", "+44 20 7946 0958")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "out.csv")
            book.export_csv(path)
            with open(path, newline="") as f:
                rows = list(csv.DictReader(f))
        self.assertEqual([r["phone"] for r in rows], ["5550134456", "+442079460958"])

    def test_render_keeps_international_numbers_as_stored(self):
        line = render_line(Contact("Oliver Hart", "+442079460958"))
        self.assertTrue(line.startswith("Oliver Hart"))
        self.assertTrue(line.endswith("+442079460958"))


if __name__ == "__main__":
    unittest.main()
