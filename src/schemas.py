"""Schemas Pydantic para saída estruturada e validação (Guardrail) da IA.

Compatível com Pydantic v2 (usado no requirements.txt com LangChain 1.0 / LangGraph 1.0)
e também com Pydantic v1 caso executado em ambientes legados.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional, Type, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T", bound=BaseModel)


def validate_pydantic(model_cls: Type[T], payload: Dict[str, Any]) -> T:
    """Valida um dicionário em Pydantic v2 (`model_validate`) ou v1 (`parse_obj`)."""
    if hasattr(model_cls, "model_validate"):
        return model_cls.model_validate(payload)
    return model_cls.parse_obj(payload)  # type: ignore[attr-defined]


def dump_pydantic(instance: BaseModel) -> Dict[str, Any]:
    """Serializa uma instância Pydantic v2 (`model_dump`) ou v1 (`dict`)."""
    if hasattr(instance, "model_dump"):
        return instance.model_dump()
    return instance.dict()  # type: ignore[attr-defined]


class ImpactSchema(BaseModel):
    performance: int = Field(..., ge=-25, le=25, description="Delta na performance técnica (-25 a +25)")
    satisfaction: int = Field(..., ge=-25, le=25, description="Delta na satisfação do cliente (-25 a +25)")
    budget: int = Field(..., ge=-350000, le=-10000, description="Custo em R$ SEMPRE NEGATIVO (ex: -50000)")
    deadline_weeks: int = Field(..., ge=-6, le=-1, description="Tempo gasto em semanas SEMPRE NEGATIVO (ex: -3)")
    morale: int = Field(..., ge=-25, le=25, description="Delta no ânimo da equipe (-25 a +25)")
    progress: int = Field(..., ge=10, le=35, description="Avanço percentual do projeto nesta etapa (10 a 35)")


class DecisionOptionSchema(BaseModel):
    id: Literal["A", "B", "C"] = Field(..., description="Letra identificadora da opção")
    label: str = Field(..., min_length=8, max_length=120, description="Título curto e claro da decisão")
    description: str = Field(..., min_length=12, max_length=220, description="Explicação prática da escolha")
    impact: ImpactSchema
    character_reaction: str = Field(..., min_length=15, max_length=280, description="Fala imediata do personagem reagindo")
    educational_note: str = Field(..., min_length=20, max_length=280, description="Lição de gerenciamento de projetos")
    tags: List[str] = Field(
        default_factory=list,
        description="Tags válidas: scope_change, rework, overtime, quality, negotiation, compliance, audit, documentation, big_bang, late_feedback, certification",
    )
    rollback_to_stage: Optional[int] = Field(
        default=None,
        ge=0,
        le=4,
        description="Apenas no WATERFALL: índice da etapa anterior (0=Requisitos, 1=Projeto, 2=Implementação, 3=Teste) se a escolha causar erro/retrabalho na cascata; null caso contrário",
    )
    reaction_mood: Literal["happy", "neutral", "worried"] = Field(
        default="neutral",
        description="Humor visual 2D do personagem após a escolha",
    )


class GeneratedNodeSchema(BaseModel):
    stage_name: str = Field(..., min_length=5, max_length=80, description="Nome da etapa (ex: Fase 2: Projeto ou Sprint 2: Evolução)")
    title: str = Field(..., min_length=8, max_length=110, description="Título do evento/dilema desta etapa")
    character_id: Literal[
        "backend_dev",
        "frontend_dev",
        "architect",
        "qa_engineer",
        "devops",
        "ux_designer",
        "product_owner",
    ] = Field(..., description="ID exato do personagem técnico que entra na sala")
    character_speech: str = Field(..., min_length=25, max_length=380, description="Fala direta do personagem apresentando a demanda")
    scenario_context: str = Field(..., min_length=20, max_length=320, description="Contexto técnico e de negócio da decisão")
    options: List[DecisionOptionSchema] = Field(..., description="De 2 a 3 opções balanceadas com trade-offs reais")


class GeneratedCaseSchema(BaseModel):
    id: str = Field(..., min_length=3, max_length=40, description="Identificador slug sem espaços (ex: finpulse_ai)")
    name: str = Field(..., min_length=8, max_length=95, description="Nome robusto do projeto de software")
    subtitle: str = Field(..., min_length=10, max_length=120, description="Resumo em 1 linha do domínio do projeto")
    description: str = Field(..., min_length=80, max_length=650, description="Briefing completo sem revelar explicitamente qual metodologia é a ideal")
    ideal_methodology: Literal["SCRUM", "WATERFALL"]
    ideal_justification: str = Field(..., min_length=40, max_length=380, description="Explicação pedagógica de por que essa metodologia é a ideal")
    scrum_comparison: str = Field(..., min_length=30, max_length=320, description="Como o projeto se comporta usando Scrum")
    waterfall_comparison: str = Field(..., min_length=30, max_length=320, description="Como o projeto se comporta usando Waterfall")
    initial_budget: int = Field(..., ge=250000, le=2000000, description="Orçamento inicial em Reais")
    initial_deadline_weeks: int = Field(..., ge=12, le=28, description="Prazo inicial em semanas")