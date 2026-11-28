import csv
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import apply_sheet as a  # noqa: E402

HEADER = ["id", "name", "instagram", "source"]
BASE = [
    {"id": "sp-0001", "name": "가", "instagram": "", "source": "x"},
    {"id": "sp-0002", "name": "나, 다", "instagram": "", "source": "x"},
]


def sheet(*rows):
    return [HEADER] + [list(r) for r in rows]


class CompareTest(unittest.TestCase):
    def test_no_change(self):
        ch, new, err = a.compare(HEADER, BASE, sheet(["sp-0001", "가", "", "x"], ["sp-0002", "나, 다", "", "x"]))
        self.assertEqual((ch, new, err), ([], [], []))

    def test_trailing_cells_dropped_by_sheets(self):
        ch, new, err = a.compare(HEADER, BASE, sheet(["sp-0001", "가", "", "x"], ["sp-0002", "나, 다", "", "x"][:4]))
        self.assertEqual(err, [])

    def test_cell_change(self):
        ch, _, err = a.compare(HEADER, BASE, sheet(["sp-0001", "가", "https://i/a/", "x"], ["sp-0002", "나, 다", "", "x"]))
        self.assertEqual(err, [])
        self.assertEqual(ch, [("sp-0001", "instagram", "", "https://i/a/")])

    def test_protected_change(self):
        _, _, err = a.compare(HEADER, BASE, sheet(["sp-0001", "가", "", "y"], ["sp-0002", "나, 다", "", "x"]))
        self.assertTrue(any("보호 열 source" in e for e in err))

    def test_missing_row(self):
        _, _, err = a.compare(HEADER, BASE, sheet(["sp-0001", "가", "", "x"]))
        self.assertTrue(any("sp-0002" in e and "없어졌다" in e for e in err))

    def test_unknown_and_duplicate_id(self):
        _, _, err = a.compare(HEADER, BASE, sheet(["sp-0001", "가", "", "x"], ["sp-0001", "가", "", "x"],
                                                  ["sp-0002", "나, 다", "", "x"], ["sp-0009", "라", "", "x"]))
        self.assertTrue(any("두 번" in e for e in err))
        self.assertTrue(any("없는 id sp-0009" in e for e in err))

    def test_header_mismatch(self):
        _, _, err = a.compare(HEADER, BASE, [["id", "name"]])
        self.assertEqual(err, ["시트 머리줄이 spaces.csv와 다르다"])

    def test_new_row_gets_next_id_and_quotes_kept(self):
        ch, new, err = a.compare(HEADER, BASE, sheet(["sp-0001", "가", "", "x"], ["sp-0002", "나, 다", "", "x"],
                                                     ["", "라", "", "손으로 추가"], ["", "", "", ""]))
        self.assertEqual(err, [])
        self.assertEqual(len(new), 1)
        text = a.render(HEADER, BASE, ch, new)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(rows[-1]["id"], "sp-0003")
        self.assertEqual(rows[1]["name"], "나, 다")
        self.assertNotIn("\r", text)

    def test_load_sheet_accepts_tool_result(self):
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.json"
            p.write_text(json.dumps({"content": {"values": [["id"], [" sp-0001 "]]}}), encoding="utf-8")
            self.assertEqual(a.load_sheet(p), [["id"], ["sp-0001"]])


if __name__ == "__main__":
    unittest.main()
