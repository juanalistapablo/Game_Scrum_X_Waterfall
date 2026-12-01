"""Provedor real de IA baseado em LangGraph + Árvore de Decisão como Engenharia de Prompt.

Responsabilidades:
1. Gerar Cases de projeto de software dinamicamente via `generate_case()`
2. Gerar cada nó/etapa de decisão em tempo real via `get_initial_node()` e `get_next_node()`,
   usando `src/prompt_tree.py` (árvore de engenharia de prompt) + `src/graph_loop.py`
   (loop de geração com guardrail Pydantic e regras de domínio).
"""

from __future__ import annotations

import os
import random
import uuid
from typing import Any, Callable, Dict, List, Optional

from game.models import (
    DecisionNode,
    DecisionOption,
    GameState,
    Methodology,
    MetricImpact,
    ProjectCase,
    ProjectMetrics,
)
from game.providers.base import ScenarioProvider
from game.providers.static_provider import StaticDecisionTreeProvider
from src.graph_loop import run_generation_loop
from src.prompt_tree import (
    build_case_generation_prompt,
    build_node_generation_prompt,
    get_stage_blueprint,
    get_total_stages,
)


def is_ai_environment_ready() -> bool:
    """Verifica se a OPENAI_API_KEY e os pacotes LangGraph/LangChain estão disponíveis."""
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    if not os.getenv("OPENAI_API_KEY"):
        return False
    try:
        import langchain_openai  # noqa: F401
        import langgraph  # noqa: F401
        return True
    except ImportError:
        return False


class AIScenarioProvider(ScenarioProvider):
    """Provedor dinâmico que usa LangGraph (loop + guardrail) para gerar cases e perguntas."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        llm_invoker: Optional[Callable[[str, str], Dict[str, Any]]] = None,
        include_seed_cases: bool = True,
    ) -> None:
        self.model_name = model_name or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self._llm_invoker = llm_invoker
        self._fallback = StaticDecisionTreeProvider()
        self._cases: Dict[str, ProjectCase] = {}
        self._node_stage_map: Dict[str, int] = {}

        if include_seed_cases:
            for c in self._fallback.list_cases():
                self._cases[c.id] = c

    def list_cases(self) -> List[ProjectCase]:
        return list(self._cases.values())

    def get_case(self, case_id: str) -> ProjectCase:
        if case_id not in self._cases:
            raise KeyError(f"Case não encontrado: '{case_id}'")
        return self._cases[case_id]

    def generate_case(
        self,
        target_ideal: Optional[Methodology] = None,
        theme_hint: str = "",
    ) -> ProjectCase:
        """Usa o loop LangGraph + Guardrail para criar um novo Case robusto de software."""
        ideal = target_ideal or random.choice([Methodology.SCRUM, Methodology.WATERFALL])
        prompt = build_case_generation_prompt(target_ideal=ideal, theme_hint=theme_hint)

        raw = run_generation_loop(
            task_type="case",
            prompt=prompt,
            methodology=ideal.value,
            stage_index=0,
            max_attempts=3,
            llm_invoker=self._llm_invoker,
        )

        # Garante ID único mesmo se a IA repetir um slug
        base_id = raw["id"].strip().lower().replace(" ", "_")
        case_id = base_id if base_id not in self._cases else f"{base_id}_{uuid.uuid4().hex[:4]}"

        budget = int(raw["initial_budget"])
        deadline = int(raw["initial_deadline_weeks"])

        new_case = ProjectCase(
            id=case_id,
            name=raw["name"],
            subtitle=raw["subtitle"],
            description=raw["description"],
            ideal_methodology=Methodology(raw["ideal_methodology"]),
            ideal_justification=raw["ideal_justification"],
            scrum_comparison=raw["scrum_comparison"],
            waterfall_comparison=raw["waterfall_comparison"],
            initial_metrics=ProjectMetrics(
                performance=72,
                satisfaction=74,
                budget=budget,
                initial_budget=budget,
                deadline_weeks=deadline,
                initial_deadline=deadline,
                morale=78,
                progress=0,
            ),
            root_node_ids={
                Methodology.SCRUM: f"ai_{case_id}_scrum_0",
                Methodology.WATERFALL: f"ai_{case_id}_waterfall_0",
            },
        )
        self._cases[new_case.id] = new_case
        return new_case

    def _generate_node_for_stage(
        self,
        state: GameState,
        stage_index: int,
        last_option_tags: Optional[List[str]] = None,
    ) -> DecisionNode:
        blueprint = get_stage_blueprint(state.methodology, stage_index)
        total = get_total_stages(state.methodology)
        is_final = stage_index >= total - 1 or blueprint.is_final_stage

        prompt = build_node_generation_prompt(
            state=state,
            stage_index=stage_index,
            last_option_tags=last_option_tags,
        )

        raw = run_generation_loop(
            task_type="node",
            prompt=prompt,
            methodology=state.methodology.value,
            stage_index=stage_index,
            max_attempts=3,
            llm_invoker=self._llm_invoker,
        )

        node_id = f"ai_{state.case.id}_{state.methodology.value.lower()}_{stage_index}_{uuid.uuid4().hex[:5]}"
        next_placeholder = None if is_final else f"next_stage_{stage_index + 1}"

        options = [
            DecisionOption(
                id=opt["id"],
                label=opt["label"],
                description=opt["description"],
                impact=MetricImpact(**opt["impact"]),
                next_node_id=next_placeholder,
                character_reaction=opt["character_reaction"],
                educational_note=opt["educational_note"],
                tags=list(opt.get("tags", [])),
                rollback_to_stage=opt.get("rollback_to_stage"),
                reaction_mood=opt.get("reaction_mood", "neutral"),
            )
            for opt in raw["options"]
        ]

        node = DecisionNode(
            id=node_id,
            stage_name=raw["stage_name"],
            title=raw["title"],
            character_id=raw["character_id"],
            character_speech=raw["character_speech"],
            scenario_context=raw["scenario_context"],
            options=options,
            is_final_stage=is_final,
            stage_index=stage_index,
        )
        self._node_stage_map[node_id] = stage_index
        return node

    def get_initial_node(self, case_id: str, methodology: Methodology) -> DecisionNode:
        case = self.get_case(case_id)
        bootstrap_state = GameState(
            case=case,
            methodology=methodology,
            metrics=case.initial_metrics,
            current_node_id=None,
        )
        return self._generate_node_for_stage(bootstrap_state, stage_index=0, last_option_tags=[])

    def get_next_node(
        self,
        state: GameState,
        chosen_option: DecisionOption,
    ) -> Optional[DecisionNode]:
        if chosen_option.next_node_id is None:
            return None

        # Calcula próximo estágio com base na etapa anterior do histórico
        prev_stage = 0
        if state.history:
            last_node_id = state.history[-1].node_id
            prev_stage = self._node_stage_map.get(last_node_id, len(state.history) - 1)

        next_stage = prev_stage + 1
        total = get_total_stages(state.methodology)
        if next_stage >= total:
            return None

        return self._generate_node_for_stage(
            state=state,
            stage_index=next_stage,
            last_option_tags=chosen_option.tags,
        )
