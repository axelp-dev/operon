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
    n_queries: int = 3,
) -> list[str]:
    """Asks LLM to build relevent queries from extracted keywords"""

    summaries = [
        f"- {art['title']} (keywords: {', '.join(art['evaluation']['keywords'])})"
        for art in accepted_articles
        if art.get("evaluation") and art["evaluation"]["score"] >= 4
    ]
    if not summaries:
        summaries = [
            f"- {art['title']}" for art in accepted_articles if art.get("evaluation")
        ]
    prompt = f"""Based on these relevant articles we just found:
{chr(10).join(summaries[:8])}

Generate {n_queries} distinct Boolean search queries for PubMed to discover MORE articles on this topic.

STRICT RULES:
1. EVERY query MUST follow this exact template with parentheses around both sides:
   (term1 OR term2) AND (term3 OR term4)
2. Use ONLY real, complete English scientific words (e.g., "admixture", "ancestry", "haplogroup", "migration"). NEVER invent abbreviations like "POP GENO" or put a category header in ALL CAPS before AND.
3. Do NOT use field prefixes like TITLE: or ABSTRACT:.
4. Keep each OR-group to 2 or 3 terms maximum.
5. Do NOT repeat these queries: {seen_queries}

Good example: (Madagascar OR Malagasy) AND (admixture OR ancestry)
Good example: (Austronesian OR Bantu) AND ("Indian Ocean" OR migration)
Bad example: HUMAN POP GENO AND (Madagascar OR Malagasy)
"""
    planner_llm = llm.with_structured_output(QueryBatch)
    res = planner_llm.invoke(
        [
            SystemMessage(content=context),
            HumanMessage(content=prompt),
        ]
    )
    batch = QueryBatch.model_validate(res) if isinstance(res, dict) else res

    seen_norm = {q.strip().lower() for q in seen_queries}
    return [q.strip() for q in batch.queries if q.strip().lower() not in seen_norm]


def parse_article(llm: ChatOllama, context: str, article_str: str) -> ArticleEvaluation:
    """Parse article using Ollama and return ArticleEvaluation
    object"""
    # Devine output format - ArticleEvaluation
    # evaluator_llm = qwen_llm.with_structured_output(ArticleEvaluation)
    evaluator_llm = llm.with_structured_output(ArticleEvaluation)
    # Build prompt using CONTEXT and article_str content
    messages = [
        SystemMessage(content=context),
        HumanMessage(content=f"Evaluate this article metadata:\n{article_str[:3000]}"),
    ]
    # Call the llm
    eval = evaluator_llm.invoke(messages)
    if isinstance(eval, dict):
        return ArticleEvaluation.model_validate(eval)
    return cast(ArticleEvaluation, eval)
