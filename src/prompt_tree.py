"""Árvore de Decisão usada como Engenharia de Prompt para o agente LangGraph.

Em vez de textos fixos pré-escritos, a árvore define:
- A progressão pedagógica de cada metodologia (Waterfall: 6 fases em cascata; Scrum: 5 etapas/Sprints)
- O papel/personagem esperado em cada etapa
- Como o ramo anterior (decisão do jogador + tags como 'rework', 'scope_change', 'overtime', 'quality')
  transforma o prompt da etapa seguinte de forma controlada e coerente.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from game.characters import CHARACTERS
from game.models import GameState, Methodology


@dataclass(frozen=True)
class StagePromptBlueprint:
    """Nó da árvore de engenharia de prompt para uma etapa do jogo."""

    stage_index: int
    stage_name: str
    suggested_character_id: str
    objective: str
    dilemma_pattern: str
    is_final_stage: bool = False
    branch_directives: Dict[str, str] = None  # Mapa de tag da escolha anterior -> mudança no cenário


# =============================================================================
# ÁRVORE DE ENGENHARIA DE PROMPT — WATERFALL (Cascata: O quê -> Como -> Produção)
# =============================================================================
WATERFALL_PROMPT_TREE: List[StagePromptBlueprint] = [
    StagePromptBlueprint(
        stage_index=0,
        stage_name="Fase 1: Requisitos (O quê)",
        suggested_character_id="product_owner",
        objective="Definir e congelar a especificação formal de requisitos do projeto antes do desenho arquitetural.",
        dilemma_pattern=(
            "O personagem apresenta o conflito entre investir tempo fechando requisitos detalhados/rastreáveis "
            "versus aprovar requisitos genéricos rapidamente para ganhar prazo inicial."
        ),
        branch_directives={},
    ),
    StagePromptBlueprint(
        stage_index=1,
        stage_name="Fase 2: Projeto / Arquitetura (O quê)",
        suggested_character_id="architect",
        objective="Aprovar a arquitetura técnica completa antes da codificação (Gate de Projeto).",
        dilemma_pattern=(
            "Apresentar decisão entre arquitetura modular/simulada formalmente (mais cara e lenta agora) "
            "versus arquitetura direta/monolítica mais rápida, porém rígida."
        ),
        branch_directives={
            "rework": "RAMO DE RETRABALHO: A pressa na Fase 1 deixou requisitos ambíguos; o arquiteto cobra fechar lacunas antes de seguir.",
            "documentation": "RAMO ESTRUTURADO: A documentação da Fase 1 ficou sólida, mas o cliente já cobra ver progresso visível.",
        },
    ),
    StagePromptBlueprint(
        stage_index=2,
        stage_name="Fase 3: Implementação (Como)",
        suggested_character_id="backend_dev",
        objective="Executar a codificação pesada lidando com um pedido inesperado de mudança ou dependência externa.",
        dilemma_pattern=(
            "Dilema clássico do Waterfall na Implementação: surge um pedido de mudança importante. "
            "Incluir uma opção que aceita a mudança reabrindo Requisitos/Projeto (deve usar tags=['scope_change','rework'] e rollback_to_stage=0 ou 1), "
            "uma opção que usa controle formal de mudanças/contrato, e uma opção de atalho técnico."
        ),
        branch_directives={
            "rework": "RAMO FRÁGIL: A arquitetura rígida da Fase 2 dificulta ainda mais a mudança solicitada na codificação.",
            "quality": "RAMO SÓLIDO: A arquitetura bem desenhada absorve melhor o núcleo, mas o pedido de mudança ainda testa o processo Waterfall.",
        },
    ),
    StagePromptBlueprint(
        stage_index=3,
        stage_name="Fase 4: Teste & Homologação (Como)",
        suggested_character_id="qa_engineer",
        objective="Validar a integração completa (Big Bang) e critérios de qualidade/certificação.",
        dilemma_pattern=(
            "Na fase de Teste, surgem defeitos de integração ou exigências rigorosas de cobertura/auditoria. "
            "Incluir opção de ciclo completo de correção (se houver erro grave, pode marcar rollback_to_stage=2) "
            "versus encurtar testes deixando risco para produção."
        ),
        branch_directives={
            "scope_change": "RAMO DE CRISE: A mudança de escopo da Fase 3 causou regressões severas e dessincronia entre módulos.",
            "overtime": "RAMO DE DESGASTE: O time chegou exausto nos testes, aumentando o volume de bugs encontrados pelo QA.",
        },
    ),
    StagePromptBlueprint(
        stage_index=4,
        stage_name="Fase 5 & 6: Implantação e Manutenção (Software em produção)",
        suggested_character_id="devops",
        objective="Conduzir o Go-Live em produção e a transição para manutenção sustentável.",
        dilemma_pattern=(
            "Decisão final de implantação: virada assistida/paralela (Shadow Mode ou suporte dedicado) "
            "versus virada direta rápida para economizar orçamento/prazo."
        ),
        is_final_stage=True,
        branch_directives={
            "big_bang": "RAMO DE ALTO RISCO: Cortes nos testes deixaram a entrada em produção tensa e sujeita a incidentes.",
            "quality": "RAMO CONTROLADO: A homologação rigorosa deu base sólida para escolher a estratégia final de entrada em produção.",
        },
    ),
]


# =============================================================================
# ÁRVORE DE ENGENHARIA DE PROMPT — SCRUM (Sprints Iterativas & Incrementos)
# =============================================================================
SCRUM_PROMPT_TREE: List[StagePromptBlueprint] = [
    StagePromptBlueprint(
        stage_index=0,
        stage_name="Sprint 0 — Discovery & Product Backlog",
        suggested_character_id="ux_designer",
        objective="Definir a priorização inicial do Product Backlog e estratégia de MVP.",
        dilemma_pattern=(
            "Escolher entre focar em um MVP enxuto validado com usuários reais, aceitar todas as demandas "
            "dos stakeholders no backlog sem corte, ou rodar um Spike técnico de viabilidade."
        ),
        branch_directives={},
    ),
    StagePromptBlueprint(
        stage_index=1,
        stage_name="Sprint 1 — Entrega do MVP & Feedback Real",
        suggested_character_id="frontend_dev",
        objective="Reagir ao primeiro feedback real de usuários/stakeholders ou restrição regulatória na Sprint Review.",
        dilemma_pattern=(
            "Surge uma nova demanda urgente na Review. Oferecer opções: negociar troca de escopo no Backlog "
            "mantendo a capacidade da Sprint, aceitar sem cortar nada (hora extra/dívida técnica), ou recusar."
        ),
        branch_directives={
            "overtime": "RAMO SOBRECARREGADO: O backlog inchado da Sprint 0 travou entregas e aumentou a pressão do time.",
            "mvp": "RAMO ENXUTO: O MVP entregue rápido gerou feedback riquíssimo — agora surge uma grande oportunidade de adaptação.",
        },
    ),
    StagePromptBlueprint(
        stage_index=2,
        stage_name="Sprint 2 — Evolução, Integrações & Escala",
        suggested_character_id="backend_dev",
        objective="Resolver um desafio técnico pesado de integração, arquitetura ou documentação/auditoria.",
        dilemma_pattern=(
            "Dilema técnico no coração do produto: investir em solução desacoplada/limpa (ou conformidade documental) "
            "versus patch rápido/hardcoded para mostrar progresso na Review."
        ),
        branch_directives={
            "scope_change": "RAMO DE PIVÔ: A mudança aceita na Sprint 1 exige integração técnica complexa nesta Sprint.",
            "rework": "RAMO DE DÍVIDA TÉCNICA: Atalhos anteriores geraram instabilidade que precisa ser enfrentada.",
        },
    ),
    StagePromptBlueprint(
        stage_index=3,
        stage_name="Sprint 3 — Qualidade, Estabilidade & Hardening",
        suggested_character_id="qa_engineer",
        objective="Equilibrar qualidade, automação de testes, auditoria e prazo antes do lançamento.",
        dilemma_pattern=(
            "Decidir entre dedicar a Sprint para estabilização/testes/rastreabilidade versus continuar "
            "empurrando funcionalidades novas sob risco de bugs em produção."
        ),
        branch_directives={
            "overtime": "RAMO DE CRISE QA: O desgaste das Sprints anteriores explodiu em bugs críticos na regressão.",
            "quality": "RAMO SAUDÁVEL: Boa disciplina técnica permite focar em testes de carga e acabamento fino.",
        },
    ),
    StagePromptBlueprint(
        stage_index=4,
        stage_name="Release Final — Go-Live em Produção",
        suggested_character_id="devops",
        objective="Definir a estratégia de lançamento em produção (Canary/Feature Flags vs. lançamento total).",
        dilemma_pattern=(
            "Decisão final de release: lançamento gradual com observabilidade e rollback automático "
            "versus virada 100% imediata para maximizar velocidade/economia."
        ),
        is_final_stage=True,
        branch_directives={
            "rework": "RAMO DE RESGATE: Dívida técnica residual exige escolher entre lançamento parcial seguro com Feature Flags ou sala de guerra.",
            "quality": "RAMO DE ALTA CONFIANÇA: Sistema estável pronto para definir a cadência final de abertura ao público.",
        },
    ),
]


def get_stage_blueprint(methodology: Methodology, stage_index: int) -> StagePromptBlueprint:
    tree = WATERFALL_PROMPT_TREE if methodology == Methodology.WATERFALL else SCRUM_PROMPT_TREE
    clamped = max(0, min(stage_index, len(tree) - 1))
    return tree[clamped]


def get_total_stages(methodology: Methodology) -> int:
    return len(WATERFALL_PROMPT_TREE if methodology == Methodology.WATERFALL else SCRUM_PROMPT_TREE)


def build_case_generation_prompt(
    target_ideal: Methodology,
    theme_hint: str = "",
) -> str:
    """Engenharia de prompt para a IA criar um Case robusto de software."""
    ideal_traits = (
        "requisitos voláteis, mercado altamente competitivo, necessidade de validação rápida com usuários reais, "
        "entregas incrementais e descoberta contínua de produto (perfil ideal para SCRUM)"
        if target_ideal == Methodology.SCRUM
        else (
            "requisitos 100% claros, estáveis e regulados em contrato, altíssima criticidade/segurança, "
            "auditorias formais por fase (Gate Reviews) e rastreabilidade obrigatória (perfil ideal para WATERFALL)"
        )
    )
    theme_line = (
        f"Tema sugerido pelo jogador: {theme_hint.strip()}."
        if theme_hint.strip()
        else "Escolha um domínio de software robusto, realista e original (ex.: fintech, saúde, aeroespacial, energia, logística, mobilidade, setor público)."
    )

    return (
        "Você é um designer pedagógico de jogos de Engenharia de Software (Scrum vs. Waterfall).\n"
        f"Crie UM case robusto de projeto de software cujo perfil seja ideal para {target_ideal.value}.\n"
        f"Características obrigatórias do case: {ideal_traits}.\n"
        f"{theme_line}\n"
        "REGRAS IMPORTANTES:\n"
        "- Escreva tudo em Português do Brasil (PT-BR).\n"
        "- Na 'description' (briefing inicial), NÃO diga explicitamente 'este projeto é ideal para Scrum/Waterfall'; "
        "dê pistas realistas de negócio, contrato, volatilidade e regulação para que o jogador deduza sozinho.\n"
        "- O campo 'ideal_methodology' deve ser exatamente "
        f"'{target_ideal.value}'.\n"
        "- Use orçamento realista (entre R$ 350.000 e R$ 1.500.000) e prazo realista (14 a 24 semanas)."
    )


def build_node_generation_prompt(
    state: GameState,
    stage_index: int,
    last_option_tags: Optional[List[str]] = None,
    validation_feedback: str = "",
) -> str:
    """Transforma o nó atual da árvore de decisão + estado do jogo em um prompt rico para a IA."""
    blueprint = get_stage_blueprint(state.methodology, stage_index)
    last_tags = last_option_tags or []

    # Determina a diretriz de ramificação da árvore com base na escolha anterior do jogador
    branch_notes: List[str] = []
    if blueprint.branch_directives:
        for tag in last_tags:
            if tag in blueprint.branch_directives:
                branch_notes.append(blueprint.branch_directives[tag])

    branch_section = (
        "\n".join(f"- {note}" for note in branch_notes)
        if branch_notes
        else "- Fluxo principal equilibrado seguindo a etapa anterior."
    )

    history_lines = []
    for rec in state.history[-4:]:
        history_lines.append(
            f"Turno {rec.turn} ({rec.stage_name}): [{rec.option_id}] {rec.option_label}"
        )
    history_text = "\n".join(history_lines) if history_lines else "Primeira decisão do projeto."

    chars_catalog = "\n".join(
        f"- {c.id}: {c.name} ({c.role}) — {c.specialty}" for c in CHARACTERS.values()
    )

    m = state.metrics
    is_ideal = state.methodology == state.case.ideal_methodology
    fit_hint = (
        "O jogador escolheu a metodologia IDEAL para este case: apresente desafios realistas onde boas práticas da metodologia brilham."
        if is_ideal
        else (
            f"O jogador escolheu {state.methodology.value}, mas o case é ideal para {state.case.ideal_methodology.value}: "
            "faça o jogador sentir os atritos reais dessa escolha (ex.: retrabalho caro na cascata ou burocracia/auditoria no Scrum)."
        )
    )

    retry_note = (
        f"\nCORREÇÃO OBRIGATÓRIA DO GUARDRAIL (tentativa anterior falhou):\n{validation_feedback}\n"
        if validation_feedback
        else ""
    )

    waterfall_rule = (
        "- Como a metodologia é WATERFALL, se alguma opção representar erro grave, retrabalho ou mudança de escopo que viola a cascata "
        f"(e stage_index={stage_index} > 0), defina 'rollback_to_stage' como um inteiro menor que {stage_index} (ex.: 0 para Requisitos ou {max(0, stage_index - 1)}). "
        "Para opções que avançam normalmente, use rollback_to_stage = null."
        if state.methodology == Methodology.WATERFALL
        else "- Como a metodologia é SCRUM, use sempre rollback_to_stage = null."
    )

    return (
        "Você é o Mestre do Jogo educativo 'Scrum vs. Waterfall'. Gere o próximo nó de decisão em PT-BR.\n\n"
        f"CASE ATUAL: {state.case.name}\n"
        f"DESCRIÇÃO: {state.case.description}\n"
        f"METODOLOGIA ESCOLHIDA PELO JOGADOR: {state.methodology.value}\n"
        f"ADERÊNCIA: {fit_hint}\n\n"
        f"ESTADO ATUAL DAS MÉTRICAS:\n"
        f"- Progresso: {m.progress}% | Performance: {m.performance}/100 | Satisfação: {m.satisfaction}/100 | Ânimo: {m.morale}/100\n"
        f"- Orçamento restante: R$ {m.budget:,} (inicial: R$ {m.initial_budget:,})\n"
        f"- Prazo restante: {m.deadline_weeks} semanas (inicial: {m.initial_deadline} sem.)\n\n"
        f"HISTÓRICO RECENTE DO JOGADOR:\n{history_text}\n\n"
        f"NÓ DA ÁRVORE DE DECISÃO (ENGENHARIA DE PROMPT):\n"
        f"- Etapa ({stage_index + 1}/{get_total_stages(state.methodology)}): {blueprint.stage_name}\n"
        f"- Personagem sugerido: {blueprint.suggested_character_id}\n"
        f"- Objetivo pedagógico da etapa: {blueprint.objective}\n"
        f"- Padrão de dilema: {blueprint.dilemma_pattern}\n"
        f"- Ramificação ativa pela decisão anterior:\n{branch_section}\n\n"
        f"ELENCO DISPONÍVEL (use exatamente um destes character_id):\n{chars_catalog}\n\n"
        "REGRAS DE BALANCEAMENTO E GUARDRAIL:\n"
        "- Gere 2 ou 3 opções com IDs sequenciais ('A', 'B', opcionalmente 'C').\n"
        "- Cada opção deve ter trade-offs reais (nenhuma opção mágica que ganha tudo sem custo de prazo ou orçamento).\n"
        "- O campo 'budget' deve ser negativo (custo realista proporcional ao orçamento inicial da etapa, ex.: -12% a -28% do orçamento inicial).\n"
        "- O campo 'deadline_weeks' deve ser negativo (ex.: -2 a -5 semanas).\n"
        "- O campo 'progress' deve ser entre 18 e 28 para avançar o projeto de forma coerente.\n"
        f"{waterfall_rule}\n"
        f"{retry_note}"
    )
