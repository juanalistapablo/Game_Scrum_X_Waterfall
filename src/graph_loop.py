"""Grafo LangGraph com estrutura de LOOPING e Guardrail de validação para o jogo.

Fluxo do grafo (`StateGraph`):
    [generate_node] ---> [validate_guardrail] --(inválido e retries < max)--> [generate_node] (LOOP!)
                                |
                          (válido ou max_retries)
                                v
                              [END]

Funciona tanto com a API real da OpenAI via LangGraph quanto com um gerador
injetável (para testes unitários determinísticos sem chamadas externas).
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, TypedDict

from game.characters import CHARACTERS
from game.models import Methodology
from src.schemas import (
    GeneratedCaseSchema,
    GeneratedNodeSchema,
    dump_pydantic,
    validate_pydantic,
)


class GenerationLoopState(TypedDict, total=False):
    task_type: str                 # "case" ou "node"
    prompt: str
    methodology: str
    stage_index: int
    attempts: int
    max_attempts: int
    raw_result: Optional[Dict[str, Any]]
    validation_errors: List[str]
    is_valid: bool


def _sanitize_node_payload(
    payload: Dict[str, Any],
    methodology: str,
    stage_index: int,
) -> Dict[str, Any]:
    """Corrige automaticamente sinais invertidos de orçamento/prazo e rollback fora de faixa."""
    options = payload.get("options")
    if isinstance(options, list):
        for opt in options:
            impact = opt.get("impact")
            if isinstance(impact, dict):
                bud = impact.get("budget", -50000)
                if isinstance(bud, (int, float)):
                    impact["budget"] = -abs(int(bud)) if bud != 0 else -40000
                dead = impact.get("deadline_weeks", -2)
                if isinstance(dead, (int, float)):
                    impact["deadline_weeks"] = -abs(int(dead)) if dead != 0 else -2
            if methodology == Methodology.SCRUM.value:
                opt["rollback_to_stage"] = None
            elif (
                methodology == Methodology.WATERFALL.value
                and opt.get("rollback_to_stage") is not None
                and opt["rollback_to_stage"] >= stage_index
            ):
                opt["rollback_to_stage"] = max(0, stage_index - 1) if stage_index > 0 else None
    return payload


def validate_generated_node_payload(
    payload: Dict[str, Any],
    methodology: str,
    stage_index: int,
) -> List[str]:
    """Guardrail estrutural e pedagógico para nós gerados pela IA."""
    errors: List[str] = []
    try:
        node = validate_pydantic(GeneratedNodeSchema, payload)
    except Exception as exc:
        return [f"Schema inválido: {exc}"]

    if not (2 <= len(node.options) <= 3):
        errors.append("O nó deve conter entre 2 e 3 opções de decisão.")

    if node.character_id not in CHARACTERS:
        errors.append(f"character_id '{node.character_id}' não existe no elenco.")

    ids = [opt.id for opt in node.options]
    if len(ids) != len(set(ids)):
        errors.append("IDs de opções duplicados (devem ser únicos: A, B, C).")

    for opt in node.options:
        if opt.impact.budget >= 0:
            errors.append(f"Opção {opt.id}: budget deve ser negativo (custo real da etapa).")
        if opt.impact.deadline_weeks >= 0:
            errors.append(f"Opção {opt.id}: deadline_weeks deve ser negativo (tempo gasto na etapa).")
        if methodology == Methodology.SCRUM.value and opt.rollback_to_stage is not None:
            errors.append(f"Opção {opt.id}: rollback_to_stage só pode ser usado no WATERFALL.")
        if (
            methodology == Methodology.WATERFALL.value
            and opt.rollback_to_stage is not None
            and opt.rollback_to_stage >= stage_index
        ):
            errors.append(
                f"Opção {opt.id}: rollback_to_stage ({opt.rollback_to_stage}) deve ser menor que stage_index ({stage_index})."
            )

    return errors


def validate_generated_case_payload(payload: Dict[str, Any]) -> List[str]:
    """Guardrail estrutural para cases gerados pela IA."""
    try:
        case = validate_pydantic(GeneratedCaseSchema, payload)
    except Exception as exc:
        return [f"Schema de case inválido: {exc}"]

    errors: List[str] = []
    desc_lower = case.description.lower()
    if "ideal para scrum" in desc_lower or "ideal para waterfall" in desc_lower:
        errors.append("A descrição do case não deve revelar explicitamente qual metodologia é a ideal.")
    return errors


def build_generation_graph(llm_invoker: Optional[Callable[[str, str], Dict[str, Any]]] = None):
    """Compila o StateGraph do LangGraph com loop de geração + guardrail."""
    from langgraph.graph import END, START, StateGraph

    def _default_invoker(task_type: str, prompt: str) -> Dict[str, Any]:
        from src.agente import build_chat_model

        model = build_chat_model()
        schema = GeneratedCaseSchema if task_type == "case" else GeneratedNodeSchema
        structured_llm = model.with_structured_output(schema)
        result = structured_llm.invoke(prompt)
        return dump_pydantic(result)

    invoker = llm_invoker or _default_invoker

    def generate_step(state: GenerationLoopState) -> GenerationLoopState:
        attempts = state.get("attempts", 0) + 1
        prompt = state["prompt"]
        prev_errors = state.get("validation_errors") or []
        if prev_errors:
            prompt = (
                f"{prompt}\n\n[CORREÇÃO DO GUARDRAIL — TENTATIVA {attempts}]:\n"
                + "\n".join(f"- {e}" for e in prev_errors)
            )
        payload = invoker(state["task_type"], prompt)
        return {
            "attempts": attempts,
            "raw_result": payload,
        }

    def guardrail_step(state: GenerationLoopState) -> GenerationLoopState:
        payload = state.get("raw_result") or {}
        if state["task_type"] == "case":
            errors = validate_generated_case_payload(payload)
        else:
            methodology = state.get("methodology", Methodology.SCRUM.value)
            stage_index = state.get("stage_index", 0)
            payload = _sanitize_node_payload(payload, methodology=methodology, stage_index=stage_index)
            errors = validate_generated_node_payload(
                payload,
                methodology=methodology,
                stage_index=stage_index,
            )
        return {
            "raw_result": payload,
            "validation_errors": errors,
            "is_valid": len(errors) == 0,
        }

    def route_after_guardrail(state: GenerationLoopState) -> str:
        if state.get("is_valid"):
            return "done"
        if state.get("attempts", 0) >= state.get("max_attempts", 3):
            return "done"
        return "retry"

    builder = StateGraph(GenerationLoopState)
    builder.add_node("generate", generate_step)
    builder.add_node("guardrail", guardrail_step)

    builder.add_edge(START, "generate")
    builder.add_edge("generate", "guardrail")
    builder.add_conditional_edges(
        "guardrail",
        route_after_guardrail,
        {
            "retry": "generate",
            "done": END,
        },
    )
    return builder.compile()


def run_generation_loop(
    task_type: str,
    prompt: str,
    methodology: str = "SCRUM",
    stage_index: int = 0,
    max_attempts: int = 3,
    llm_invoker: Optional[Callable[[str, str], Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Executa o loop LangGraph (com fallback puro em Python se langgraph ainda não estiver instalado)."""
    initial_state: GenerationLoopState = {
        "task_type": task_type,
        "prompt": prompt,
        "methodology": methodology,
        "stage_index": stage_index,
        "attempts": 0,
        "max_attempts": max_attempts,
        "raw_result": None,
        "validation_errors": [],
        "is_valid": False,
    }

    try:
        graph = build_generation_graph(llm_invoker=llm_invoker)
        final_state = graph.invoke(initial_state)
    except ImportError:
        if llm_invoker is None:
            raise ImportError(
                "Pacote 'langgraph' não instalado. Rode: pip install -r requirements.txt"
            )
        state = dict(initial_state)
        while state["attempts"] < state["max_attempts"]:
            state["attempts"] += 1
            cur_prompt = state["prompt"]
            if state["validation_errors"]:
                cur_prompt += "\n[CORREÇÃO DO GUARDRAIL]: " + "; ".join(state["validation_errors"])
            raw = llm_invoker(task_type, cur_prompt)
            if task_type == "case":
                errs = validate_generated_case_payload(raw)
            else:
                raw = _sanitize_node_payload(raw, methodology=methodology, stage_index=stage_index)
                errs = validate_generated_node_payload(
                    raw, methodology=methodology, stage_index=stage_index
                )
            state["raw_result"] = raw
            state["validation_errors"] = errs
            state["is_valid"] = len(errs) == 0
            if state["is_valid"]:
                break
        final_state = state

    if not final_state.get("is_valid") or not final_state.get("raw_result"):
        raise ValueError(
            "O guardrail rejeitou a saída da IA após o limite de tentativas: "
            + "; ".join(final_state.get("validation_errors") or ["erro desconhecido"])
        )
    return final_state["raw_result"]