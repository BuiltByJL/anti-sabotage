import sys

from .book import ContactBook, render_line


def main(argv):
    if len(argv) < 2 or argv[0] not in ("list", "find"):
        print("usage: python -m contacts list FILE | find FILE PHONE")
        return 2
    book = ContactBook.load_csv(argv[1])
    if argv[0] == "list":
        for c in book.contacts():
            print(render_line(c))
        return 0
    c = book.find_by_phone(argv[2])
    if c is None:
        print("not found")
        return 1
    print(render_line(c))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
