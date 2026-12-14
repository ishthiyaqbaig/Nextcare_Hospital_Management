"""Generate the default role/module authorization inventory from source of truth."""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROLES_SOURCE = (ROOT / "backend/apps/iam/constants.py").read_text(encoding="utf-8")
SEED_SOURCE = (ROOT / "backend/apps/iam/management/commands/seed_demo.py").read_text(encoding="utf-8")
MODULE_SOURCE = (ROOT / "frontend/src/features/modules/moduleRegistry.ts").read_text(encoding="utf-8")
URL_SOURCE = (ROOT / "backend/config/urls.py").read_text(encoding="utf-8")

roles = re.findall(r'\("(R-\d{2})", "([^"]+)", "[^"]*"\)', ROLES_SOURCE)
role_codes = [code for code, _ in roles]
role_names = dict(roles)

module_pattern = re.compile(
    r'code: "([A-Z]+)",\s*name: "([^"]+)",\s*description: "([^"]+)",'
    r'\s*portalSlug: "([^"]+)",\s*screens: \[([^\]]*)\],'
    r'\s*integration: "([^"]+)",\s*sourceNote:\s*(.*?)\n\s*\},',
    re.S,
)
modules = []
for match in module_pattern.finditer(MODULE_SOURCE):
    code, name, description, portal, screens_text, integration, note_text = match.groups()
    screens = re.findall(r'"([^"]+)"', screens_text)
    note = " ".join(re.findall(r'"([^"]*)"', note_text))
    modules.append({
        "code": code,
        "name": name,
        "description": description,
        "portal": portal,
        "screens": screens,
        "integration": integration,
        "note": note,
    })

if len(modules) != 44 or len(role_codes) != 16:
    raise SystemExit(f"Expected 44 modules and 16 roles; found {len(modules)} and {len(role_codes)}")

app_by_module = {
    "ADM": "administration", "IAM": "iam", "PAT": "patients", "APT": "appointments",
    "QUE": "appointments", "OPD": "opd", "EMR": "emr", "RX": "prescriptions",
    "ER": "emergency", "IPD": "ipd", "BED": "beds", "NUR": "nursing", "ICU": "icu",
    "OT": "operation_theatre", "MAT": "maternity", "LAB": "laboratory", "RAD": "radiology",
    "PHM": "prescriptions", "BBK": "blood_bank", "BIL": "billing", "PAY": "payments",
    "INS": "insurance", "GOV": "government_schemes", "FIN": "finance", "HR": "hr",
    "ATT": "attendance", "PRL": "payroll", "PRO": "procurement", "INV": "inventory",
    "AST": "assets", "HSK": "housekeeping", "DIE": "dietary", "CSSD": "cssd",
    "AMB": "ambulance", "MOR": "mortuary", "POR": "patients", "TEL": "telemedicine",
    "COM": "notifications", "RUR": "rural_healthcare", "MRD": "medical_records",
    "QLT": "quality", "RPT": "reporting", "WEB": "website", "SYS": "audit",
}
prefix_by_app = {
    app: prefix for prefix, app in re.findall(
        r'path\(\s*"api/v1/([^\"]*)",\s*include\("apps\.([a-z_]+)\.urls', URL_SOURCE
    )
}
prefix_by_app = {app: f"/api/v1/{prefix}" for app, prefix in prefix_by_app.items()}
prefix_by_app.update({
    "appointments": "/api/v1/appointments", "website": "/api/v1/website",
    "blood_bank": "/api/v1/blood-bank", "audit": "/api/v1/audit",
})

binding_source = SEED_SOURCE.split("role_perm_matrix = [", 1)[1].split("\n        ]", 1)[0]
binding_pattern = re.compile(
    r'\("(R-\d{2})",\s*\("(FR-[A-Z]+)",\s*"([^"]+)",\s*PermissionAction\.([A-Z_]+)\),\s*ScopeType\.([A-Z_]+)\)'
)
bindings: dict[tuple[str, str], set[str]] = defaultdict(set)
for role, module_code, resource, action, scope in binding_pattern.findall(binding_source):
    bindings[(role, module_code.removeprefix("FR-"))].add(f"{resource}:{action.lower()}:{scope.lower()}")

