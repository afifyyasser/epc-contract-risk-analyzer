"""
Graph Assembly
==============
هنا بيتحول كل حاجة لـ Agent فعلي: عقد + حواف (edges) + منطق توجيه شرطي + حلقة.

بنية الـ Graph:

    START -> load_contract -> split_clauses -> classify_current_clause
                                                        |
                                                        v
                                                verify_if_red
                                                        |
                                          (لسه فيه بنود؟) شرطي
                                          /                    \\
                                classify_current_clause    generate_report -> END
                                     (رجوع للحلقة)

الحلقة دي (classify -> verify -> route -> classify...) هي جوهر الفرق بين
'سكريبت بيلف على list' و'Agent بيدير حالة عبر خطوات متكررة مع تحقق ذاتي'.
كمان بنستخدم Checkpointer (MemorySaver) عشان لو العقد كبير (300+ بند) وحصل
انقطاع، نقدر نكمل من نفس current_index بدل ما نبدأ من الصفر.
"""

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from src.state import AgentState
from src.nodes import (
    load_contract,
    split_clauses,
    classify_current_clause,
    verify_if_red,
    route_after_verification,
)
from src.report import generate_report


def build_graph():
    graph = StateGraph(AgentState)

    # تسجيل العقد
    graph.add_node("load_contract", load_contract)
    graph.add_node("split_clauses", split_clauses)
    graph.add_node("classify_current_clause", classify_current_clause)
    graph.add_node("verify_if_red", verify_if_red)
    graph.add_node("generate_report", generate_report)

    # المسار الخطي الأولي: تحميل ثم تقطيع ثم أول تصنيف
    graph.add_edge(START, "load_contract")
    graph.add_edge("load_contract", "split_clauses")
    graph.add_edge("split_clauses", "classify_current_clause")
    graph.add_edge("classify_current_clause", "verify_if_red")

    # الحافة الشرطية: هنا تحديدًا بتتشكل الحلقة
    graph.add_conditional_edges(
        "verify_if_red",
        route_after_verification,
        {
            "classify_next": "classify_current_clause",  # ارجع للحلقة
            "generate_report": "generate_report",          # انتهت البنود
        },
    )

    graph.add_edge("generate_report", END)

    # Checkpointer: يخزن حالة الـ Agent بعد كل عقدة، يتيح الاستئناف والتتبع
    checkpointer = MemorySaver()
    return graph.compile(checkpointer=checkpointer)
