import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import nlm_questions as N  # noqa: E402
import preflight as P  # noqa: E402

SAMPLE = """# plan
### กติกา
1. ยิงทีละข้อ

### คำถามที่ 1: รายได้
> **Prompt ยิงถาม NLM:**
> "แยกรายได้ส่วนงาน
> 1) พลาสติก"

---

### คำถามที่ 12: ลูกค้า
> **Prompt ยิงถาม NLM:**
> "ลูกค้ารายใหญ่คือใคร?"

### Key metrics
> ไม่ใช่คำถาม
"""
REAL = N.REPORTS / "TMW" / "TMW_nlm_questions.md"


class Parse(unittest.TestCase):
    def test_ids_text_and_sections(self):
        qs = N.parse(SAMPLE)
        self.assertEqual([q["id"] for q in qs], ["Q1", "Q12"])
        self.assertEqual(qs[0]["q"], "แยกรายได้ส่วนงาน\n1) พลาสติก")
        self.assertEqual(qs[1]["q"], "ลูกค้ารายใหญ่คือใคร?")
        self.assertEqual(qs[0]["layer"], "OWNER")
        self.assertEqual(set(qs[0]), {"id", "layer", "title", "q"})

    def test_duplicate_and_empty(self):
        with self.assertRaises(ValueError):
            N.parse(SAMPLE.replace("คำถามที่ 12", "คำถามที่ 1"))
        with self.assertRaises(ValueError):
            N.parse("### คำถามที่ 3: ว่าง\n> **Prompt ยิงถาม NLM:**\n")

    def test_next_version_never_overwrites(self):
        d = Path(tempfile.mkdtemp())
        (d / "questions_v1.json").write_text("[]", encoding="utf-8")
        (d / "questions_v3.json").write_text("[]", encoding="utf-8")
        self.assertEqual(N.next_path(d).name, "questions_v4.json")

    def test_origin_pattern(self):
        import re
        self.assertTrue(any(re.fullmatch(rx, "TMW_nlm_questions.md") for rx, _ in P.known_patterns("TMW")))

    @unittest.skipUnless(REAL.is_file(), "TMW question set not on this machine")
    def test_tmw_question_set(self):
        qs = N.parse(REAL.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(qs), 22)                 # Q1-15 ThaiVI + Q16-22 AGM (27 Nov 2569); owner may add more
        self.assertEqual([q["id"] for q in qs], ["Q%d" % i for i in range(1, len(qs) + 1)])
        self.assertTrue(all(len(q["q"]) > 100 for q in qs))


if __name__ == "__main__":
    unittest.main()
