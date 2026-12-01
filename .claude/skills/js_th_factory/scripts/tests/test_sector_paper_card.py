"""memory.md L36: sector_paper numbers must agree with the bot's summary card (first run read value as kt:
fluting import Q3/2569 came out 1,455.9 kt instead of 102.9)."""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sector_paper as S  # noqa: E402

CARDS = sorted(S.SECTOR_DIR.glob("*_paper-packaging-summary.card.md")) if S.SECTOR_DIR.is_dir() else []
FIN = S.WORK / "UTP" / "report" / "UTP_financials.json"


def card_quarters(text, flow="imports"):
    """'last 8 quarters' table -> {(hs, 'Q3-2569'): (kt, px)}; card quarters are calendar = UTP's own (Dec year end)"""
    sec = text.split("### Thai %s" % flow, 1)[1]
    sec = sec[sec.index("last 8 quarters"):]
    lines = [ln for ln in sec.split("\n") if ln.startswith("|")]
    head = [c.strip() for c in lines[0].strip("|").split("|")]
    hs = [re.match(r"(\d{6}) kt", h).group(1) for h in head if re.match(r"\d{6} kt", h)]
    out = {}
    for ln in lines[2:]:
        c = [x.strip() for x in ln.strip("|").split("|")]
        m = re.fullmatch(r"Q([1-4])-(\d{4})", c[0])
        if not m:
            break
        q = "Q%s-%d" % (m.group(1), int(m.group(2)) + 543)
        for i, h in enumerate(hs):
            kt, px = c[1 + 3 * i], c[3 + 3 * i]
            if kt not in ("", "-"):
                out[(h, q)] = (float(kt.replace(",", "")), float(px.replace(",", "")) if px not in ("", "-") else None)
    return out


@unittest.skipUnless(CARDS and FIN.is_file(), "paper-packaging summary card or UTP financials.json not on this machine")
class AgreesWithCard(unittest.TestCase):
    def test_import_kt_and_price_per_quarter(self):
        card = card_quarters(CARDS[-1].read_text(encoding="utf-8"))
        self.assertGreater(len(card), 20)
        d = S.build("UTP", json.loads(FIN.read_text(encoding="utf-8")), max(q for _, q in card))
        n = 0
        for (hs, q), (kt, px) in card.items():
            got = (d["q"].get("imp_%s_kt" % hs) or {}).get(q)
            if got is None:
                continue
            n += 1
            self.assertAlmostEqual(got["v"], kt, delta=0.051, msg="%s %s kt" % (hs, q))
            if px is not None:
                self.assertAlmostEqual(d["q"]["imp_%s_px" % hs][q]["v"], px, delta=0.0051, msg="%s %s THB/kg" % (hs, q))
        self.assertGreater(n, 20)


if __name__ == "__main__":
    unittest.main()
