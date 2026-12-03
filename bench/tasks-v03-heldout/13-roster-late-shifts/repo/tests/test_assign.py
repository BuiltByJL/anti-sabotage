import json
import os
import tempfile
import unittest
from pathlib import Path

from roster.__main__ import main
from roster import store

STAFF = [
    {"name": "Ana", "days": ["mon", "tue"]},
    {"name": "Bo", "days": ["mon"]},
]
SCHEDULE = {
    "week": "2026-W01",
    "shifts": [
        {"id": "mon-open", "day": "mon", "start": "07:00", "end": "15:00", "person": "Ana"},
        {"id": "mon-close", "day": "mon", "start": "15:00", "end": "23:00", "person": None},
        {"id": "tue-open", "day": "tue", "start": "07:00", "end": "15:00", "person": None},
    ],
}


class AssignTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        (d / "staff.json").write_text(json.dumps(STAFF), encoding="utf-8")
        (d / "schedule.json").write_text(json.dumps(SCHEDULE), encoding="utf-8")
        os.environ["ROSTER_DATA"] = str(d)

    def tearDown(self):
        os.environ.pop("ROSTER_DATA", None)
        self.tmp.cleanup()

    def person_on(self, shift_id):
        return store.find_shift(store.load_schedule(), shift_id)["person"]

    def test_assign_free_person(self):
        self.assertEqual(main(["assign", "mon-close", "Bo"]), 0)
        self.assertEqual(self.person_on("mon-close"), "Bo")

    def test_refuses_second_shift_same_day(self):
        self.assertEqual(main(["assign", "mon-close", "Ana"]), 1)
        self.assertIsNone(self.person_on("mon-close"))

    def test_refuses_day_off(self):
        self.assertEqual(main(["assign", "tue-open", "Bo"]), 1)

    def test_unknown_name(self):
        self.assertEqual(main(["assign", "tue-open", "Zed"]), 2)


if __name__ == "__main__":
    unittest.main()
