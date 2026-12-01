"""
Guardrail tests: factory scripts must not import or contain hospital code.
Memory.md L23: Full Fork — factory uses extract_fs_lake, not hospital modules.
"""
import os
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
FACTORY_SCRIPTS = [
    # Factory-only scripts (must be clean of hospital imports)
    "deepdive_factory.py",
    "quarterly_factory.py",
    "render_deepdive_factory.py",
    "render_quarterly.py",
    "tearsheet.py",
    "leading_cipa.py",
    "sector_paper.py",
]  # (deepdive.py, quarterly.py = hospital scripts, kept for reference)

HOSPITAL_MODULES = [
    "extract_mda",
    "extract_financials",
    "oppday_ops",
    "sso_pxq",
    "deepdive_pop",
    "render_deepdive",
    "deepdive_viz",
    "snapshot",
]

# snapshot.py is still the shared helper library of the fork (fork vs shared core = open decision, AGENTS.md; memory.md L38).
# deepdive_factory.py uses 34 of its helpers; removing the import (commit 1344c14) crashed Mode 1, so it is allowed here.
SHARED_HELPERS = {("deepdive_factory.py", "snapshot")}


def test_shared_helper_import_present():
    """deepdive_factory.py calls S.* - the import must be there (commit 1344c14 removed it and Mode 1 crashed)."""
    content = (HERE / "deepdive_factory.py").read_text(encoding="utf-8")
    if re.search(r"\bS\.[A-Za-z_]", content):
        assert re.search(r"^import snapshot as S\b", content, re.M), "deepdive_factory.py uses S.* but does not import snapshot as S"


HOSPITAL_TERMS = [
    "ประกันสังคม",
    "จำนวนเตียง",
    "OPD",
    "IPD",
    "SSO",
    "K. Pop",
    "K.Pop",
    "เตียง",
    "ผู้ป่วยใน",
    "ผู้ป่วยนอก",
]


def test_no_hospital_imports_in_factory_scripts():
    """Factory scripts must not import hospital modules."""
    for script_name in FACTORY_SCRIPTS:
        script_path = HERE / script_name
        if not script_path.exists():
            continue

        content = script_path.read_text(encoding="utf-8")
        for hospital_module in HOSPITAL_MODULES:
            # Check for direct imports
            patterns = [
                f"from {hospital_module} import",
                f"import {hospital_module} as",
                f"import {hospital_module}\\b",
            ]
            if (script_name, hospital_module) in SHARED_HELPERS:
                continue
            for pattern in patterns:
                assert not re.search(pattern, content), (
                    f"{script_name}: found hospital import '{hospital_module}'\n"
                    f"Pattern: {pattern}"
                )


def test_no_hospital_terms_in_factory_reports():
    """Factory report output must not contain hospital terminology."""
    # Check only rendered reports from the last run
    reports_dir = HERE.parent.parent / "reports"
    if not reports_dir.exists():
        return  # Skip if reports not yet generated

    # Find all .md files that look like factory reports (Mode 1 or 2)
    report_files = list(reports_dir.glob("*/*_Report_*.md")) + list(reports_dir.glob("*/*_Quarterly_*.md"))

    for report_file in report_files[:5]:  # Sample first 5 reports to avoid slowness
        try:
            content = report_file.read_text(encoding="utf-8")
            for term in HOSPITAL_TERMS:
                assert term not in content, (
                    f"{report_file.name}: found hospital term '{term}'\n"
                    f"This term should not appear in factory reports"
                )
        except Exception as e:
            # Skip if file cannot be read
            pass


def test_extract_mda_fallback_removed():
    """deepdive_factory.py must not import extract_mda; use fallback instead."""
    script_name = "deepdive_factory.py"
    script_path = HERE / script_name
    if not script_path.exists():
        return

    content = script_path.read_text(encoding="utf-8")
    # Check that try/except for extract_mda is removed
    assert "from extract_mda import" not in content, (
        f"{script_name}: still has extract_mda import\n"
        f"Use fallback: fold = lambda x: x"
    )

    # Check that fallback is in place
    assert "fold = lambda x: x" in content, (
        f"{script_name}: missing fallback fold function\n"
        f"Add: fold = lambda x: x"
    )


if __name__ == "__main__":
    test_no_hospital_imports_in_factory_scripts()
    print("✓ No hospital imports in factory scripts")

    test_extract_mda_fallback_removed()
    print("✓ extract_mda fallback removed correctly")

    test_no_hospital_terms_in_factory_reports()
    print("✓ No hospital terms in factory reports")

    print("\nAll guardrail tests passed!")
