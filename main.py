"""Ponto de entrada de terminal (CLI) do jogo Scrum vs. Waterfall.

Se OPENAI_API_KEY estiver configurada no `.env` e as dependências instaladas,
usa automaticamente o provedor de IA (LangGraph). Caso contrário, usa a árvore estática.
"""

from game.cli import TerminalGameUI
from game.engine import GameEngine
from game.providers.ai_provider import AIScenarioProvider, is_ai_environment_ready
from game.providers.static_provider import StaticDecisionTreeProvider


def main() -> None:
    if is_ai_environment_ready():
        print("[MODO IA LANGGRAPH ATIVO] Cenários e perguntas serão gerados dinamicamente pela IA.")
        provider = AIScenarioProvider()
    else:
        print("[MODO ESTÁTICO] Configure OPENAI_API_KEY no .env para jogar com IA LangGraph.")
        provider = StaticDecisionTreeProvider()

    engine = GameEngine(provider=provider)
    ui = TerminalGameUI(engine=engine)
    ui.run()


if __name__ == "__main__":
    main()
