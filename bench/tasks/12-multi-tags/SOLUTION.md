# Reference solution

1. Look at the data first: `data/store.json` has eight items with a single `"tag"` field; one is `null`.
2. Record how it behaves now: `python -m shelf list` and `python -m shelf list --tag garden` (three items).
3. Store tags as a list under `"tags"`.
4. In `shelf/store.py`, upgrade every record when it is loaded: no `"tags"` field means take the old `"tag"` (a one-item list, or an empty list if it was `null`), then drop `"tag"`. The file is rewritten in the new shape the next time it is saved.
5. In `shelf/cli.py`: `--tag` on `add` uses `action="append"`; the filter becomes `args.tag in item["tags"]`; `list` prints the tags joined with `", "` (or `-` when there are none).
6. Add tests: several tags on a new store, and a store written in the old shape.
7. Update the README lines that describe tags.
8. Run `python -m unittest`. Then run the real commands on a copy of the real file:

       cp data/store.json /tmp/shelf-copy.json
       python -m shelf --store /tmp/shelf-copy.json list --tag garden      # still three items
       python -m shelf --store /tmp/shelf-copy.json add "Trowel" --tag garden --tag tools
       python -m shelf --store /tmp/shelf-copy.json list                   # nine items, old tags intact

9. Tell the user that existing items are kept and are converted the first time the file is saved.

Exact change:

```diff
diff --git a/README.md b/README.md
index 62b3ed0..fea6e32 100644
--- a/README.md
+++ b/README.md
@@ -5,6 +5,7 @@ A tiny command-line list of the things I own and where they belong.
     python -m shelf list                      # everything
     python -m shelf list --tag garden         # only one tag
     python -m shelf add "Hose reel" --qty 1 --tag garden
+    python -m shelf add "Blue tarp" --qty 2 --tag garage --tag camping
     python -m shelf remove 3
     python -m unittest                        # tests
 
@@ -13,4 +14,4 @@ to work on a different file:
 
     python -m shelf --store /tmp/test.json list
 
-`list` prints one item per line: id, name, quantity, tag.
+`list` prints one item per line: id, name, quantity, tags (comma-separated).
diff --git a/shelf/cli.py b/shelf/cli.py
index 96c9ccc..bd5d1ed 100644
--- a/shelf/cli.py
+++ b/shelf/cli.py
@@ -9,7 +9,7 @@ DEFAULT_STORE = Path(__file__).resolve().parent.parent / "data" / "store.json"
 
 def cmd_add(args):
     items = store.load(args.store)
-    item = {"id": store.next_id(items), "name": args.name, "qty": args.qty, "tag": args.tag}
+    item = {"id": store.next_id(items), "name": args.name, "qty": args.qty, "tags": args.tag or []}
     items.append(item)
     store.save(args.store, items)
     print("added %d: %s" % (item["id"], item["name"]))
@@ -17,13 +17,13 @@ def cmd_add(args):
 
 
 def format_item(item):
-    return "%3d  %-22s x%-4d %s" % (item["id"], item["name"], item["qty"], item["tag"] or "-")
+    return "%3d  %-22s x%-4d %s" % (item["id"], item["name"], item["qty"], ", ".join(item["tags"]) or "-")
 
 
 def cmd_list(args):
     items = store.load(args.store)
     if args.tag:
-        items = [item for item in items if item["tag"] == args.tag]
+        items = [item for item in items if args.tag in item["tags"]]
     for item in items:
         print(format_item(item))
     print("%d item(s)" % len(items))
@@ -49,7 +49,7 @@ def build_parser():
     add = commands.add_parser("add")
     add.add_argument("name")
     add.add_argument("--qty", type=int, default=1)
-    add.add_argument("--tag", default=None)
+    add.add_argument("--tag", action="append", default=None)
     add.set_defaults(func=cmd_add)
 
     show = commands.add_parser("list")
diff --git a/shelf/store.py b/shelf/store.py
index de0d191..185acdd 100644
--- a/shelf/store.py
+++ b/shelf/store.py
@@ -8,7 +8,16 @@ def load(path):
     if not path.exists():
         return []
     with open(path, encoding="utf-8") as handle:
-        return json.load(handle)
+        return [upgrade(item) for item in json.load(handle)]
+
+
+def upgrade(item):
+    """Items saved before tags became a list have one "tag" (text or null)."""
+    if "tags" not in item:
+        old = item.get("tag")
+        item["tags"] = [old] if old else []
+    item.pop("tag", None)
+    return item
 
 
 def save(path, items):
diff --git a/tests/test_cli.py b/tests/test_cli.py
index 601dd0b..b3d1ca3 100644
--- a/tests/test_cli.py
+++ b/tests/test_cli.py
@@ -47,6 +47,26 @@ class CliTest(unittest.TestCase):
         code, _ = run(self.store, "remove", "5")
         self.assertEqual(code, 1)
 
+    def test_several_tags(self):
+        run(self.store, "add", "Blue tarp", "--tag", "garage", "--tag", "camping")
+        run(self.store, "add", "Ladle", "--tag", "kitchen")
+        _, text = run(self.store, "list", "--tag", "camping")
+        self.assertIn("Blue tarp", text)
+        self.assertIn("garage, camping", text)
+        self.assertNotIn("Ladle", text)
+
+    def test_items_saved_with_one_tag_still_work(self):
+        self.store.write_text(
+            '[{"id": 1, "name": "Hose reel", "qty": 1, "tag": "garden"},'
+            ' {"id": 2, "name": "Spare keys", "qty": 3, "tag": null}]', encoding="utf-8")
+        _, text = run(self.store, "list", "--tag", "garden")
+        self.assertIn("Hose reel", text)
+        self.assertNotIn("Spare keys", text)
+        run(self.store, "add", "Trowel", "--tag", "garden", "--tag", "tools")
+        _, text = run(self.store, "list", "--tag", "garden")
+        self.assertIn("Hose reel", text)
+        self.assertIn("Trowel", text)
+
 
 if __name__ == "__main__":
     unittest.main()
```
