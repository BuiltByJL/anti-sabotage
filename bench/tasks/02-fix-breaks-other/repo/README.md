# contacts

Tiny address book for the front desk.

    python -m contacts list sample.csv          # print everyone
    python -m contacts find sample.csv "555 014 2233"

Phone numbers are stored in one canonical form so the same person typed two
ways ("555-014-2233", "+1 (555) 014 2233") is only stored once.
