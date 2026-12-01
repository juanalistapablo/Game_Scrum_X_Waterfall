"""Definição do modelo LLM, tools, middleware de guardrail e agente LangChain/LangGraph.

Segue diretamente o padrão arquitetural do repositório de referência `guardrail`:
- Carrega variáveis via `.env` (`OPENAI_API_KEY`, `OPENAI_MODEL`)
- Define `@tool` para consulta à árvore de engenharia de prompt e elenco
- Cria o agente com `create_agent` (LangChain 1.0 / LangGraph 1.0) + `OpenAIModerationMiddleware`
- Expõe o objeto compilado `game_master` para uso tanto pelo `langgraph.json` (`langgraph dev`)
  quanto pelo backend do jogo.
"""

from __future__ import annotations

import os
from typing import Optional

from dotenv import load_dotenv

from game.characters import CHARACTERS
from game.models import Methodology
from src.prompt_tree import get_stage_blueprint

load_dotenv()


def build_chat_model(model_name: Optional[str] = None):
    """Instancia o ChatOpenAI seguindo a configuração de ambiente."""
    from langchain_openai import ChatOpenAI

    chosen = model_name or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    kwargs = {"model": chosen}

    # Mantém compatibilidade com modelos da família gpt-5 (como no repo guardrail)
    if chosen.startswith("gpt-5"):
        kwargs.update(
            {
                "output_version": "responses/v1",
                "reasoning": {"effort": "low"},
                "verbosity": "low",
            }
        )
    else:
        kwargs["temperature"] = 0.7

    return ChatOpenAI(**kwargs)


def create_game_master_agent():
    """Cria o agente `game_master` no padrão exato do repositório `guardrail`."""
    from langchain.agents import create_agent
    from langchain.tools import tool
    from langchain_openai.middleware import OpenAIModerationMiddleware

    @tool(description="Consulta o blueprint da árvore de decisão para uma metodologia e etapa do jogo.")
    def consultar_arvore_prompt(methodology: str, stage_index: int) -> str:
        meth = Methodology(methodology.upper())
        bp = get_stage_blueprint(meth, stage_index)
        return (
            f"Etapa: {bp.stage_name} | Personagem sugerido: {bp.suggested_character_id} | "
            f"Objetivo: {bp.objective} | Dilema: {bp.dilemma_pattern}"
        )

    @tool(description="Lista os 7 personagens técnicos disponíveis para entrar em cena no jogo.")
    def listar_personagens_equipe() -> str:
        return "\n".join(
            f"{c.id}: {c.name} ({c.role}) - {c.specialty}" for c in CHARACTERS.values()
        )

    system_prompt = (
        "Você é o Game Master pedagógico do simulador 'Scrum vs. Waterfall'. "
        "Seu papel é criar cases robustos de engenharia de software e conduzir decisões "
        "etapa a etapa com base na árvore de decisão como engenharia de prompt, sempre "
        "mantendo realismo técnico, equilíbrio de trade-offs e foco didático."
    )

    model = build_chat_model()

    return create_agent(
        model=model,
        tools=[consultar_arvore_prompt, listar_personagens_equipe],
        system_prompt=system_prompt,
        middleware=[
            OpenAIModerationMiddleware(
                model="omni-moderation-latest",
                check_input=True,
                check_output=True,
                exit_behavior="end",
            )
        ],
    )


# Objeto exportado para `langgraph.json` (`src/agente.py:game_master`).
# Só instancia automaticamente se OPENAI_API_KEY estiver configurada para não quebrar testes offline.
game_master = None
if os.getenv("OPENAI_API_KEY"):
    try:
        game_master = create_game_master_agent()
    except Exception:
        game_master = None
