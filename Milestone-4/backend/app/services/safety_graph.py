
from typing import TypedDict, Optional

from sqlalchemy import desc

from app.database import SessionLocal
from app.models.analysis import AnalysisHistory
from gemini_service import analyze_with_gemini


# LangGraph is optional because Windows may block ormsgpack DLL
try:
    from langgraph.graph import StateGraph, END
    LANGGRAPH_AVAILABLE = True
except Exception as error:
    print(f"LangGraph unavailable. Using local fallback: {error}")
    LANGGRAPH_AVAILABLE = False


class SafetyState(TypedDict):
    query: str
    ppe_context: str
    document_context: str
    ai_answer: str
    final_answer: str
    valid: bool
    ai_generated: bool


def retrieve_ppe_history():
    db = SessionLocal()

    try:
        records = (
            db.query(AnalysisHistory)
            .order_by(desc(AnalysisHistory.created_at))
            .limit(5)
            .all()
        )

        if not records:
            return "No PPE detection history is available."

        lines = []

        for item in records:
            lines.append(
                f"Analysis ID: {item.id}, "
                f"Filename: {item.filename}, "
                f"People: {item.people_count}, "
                f"Helmets: {item.helmet_count}, "
                f"No helmets: {item.no_helmet_count}, "
                f"Vests: {item.vest_count}, "
                f"Violations: {item.violation_count}"
            )

        return "\n".join(lines)

    finally:
        db.close()


def generate_answer(query, ppe_context, document_context):

    prompt = f"""
You are SafeSight AI, an industrial workplace safety assistant.

User question:
{query}

Recent PPE detection history:
{ppe_context}

Document context:
{document_context}

Instructions:
1. Answer clearly and professionally.
2. Use only supplied detection information.
3. Do not invent safety violations.
4. Provide practical safety recommendations.
5. Never claim certified workplace compliance.
"""

    try:
        answer = analyze_with_gemini(prompt)

        if answer and str(answer).strip():
            return str(answer), True

    except Exception as error:
        print(f"Gemini unavailable: {error}")

    answer = (
        "SafeSight AI - Local Safety Assistant\n\n"
        "Gemini AI is temporarily unavailable.\n\n"
        "PPE Detection History:\n"
        f"{ppe_context}\n\n"
        "Document Context:\n"
        f"{document_context}\n\n"
        "Safety Recommendations:\n"
        "- Ensure workers wear appropriate helmets.\n"
        "- Ensure high-visibility safety vests are used.\n"
        "- Keep workplace walkways clear.\n"
        "- Conduct regular safety inspections.\n\n"
        "Note: These are general recommendations, not "
        "a certified workplace compliance assessment."
    )

    return answer, False


def local_assistant(query, document_context=None):

    ppe_context = retrieve_ppe_history()

    document_context = (
        document_context.strip()
        if document_context
        else "No document context was provided."
    )

    answer, ai_generated = generate_answer(
        query,
        ppe_context,
        document_context
    )

    return {
        "question": query,
        "answer": answer,
        "ppe_context": ppe_context,
        "success": bool(answer),
        "ai_generated": ai_generated
    }


def analyze_query(state):
    return {"query": state["query"].strip()}


def retrieve_ppe_node(state):
    return {"ppe_context": retrieve_ppe_history()}


def retrieve_document_node(state):
    context = state.get("document_context", "").strip()

    if not context:
        context = "No document context was provided."

    return {"document_context": context}


def generate_answer_node(state):
    answer, ai_generated = generate_answer(
        state["query"],
        state["ppe_context"],
        state["document_context"]
    )

    return {
        "ai_answer": answer,
        "ai_generated": ai_generated
    }


def validate_answer_node(state):
    answer = state.get("ai_answer", "").strip()

    return {
        "valid": bool(answer),
        "final_answer": answer or "Unable to generate a response."
    }


safety_graph = None

if LANGGRAPH_AVAILABLE:
    try:
        graph_builder = StateGraph(SafetyState)

        graph_builder.add_node("analyze_query", analyze_query)
        graph_builder.add_node("retrieve_ppe_history", retrieve_ppe_node)
        graph_builder.add_node("retrieve_document_context", retrieve_document_node)
        graph_builder.add_node("generate_answer", generate_answer_node)
        graph_builder.add_node("validate_answer", validate_answer_node)

        graph_builder.set_entry_point("analyze_query")

        graph_builder.add_conditional_edges(
            "analyze_query",
            lambda state: (
                "retrieve"
                if state.get("query", "").strip()
                else "finish"
            ),
            {
                "retrieve": "retrieve_ppe_history",
                "finish": END
            }
        )

        graph_builder.add_edge(
            "retrieve_ppe_history",
            "retrieve_document_context"
        )

        graph_builder.add_edge(
            "retrieve_document_context",
            "generate_answer"
        )

        graph_builder.add_edge(
            "generate_answer",
            "validate_answer"
        )

        graph_builder.add_edge(
            "validate_answer",
            END
        )

        safety_graph = graph_builder.compile()

    except Exception as error:
        print(f"Graph initialization failed. Using local fallback: {error}")
        safety_graph = None


def ask_safety_assistant(
    query: str,
    document_context: Optional[str] = None
):

    if not query or not query.strip():
        return {
            "question": query,
            "answer": "Please enter a question.",
            "ppe_context": "",
            "success": False,
            "ai_generated": False
        }

    if safety_graph is None:
        return local_assistant(query, document_context)

    try:
        initial_state: SafetyState = {
            "query": query,
            "ppe_context": "",
            "document_context": document_context or "",
            "ai_answer": "",
            "final_answer": "",
            "valid": False,
            "ai_generated": False
        }

        result = safety_graph.invoke(initial_state)

        return {
            "question": query,
            "answer": result.get("final_answer", ""),
            "ppe_context": result.get("ppe_context", ""),
            "success": result.get("valid", False),
            "ai_generated": result.get("ai_generated", False)
        }

    except Exception as error:
        print(f"LangGraph execution failed. Using fallback: {error}")
        return local_assistant(query, document_context)