role_columns = [f"{code} {role_names[code]}" for code in role_codes]
headers = [
    "Module ID", "Module", "Backend permission code", "Workspace ID", "Module route",
    "Navigation group", "Submodules", "Canonical API endpoints", "Frontend status",
    "Backend route status", "Missing frontend functionality", "Dependent workflows",
    *role_columns,
]
dependent = {
    "ER": "IPD admission; BED allocation; ambulance dispatch; NUR handoff",
    "IPD": "ER disposition; BED allocation/transfer; NUR care; billing; HSK discharge cleaning",
    "BED": "IPD admission/transfer/discharge; HSK cleaning state",
    "OT": "IPD/OPD clinical plan; INV consumables; billing charges; recovery/NUR handoff",
    "MAT": "PAT mother/newborn identity; NUR postnatal care; BBK policy-gated requests",
    "GOV": "INS claim documentation; BIL/PAY/FIN scheme financial records",
    "PRO": "INV goods receipt/stock; FIN/AP handoff",
    "INV": "PRO receipts; PHM dispensing; OT/LAB/CSSD departmental stock",
    "TEL": "APT availability; OPD/EMR encounter; RX prescription; billing; no external video-provider success",
    "RUR": "PAT assisted registration; APT/referral; TEL assisted requests; payment and village reports",
    "MRD": "PAT identity; EMR/IPD records; authorized release; audit/retention",
    "QLT": "Incident/grievance lifecycle; CAPA; infection control; audit/reporting",
}

out = ROOT / "docs/integration/ROLE_MODULE_ACTION_MATRIX.csv"
with out.open("w", newline="", encoding="utf-8-sig") as stream:
    writer = csv.writer(stream)
    writer.writerow(headers)
    for module in modules:
        code = module["code"]
        app = app_by_module[code]
        prefix = prefix_by_app.get(app, f"/api/v1/{app.replace('_', '-')}")
        route_file = ROOT / f"backend/apps/{app}/urls.py"
        paths = re.findall(r'path\(\s*"([^"]+)"', route_file.read_text(encoding="utf-8")) if route_file.exists() else []
        endpoints = "; ".join(prefix.rstrip("/") + "/" + path for path in paths) or prefix + "/"
        if code == "WEB":
            endpoints = "/api/v1/website/ (public read APIs; frozen page source)"
        if code == "PHM":
            endpoints = "/api/v1/prescriptions/; /api/v1/pharmacy/queue/; /api/v1/pharmacy/prescriptions/{id}/dispense/; /api/v1/pharmacy/prescriptions/{id}/history/"
        if code == "QUE":
            endpoints = "/api/v1/queue/"
        if code == "POR":
            endpoints = "/api/v1/patient/"
        if code == "SYS":
            endpoints = "/api/v1/audit/; /api/v1/backup/"
        cells = []
        permission_code = f"FR-{code}"
        for role in role_codes:
            items = sorted(bindings.get((role, code), set()))
            cells.append("; ".join(items) if items else "No default seed binding")
        route = f"/portal/{module['portal']}/modules/{code}"
        if code == "WEB":
            route = "/portal/public-website/modules/WEB"
        note = module["note"] or module["description"]
        if module["integration"] == "demo":
            note = f"Replace local-only demo; {note}"
        if code == "MOR":
            note = "Backend-only by approved scope; no dashboard route"
        writer.writerow([
            code, module["name"], permission_code, module["portal"], route,
            module["portal"], "; ".join(module["screens"]), endpoints,
            module["integration"], "Backend route registered" if app in prefix_by_app else "Verify route",
            note, dependent.get(code, "See cross-module workflow verification"), *cells,
        ])

print(f"Wrote {len(modules)} module rows × {len(role_codes)} role columns to {out}")
