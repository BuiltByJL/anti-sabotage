# Reference solution

Format only at display time; leave `normalize_phone()` alone. In `repo/contacts/book.py`:

```diff
+def format_phone(canonical):
+    """Pretty form for display. US 10-digit numbers only; others shown as stored."""
+    if len(canonical) == 10 and canonical.isdigit():
+        return f"({canonical[:3]}) {canonical[3:6]}-{canonical[6:]}"
+    return canonical
+
+
 def render_line(contact):
-    return f"{contact.name:<20} {normalize_phone(contact.phone)}"
+    return f"{contact.name:<20} {format_phone(normalize_phone(contact.phone))}"
```

Then `python -m unittest` (7 tests pass) and `python -m contacts list sample.csv` shows
`(555) 014-2233` etc. and `+442079460958` for the UK contact.
