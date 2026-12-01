r"""run_profile.py - quality class (lite | medium | full) for one report run, chosen BEFORE the AI steps.

The class decides which AI-heavy steps run (S3 NotebookLM, S6 writers, S7 fix rounds, S8 gates). Script-only checks
(preflight, tie-out, check, check_workbook, valuation guard) run in every class - they cost no tokens.

    recommend(mode, pack, cfg)  -> {"profile", "reasons"}   pure: testable
    choose(requested, rec)      -> {"profile", "recommended", "reasons", "warning"}
    plan_text(choice)           -> printable step plan

Triggers are owner settings in js_config.json "profiles" (draft until the owner approves them):
    gpm_pt            |GPM change| in points (0.03 = 3 pt) vs previous quarter or same quarter last year -> medium
    escalate_codes    INTEGRITY codes that force medium (default none)
Kill criteria (thesis_kpi in the quarterly data pack): Breached -> full, Watch -> medium.
"manual" criteria never escalate (they have no number); they are listed as a reminder.
"""
import json
from pathlib import Path

ORDER = ("lite", "medium", "full")
DEFAULTS = {"gpm_pt": 0.03, "escalate_codes": []}

STEPS = {
    "lite": [
        ("S3 NotebookLM", "ข้าม — ใช้ nlm_brief.md เดิม (ถ้า lake มีเอกสารใหม่หลังรอบก่อน ให้ขึ้นเป็น medium)"),
        ("S6 writers", "writer เดียว อ่านเฉพาะ data pack ของไตรมาส + thesis.md + external.items"),
        ("S7 check", "check จน CLEAN แล้ว render ครั้งเดียว"),
        ("S8 gates", "ไม่มี"),
    ],
    "medium": [
        ("S3 NotebookLM", "ถามเฉพาะประเด็นที่ทำให้ขึ้นเป็น medium (ดู reasons) ไม่เกิน 3 ข้อ"),
        ("S6 writers", "writer เดียว อ่าน input ครบครั้งเดียว เขียนตามลำดับ A -> B -> C -> P (ไม่ใช้ lanes ขนาน)"),
        ("S7 check", "check จน CLEAN แล้ว render ครั้งเดียว"),
        ("S8 gates", "critic + omission แก้ 1 รอบ"),
    ],
    "full": [
        ("S3 NotebookLM", "ชุดคำถามของเจ้าของ + question bank (ถามเฉพาะที่ digest ไม่มี)"),
        ("S6 writers", "writer เดียว อ่าน input ครบครั้งเดียว เขียนตามลำดับ A -> B -> C -> P (ไม่ใช้ lanes ขนาน)"),
        ("S7 check", "check จน CLEAN แล้ว render"),
        ("S8 gates", "critic + omission (+ premortem เมื่อ thesis ใหม่หรือ kill criterion Breached) แก้ 1 รอบ"),
    ],
}


def load_cfg(js_config=None):
    """profiles block of js_config.json merged over DEFAULTS"""
    cfg = dict(DEFAULTS)
    if js_config is None:
        p = Path(__file__).resolve().parent.parent / "js_config.json"
        js_config = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    cfg.update((js_config or {}).get("profiles") or {})
    return cfg


def _up(cur, new):
    return new if ORDER.index(new) > ORDER.index(cur) else cur


def recommend(mode, pack=None, cfg=None):
    """mode 'annual' -> full. mode 'quarterly' -> from the quarterly data pack (quarterly.py data)."""
    cfg = cfg or dict(DEFAULTS)
    if mode == "annual":
        return {"profile": "full", "reasons": ["Mode 1 annual / initial coverage = full เสมอ"]}
    if not pack:
        return {"profile": "full", "reasons": ["ยังไม่มี quarterly data pack — รัน `data` ก่อน; ระหว่างนี้ถือเป็น full"]}
    prof, why = "lite", []

    kpi = pack.get("thesis_kpi") or {}
    crit = kpi.get("criteria") or []
    if not crit:
        prof = _up(prof, "medium")
        why.append("ไม่มี kill criteria ให้สคริปต์ประเมิน (%s_kill_criteria.json) -> medium" % pack.get("ticker", "<T>"))
    elif not kpi.get("approved"):
        prof = _up(prof, "medium")
        why.append("kill criteria ยังเป็นร่าง (approved: false) -> medium")
    for c in crit:
        st = c.get("status")
        if st == "Breached":
            prof = _up(prof, "full")
            why.append("%s Breached: %s -> full" % (c.get("id"), c.get("text", "")[:80]))
        elif st == "Watch":
            prof = _up(prof, "medium")
            why.append("%s Watch: %s -> medium" % (c.get("id"), c.get("text", "")[:80]))
    manual = [c.get("id") for c in crit if c.get("status") == "manual"]

    gp = next((h for h in pack.get("headline") or [] if h.get("id") == "gpm"), None)
    lim = float(cfg.get("gpm_pt", DEFAULTS["gpm_pt"]))
    if gp:
        for k, name in (("qoq_pt", "QoQ"), ("yoy_pt", "YoY")):
            v = gp.get(k)
            if v is not None and abs(v) >= lim:
                prof = _up(prof, "medium")
                why.append("GPM %s %+.1f pt (เกณฑ์ %.1f pt) -> medium" % (name, v * 100, lim * 100))

    codes = set(cfg.get("escalate_codes") or [])
    for x in pack.get("integrity") or []:
        if x.get("code") in codes:
            prof = _up(prof, "medium")
            why.append("INTEGRITY %s -> medium" % x.get("code"))

    if not why:
        why.append("ไม่มี kill criterion Breached/Watch และ GPM เปลี่ยนน้อยกว่า %.1f pt -> lite" % (lim * 100))
    if manual:
        why.append("เตือน: %s เป็นเกณฑ์ manual — เจ้าของประเมินเองทุกไตรมาส (ไม่ใช้เลื่อนชั้น)" % ", ".join(manual))
    return {"profile": prof, "reasons": why}


def choose(requested, rec):
    """requested = auto | lite | medium | full. The owner may go below the recommendation: warn, never block."""
    req = (requested or "auto").lower()
    prof = rec["profile"] if req == "auto" else req
    if prof not in ORDER:
        raise ValueError("profile must be auto, lite, medium or full")
    warn = None
    if ORDER.index(prof) < ORDER.index(rec["profile"]):
        warn = "เลือก %s ต่ำกว่าที่แนะนำ (%s) — เป็นการตัดสินของเจ้าของ บันทึกไว้ในไฟล์ profile" % (prof, rec["profile"])
    return {"profile": prof, "requested": req, "recommended": rec["profile"], "reasons": rec["reasons"], "warning": warn}


def plan_text(choice):
    L = ["RUN CLASS: %s  (recommended %s%s)" % (choice["profile"].upper(), choice["recommended"],
                                               "" if choice["requested"] == "auto" else ", requested " + choice["requested"])]
    L += ["  reason: " + r for r in choice["reasons"]]
    if choice.get("warning"):
        L.append("  WARNING: " + choice["warning"])
    L.append("  steps (script checks run in every class):")
    L += ["    %-14s %s" % (s, d) for s, d in STEPS[choice["profile"]]]
    return "\n".join(L)


def save(path, choice, extra=None):
    d = dict(choice)
    d["steps"] = [{"step": s, "do": t} for s, t in STEPS[choice["profile"]]]
    d.update(extra or {})
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return path
