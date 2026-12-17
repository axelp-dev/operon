"""
LLM calls tools and helpers
"""

from typing import cast

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

from src.library.state import ArticleEvaluation, QueryBatch


def generate_llm_queries(
    llm: ChatOllama,
    context: str,
    accepted_articles: list[dict],
    seen_queries: list[str],
    query_prompt: str = "",
    n_queries: int = 3,
) -> list[str]:
    """Asks LLM to build relevant queries from extracted keywords"""

    summaries = [
        f"- {art['title']} (keywords: {', '.join(art['evaluation'].get('keywords', []))})"
        for art in accepted_articles
        if art.get("evaluation") and art["evaluation"]["score"] >= 4
    ]
    if not summaries:
        summaries = [
            f"- {art['title']} (keywords: {', '.join(art['evaluation'].get('keywords', []))})"
            for art in accepted_articles
            if art.get("evaluation")
        ]

    seen_block = (
        "\n".join(f"- {q}" for q in seen_queries) if seen_queries else "None yet."
    )

    instructions = query_prompt.strip() or context
    prompt = (
        f"Based on these relevant articles we just found:\n"
        f"{chr(10).join(summaries[:8])}\n\n"
        f"Already executed queries (DO NOT repeat or make trivial variations of these):\n"
        f"{seen_block}\n\n"
        f"Generate {n_queries} new distinct Boolean search queries."
    )

    planner_llm = llm.with_structured_output(QueryBatch)
    res = planner_llm.invoke(
        [
            SystemMessage(content=f"{context}\n\n{instructions}".strip()),
            HumanMessage(content=prompt),
        ]
    )
    batch = QueryBatch.model_validate(res) if isinstance(res, dict) else res

    seen_norm = {q.strip().lower() for q in seen_queries}
    return [q.strip() for q in batch.queries if q.strip().lower() not in seen_norm]


def parse_article(
    llm: ChatOllama,
    context: str,
    article_str: str,
    evaluation_prompt: str = "",
) -> ArticleEvaluation:
    """Parse article using Ollama and return ArticleEvaluation object"""
    evaluator_llm = llm.with_structured_output(ArticleEvaluation)

    system_content = f"{context}\n\n{evaluation_prompt}".strip()
    messages = [
        SystemMessage(content=system_content),
        HumanMessage(content=f"Evaluate this article metadata:\n{article_str[:3000]}"),
    ]

    eval = evaluator_llm.invoke(messages)
    if isinstance(eval, dict):
        return ArticleEvaluation.model_validate(eval)
    return cast(ArticleEvaluation, eval)
