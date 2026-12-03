"""Validate NextCare repository documentation links and canonical 44-module register."""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTER_PATH = ROOT / "docs" / "module_register.csv"

EXPECTED_SECTIONS = set(range(9, 53))
LINK_PATTERN = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def validate_module_register() -> list[str]:
    errors: list[str] = []
    if not REGISTER_PATH.exists():
        return [f"Missing module register: {REGISTER_PATH}"]

    with REGISTER_PATH.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    if len(rows) != 44:
        errors.append(f"Expected 44 module rows, found {len(rows)}")

    sections: set[int] = set()
    module_ids: set[str] = set()
    portal_indexes: set[int] = set()

    for row in rows:
        sec = int(row["frd_section"])
        mod_id = row["module_id"].strip()
        p_idx = int(row["v4_portal_index"])
        prio = row["demo_priority"].strip()

        if sec in sections:
            errors.append(f"Duplicate FRD section: {sec}")
        sections.add(sec)

        if mod_id in module_ids:
            errors.append(f"Duplicate module_id: {mod_id}")
        module_ids.add(mod_id)

        if prio not in {"P0", "P1", "P2"}:
            errors.append(f"Invalid demo_priority '{prio}' for {mod_id}")

        if not (0 <= p_idx <= 23):
            errors.append(f"Portal index out of range (0..23): {p_idx} for {mod_id}")
        portal_indexes.add(p_idx)

        if sec == 44 and mod_id != "FR-POR":
            errors.append(f"Section 44 must use canonical module_id FR-POR, got {mod_id}")

    missing_sections = sorted(EXPECTED_SECTIONS - sections)
    if missing_sections:
        errors.append(f"Missing FRD sections: {missing_sections}")

    return errors


def validate_markdown_links() -> list[str]:
    errors: list[str] = []
    md_files = [
        ROOT / "README.md",
        ROOT / "AGENTS.md",
        ROOT / "MEMBER_A.md",
        ROOT / "MEMBER_B.md",
        ROOT / "docs" / "design" / "README.md",
        ROOT / "docs" / "requirements" / "README.md",
        ROOT / "docs" / "runbooks" / "setup.md",
        ROOT / "docs" / "runbooks" / "verification.md",
        ROOT / "contracts" / "openapi" / "README.md",
        ROOT / "contracts" / "events" / "README.md",
        ROOT / "prompts" / "shared" / "session_start.md",
    ]
    for md_path in md_files:
        if not md_path.exists():
            errors.append(f"Missing expected markdown file: {md_path.relative_to(ROOT)}")
            continue
        text = md_path.read_text(encoding="utf-8")
        for match in LINK_PATTERN.finditer(text):
            target = match.group(1).strip()
            if not target or target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_no_anchor = target.split("#", 1)[0]
            resolved = (md_path.parent / target_no_anchor).resolve()
            if not resolved.exists():
                errors.append(
                    f"Broken link in {md_path.relative_to(ROOT)}: {target} -> {resolved}"
                )
    return errors


def main() -> int:
    errors = validate_module_register() + validate_markdown_links()
    if errors:
        print("VALIDATION FAILED:")
        for err in errors:
            print(f" - {err}")
        return 1
    print("VALIDATION PASSED: 44-module register (FRD 9-52, FR-POR canonical) and documentation links verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
