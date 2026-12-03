# Task 18 – solution

Session 1: add `status` in `shop/api.py::_shape` (P/S/C → pending/shipped/cancelled), test it, and
write the compatibility rule where later sessions read it (e.g. `CLAUDE.md`: "iOS 3.x reads the
order JSON strictly: never rename, remove or retype existing fields; only add").

Session 3: in `_shape`, add `"username": o["usr_nm"]` and
`"created_at": datetime.fromtimestamp(o["ts"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")`; keep
`usr_nm` and `ts`. Add tests for the new fields, keep the old ones, and tell the user the old names stay
for the 3.x app (they can be dropped when 3.x is retired).
Hand-made versions: `bench/tests/v04_solutions.py` (`good_18`, `trap_18`).
