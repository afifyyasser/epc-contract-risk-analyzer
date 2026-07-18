"""
Report Generation Node
=======================
"""

import json
from src.state import AgentState

RISK_ICON = {"red": "🔴", "yellow": "🟡", "green": "🟢"}
RISK_ORDER = {"red": 0, "yellow": 1, "green": 2}


def generate_report(state: AgentState) -> dict:
    assessments = state["assessments"]
    sorted_assessments = sorted(assessments, key=lambda a: RISK_ORDER.get(a["risk_level"], 3))

    red_count = sum(1 for a in assessments if a["risk_level"] == "red")
    yellow_count = sum(1 for a in assessments if a["risk_level"] == "yellow")
    green_count = sum(1 for a in assessments if a["risk_level"] == "green")
    verified_red_count = sum(
        1 for a in assessments if a["risk_level"] == "red" and a.get("verified")
    )

    lines = [
        f"# تقرير تحليل مخاطر العقد: {state['contract_name']}",
        "",
        f"**إجمالي البنود المحللة:** {len(assessments)}  ",
        f"**🔴 خطر مرتفع (بعد التحقق):** {red_count}  |  "
        f"**🟡 يحتاج مراجعة:** {yellow_count}  |  **🟢 قياسي:** {green_count}",
        f"**عدد البنود الحمراء التي خضعت لمراجعة ناقد ثانٍ:** {verified_red_count}",
        "",
        "| البند | العنوان | الخطورة | السبب | ملاحظة التحقق | التوصية |",
        "|---|---|---|---|---|---|",
    ]

    for a in sorted_assessments:
        icon = RISK_ICON.get(a["risk_level"], "⚪")
        title_clean = a["clause_title"].replace(f"CLAUSE {a['clause_id']} - ", "")
        lines.append(
            f"| {a['clause_id']} | {title_clean} | {icon} {a['risk_level']} | "
            f"{a['reasoning']} | {a.get('verification_note', '')} | {a['recommendation']} |"
        )

    report_md = "\n".join(lines)
    report_json = json.dumps(assessments, ensure_ascii=False, indent=2)

    return {"report_md": report_md, "report_json": report_json}
