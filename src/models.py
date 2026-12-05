# ==========================================================
#                   AI MODELS
# ==========================================================

import httpx
from langchain_ollama import ChatOllama

# Qwen3:4b ollama model
# qwen_llm = ChatOllama(model="qwen3:4b", temperature=0, reasoning=False)
# qwen_llm_25 = ChatOllama(
#   model="qwen2.5:3b",
#   temperature=0,
#   num_ctx=3072,
#   num_predict=300,
#   keep_alive="2m",
# )


def build_llm(
    base_url: str, model: str, temperature: float = 0.0, num_ctx: int = 4096
) -> ChatOllama:
    """
    Instanciate remote Ollama model (using Tailscale) after httpx
    verification.
    """

    try:
        resp = httpx.get(f"{base_url.rstrip('/')}/api/tags", timeout=3.0)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise ConnectionError(
            f"Unable to join Ollama on {base_url}. "
            "Check Tailscale connexion ('tailscale status') and if serveur is running..."
        ) from exc

    available_models = [m["name"] for m in resp.json().get("models", [])]
    if model not in available_models and f"{model}:latest" not in available_models:
        raise ValueError(
            f"Model '{model}' unable on {base_url}. Avalaible ones : {available_models}"
        )

    return ChatOllama(
        base_url=base_url,
        model=model,
        temperature=temperature,
        num_ctx=num_ctx,
        num_predict=256,
    )
