
from typing import TypedDict, Optional

from sqlalchemy import desc
from langgraph.graph import StateGraph, END

from app.database import SessionLocal
from app.models.analysis import AnalysisHistory
from gemini_service import analyze_with_gemini


class SafetyState(TypedDict):
    query: str
    ppe_context: str
    document_context: str
    ai_answer: str
    final_answer: str
    valid: bool
    ai_generated: bool


# STEP 1: Analyze user query
def analyze_query(state: SafetyState):
    query = state["query"].strip()

    return {"query": query}


# STEP 2: Retrieve recent PPE detection history
def retrieve_ppe_history(state: SafetyState):
    db = SessionLocal()

    try:
        records = (
            db.query(AnalysisHistory)
            .order_by(desc(AnalysisHistory.created_at))
            .limit(5)
            .all()
        )

        if not records:
            context = "No PPE detection history is available."

        else:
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

            context = "\n".join(lines)

        return {"ppe_context": context}

    finally:
        db.close()


# STEP 3: Retrieve supplied document context
def retrieve_document_context(state: SafetyState):
    context = state.get("document_context", "").strip()

    if not context:
        context = "No document context was provided."

    return {"document_context": context}


# STEP 4: Generate answer using Gemini or local fallback
def generate_answer(state: SafetyState):

    prompt = f"""
You are SafeSight AI, an industrial workplace safety assistant.

User question:
{state['query']}

Recent PPE detection history:
{state['ppe_context']}

Document context:
{state['document_context']}

Instructions:
1. Answer clearly and professionally.
2. Use only the supplied detection information.
3. Do not invent safety violations.
4. Provide practical workplace safety recommendations.
5. Never claim certified workplace compliance.
"""

    try:
        answer = analyze_with_gemini(prompt)

        return {
            "ai_answer": answer,
            "ai_generated": True
        }

    except Exception as error:

        print(f"Gemini unavailable: {error}")

        answer = (
            "SafeSight AI - Local Safety Assistant\n\n"
            "Gemini AI is temporarily unavailable.\n\n"
            "PPE Detection History:\n"
            f"{state['ppe_context']}\n\n"
            "Document Context:\n"
            f"{state['document_context']}\n\n"
            "Safety Recommendations:\n"
            "- Ensure workers wear appropriate helmets.\n"
            "- Ensure high-visibility safety vests are used.\n"
            "- Keep workplace walkways clear.\n"
            "- Conduct regular workplace safety inspections.\n\n"
            "Note: These are general recommendations, not "
            "a certified workplace compliance assessment."
        )

        return {
            "ai_answer": answer,
            "ai_generated": False
        }


# STEP 5: Validate generated response
def validate_answer(state: SafetyState):
    answer = state.get("ai_answer", "").strip()

    if not answer:
        return {
            "valid": False,
            "final_answer": "Unable to generate a response."
        }

    return {
        "valid": True,
        "final_answer": answer
    }


# Conditional routing
def route_after_validation(state: SafetyState):
    return "finish"


# Build LangGraph workflow
graph_builder = StateGraph(SafetyState)

graph_builder.add_node("analyze_query", analyze_query)
graph_builder.add_node("retrieve_ppe_history", retrieve_ppe_history)
graph_builder.add_node("retrieve_document_context", retrieve_document_context)
graph_builder.add_node("generate_answer", generate_answer)
graph_builder.add_node("validate_answer", validate_answer)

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

graph_builder.add_conditional_edges(
    "validate_answer",
    route_after_validation,
    {
        "finish": END
    }
)

safety_graph = graph_builder.compile()


# Main function called by FastAPI
def ask_safety_assistant(
    query: str,
    document_context: Optional[str] = None
):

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
