"""Testes unitários do loop de geração com Guardrail, árvore de prompt e AIScenarioProvider."""

import unittest

from game.engine import GameEngine
from game.models import GameStatus, Methodology
from game.providers.ai_provider import AIScenarioProvider
from src.graph_loop import run_generation_loop


def _valid_case_payload() -> dict:
    return {
        "id": "finpulse_ai",
        "name": "FinPulse — Banco Digital & Crédito Instantâneo com IA",
        "subtitle": "Plataforma fintech em corrida acelerada por retenção de clientes",
        "description": (
            "Uma fintech em crescimento contratou sua equipe para criar um aplicativo de conta "
            "digital com análise de crédito em tempo real e recomendações personalizadas. "
            "O mercado muda toda semana com ofertas de concorrentes e feedback direto dos clientes."
        ),
        "ideal_methodology": "SCRUM",
        "ideal_justification": "Mercado altamente volátil que exige ciclos curtos e validação frequente.",
        "scrum_comparison": "No Scrum o backlog é repriorizado a cada Sprint conforme o mercado.",
        "waterfall_comparison": "No Waterfall o congelamento de escopo gera retrabalho caro.",
        "initial_budget": 500000,
        "initial_deadline_weeks": 18,
    }


def _valid_node_payload(stage_idx: int, methodology: str) -> dict:
    rollback = 0 if (methodology == "WATERFALL" and stage_idx == 2) else None
    return {
        "stage_name": f"Etapa {stage_idx + 1}",
        "title": f"Decisão crítica da etapa {stage_idx + 1}",
        "character_id": "backend_dev",
        "character_speech": "Precisamos decidir agora como equilibrar prazo, arquitetura e escopo nesta entrega.",
        "scenario_context": "O time aguarda sua diretriz técnica e de negócio para avançar.",
        "options": [
            {
                "id": "A",
                "label": "Priorizar arquitetura limpa e negociação de escopo",
                "description": "Proteger a qualidade técnica ajustando prioridades com o cliente.",
                "impact": {
                    "performance": 8,
                    "satisfaction": 5,
                    "budget": -60000,
                    "deadline_weeks": -3,
                    "morale": 5,
                    "progress": 22,
                },
                "character_reaction": "Ótima decisão! O código ficou estável e o time está motivado.",
                "educational_note": "Negociar escopo preserva qualidade e previsibilidade no projeto.",
                "tags": ["quality", "negotiation"],
                "rollback_to_stage": None,
                "reaction_mood": "happy",
            },
            {
                "id": "B",
                "label": "Aceitar mudança urgente sem replanejar",
                "description": "Absorver tudo com hora extra e retrabalho imediato.",
                "impact": {
                    "performance": -8,
                    "satisfaction": -2,
                    "budget": -95000,
                    "deadline_weeks": -4,
                    "morale": -12,
                    "progress": 20,
                },
                "character_reaction": "Vai gerar muito retrabalho na equipe, mas vamos tentar.",
                "educational_note": "Aceitar mudanças sem replanejamento eleva risco de atraso e bugs.",
                "tags": ["scope_change", "rework"],
                "rollback_to_stage": rollback,
                "reaction_mood": "worried",
            },
        ],
    }


class TestLangGraphAILoop(unittest.TestCase):
    def test_guardrail_loop_retries_and_fixes_invalid_output(self) -> None:
        calls = {"count": 0}

        def flaky_llm(task_type: str, prompt: str) -> dict:
            calls["count"] += 1
            if calls["count"] == 1:
                # Primeira resposta viola o guardrail (budget positivo e rollback em SCRUM)
                bad = _valid_node_payload(1, "SCRUM")
                bad["options"][0]["impact"]["budget"] = 5000
                bad["options"][1]["rollback_to_stage"] = 0
                return bad
            # Segunda tentativa corrige após receber feedback do guardrail no loop
            self.assertIn("GUARDRAIL", prompt)
            return _valid_node_payload(1, "SCRUM")

        result = run_generation_loop(
            task_type="node",
            prompt="Gere a etapa 1",
            methodology="SCRUM",
            stage_index=1,
            max_attempts=3,
            llm_invoker=flaky_llm,
        )
        self.assertEqual(calls["count"], 2)
        self.assertEqual(result["character_id"], "backend_dev")

    def test_ai_provider_generates_case_and_full_dynamic_game(self) -> None:
        stage_counter = {"idx": 0}

        def mock_llm(task_type: str, prompt: str) -> dict:
            if task_type == "case":
                return _valid_case_payload()
            idx = stage_counter["idx"]
            stage_counter["idx"] += 1
            return _valid_node_payload(idx, "SCRUM")

        provider = AIScenarioProvider(llm_invoker=mock_llm, include_seed_cases=False)
        created = provider.generate_case(target_ideal=Methodology.SCRUM, theme_hint="Fintech")
        self.assertEqual(created.id, "finpulse_ai")

        engine = GameEngine(provider=provider)
        engine.start_game(created.id, Methodology.SCRUM)

        steps = 0
        while engine.state and engine.state.status in (
            GameStatus.IN_PROGRESS,
            GameStatus.AWAITING_DEADLINE_NEGOTIATION,
        ):
            if engine.state.status == GameStatus.AWAITING_DEADLINE_NEGOTIATION:
                engine.resolve_deadline_negotiation(True)
                continue
            engine.submit_decision("A")
            steps += 1
            self.assertLess(steps, 10)

        assert engine.state is not None
        self.assertEqual(engine.state.status, GameStatus.DELIVERED)
        self.assertEqual(steps, 5)  # 5 etapas da árvore Scrum de engenharia de prompt


if __name__ == "__main__":
    unittest.main()
