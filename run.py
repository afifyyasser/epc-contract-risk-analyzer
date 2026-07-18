"""
Contract Risk Agent - Entry Point
==================================
الاستخدام:
    ollama serve &            (لو مش شغال بالفعل)
    python run.py data/sample_contract.txt
"""

import os
import sys

from src.graph import build_graph


def main():
    if len(sys.argv) < 2:
        print("الاستخدام: python run.py data/Terms-and-Conditions.pdf")
        sys.exit(1)

    contract_path = sys.argv[1]
    red_flags_path = os.path.join(os.path.dirname(__file__), "config", "red_flags_reference.json")

    agent = build_graph()

    initial_state = {
        "contract_path": contract_path,
        "red_flags_path": red_flags_path,
    }

    # thread_id يحدد "جلسة" هذا العقد تحديدًا في الـ Checkpointer،
    # لو حبيت تكمل نفس التحليل بعد انقطاع، استخدم نفس الـ thread_id.
    config = {"configurable": {"thread_id": f"contract-{os.path.basename(contract_path)}"}}

    print(f"🚀 بدء تحليل: {contract_path}\n")

    final_state = None
    for step in agent.stream(initial_state, config=config, stream_mode="values"):
        final_state = step
        if "current_index" in step and "clauses" in step and step["clauses"]:
            idx = min(step["current_index"], len(step["clauses"]))
            print(f"   ⏳ التقدم: {idx}/{len(step['clauses'])} بند")

    out_dir = os.path.dirname(os.path.abspath(contract_path))
    md_path = os.path.join(out_dir, "risk_report2.md")
    json_path = os.path.join(out_dir, "risk_report2.json")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write(final_state["report_md"])
    with open(json_path, "w", encoding="utf-8") as f:
        f.write(final_state["report_json"])

    print(f"\n✅ التقرير جاهز:\n   - {md_path}\n   - {json_path}")


if __name__ == "__main__":
    main()