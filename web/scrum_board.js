/* Componente Pixel 2D do Scrum Board com personagens dentro dos post-its */

const SB_SPRINTS = [
  { index: 0, label: "SPRINT 0", sub: "Discovery", charId: "ux_designer", charName: "Marina Alves", tag: "[UX/UI]" },
  { index: 1, label: "SPRINT 1", sub: "MVP",       charId: "frontend_dev", charName: "Camila Rocha", tag: "[FRONTEND]" },
  { index: 2, label: "SPRINT 2", sub: "Evolução",  charId: "backend_dev", charName: "Lucas Mendes", tag: "[BACKEND]" },
  { index: 3, label: "SPRINT 3", sub: "Qualidade", charId: "qa_engineer", charName: "Beatriz Lima", tag: "[QA]" },
  { index: 4, label: "RELEASE",  sub: "Produção",  charId: "devops", charName: "Diego Ferreira", tag: "[DEVOPS]" },
];

const SB_CHAR_BY_NAME = {
  "Lucas Mendes":   { id: "backend_dev",   tag: "[BACKEND]" },
  "Camila Rocha":   { id: "frontend_dev",  tag: "[FRONTEND]" },
  "Rafael Costa":   { id: "architect",     tag: "[ARQUITETO]" },
  "Beatriz Lima":   { id: "qa_engineer",   tag: "[QA]" },
  "Diego Ferreira": { id: "devops",        tag: "[DEVOPS]" },
  "Marina Alves":   { id: "ux_designer",   tag: "[UX/UI]" },
  "Helena Duarte":  { id: "product_owner", tag: "[PO/COMPLIANCE]" },
};

function _sbEscape(text) {
  return String(text || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function _sbRenderPostIt({ colType, charId, charTag, charName, mood, title, message, footerBadge, moving }) {
  const sprite = typeof renderPixelCharacterSVG === "function"
    ? renderPixelCharacterSVG(charId, mood || "neutral", true)
    : "";

  return `
    <article class="sb-postit ${colType} ${moving ? "moving" : ""}">
      <div class="sb-postit-top">
        <div class="sb-postit-avatar">${sprite}</div>
        <div class="sb-postit-meta">
          <span class="sb-postit-role">${_sbEscape(charTag)}</span>
          <span class="sb-postit-name">${_sbEscape(charName)}</span>
        </div>
      </div>
      <div class="sb-postit-title">${_sbEscape(title)}</div>
      ${message ? `<div class="sb-postit-msg">"${_sbEscape(message)}"</div>` : ""}
      ${footerBadge || ""}
    </article>
  `;
}

window.renderScrumBoard = function renderScrumBoard(game, lastEvent, phase) {
  const activeIdx = Math.min(game.current_stage_index || 0, SB_SPRINTS.length - 1);
  const history = game.history || [];
  const currentNode = game.current_node;
  const isAfter = phase === "map_after" && lastEvent && !lastEvent.negotiation;

  // 1. Trilha de Sprints no topo
  const sprintTrackHtml = SB_SPRINTS.map((sp) => {
    const isDone = sp.index < activeIdx || game.metrics.progress >= 100;
    const isCurrent = sp.index === activeIdx && game.metrics.progress < 100;
    const cls = isCurrent ? "active" : isDone ? "done" : "";
    return `
      <div class="sb-sprint-step ${cls}">
        <strong>${sp.label}</strong>
        <span>${sp.sub}</span>
      </div>
    `;
  }).join("");

  // 2. Coluna BACKLOG: próximas Sprints que ainda vão entrar
  const backlogItems = SB_SPRINTS.filter((sp) => sp.index > activeIdx).map((sp) =>
    _sbRenderPostIt({
      colType: "backlog",
      charId: sp.charId,
      charTag: sp.tag,
      charName: sp.charName,
      mood: "neutral",
      title: `${sp.label}: ${sp.sub}`,
      message: "Aguardando Sprint Planning...",
      moving: false,
    })
  );

  // 3. Coluna A FAZER (SPRINT): após concluir uma etapa, mostra a próxima pronta para puxar
  const todoItems = [];
  if (isAfter && currentNode) {
    todoItems.push(
      _sbRenderPostIt({
        colType: "todo",
        charId: currentNode.character.id,
        charTag: currentNode.character.avatar_tag,
        charName: currentNode.character.name,
        mood: "neutral",
        title: currentNode.title,
        message: "Pronto para puxar para a próxima Sprint!",
        footerBadge: `<span class="sb-badge-move">PRÓXIMA ETAPA ▶</span>`,
        moving: true,
      })
    );
  }

  // 4. Coluna EM ANDAMENTO (DOING): tarefa ativa antes da decisão com fala do personagem
  const doingItems = [];
  if (!isAfter && currentNode) {
    doingItems.push(
      _sbRenderPostIt({
        colType: "doing",
        charId: currentNode.character.id,
        charTag: currentNode.character.avatar_tag,
        charName: currentNode.character.name,
        mood: "neutral",
        title: currentNode.title,
        message: currentNode.character_speech,
        footerBadge: `<span class="sb-badge-move">AGUARDANDO DECISÃO ▶</span>`,
        moving: true,
      })
    );
  }

  // 5. Coluna CONCLUÍDO (DONE): histórico de post-its concluídos (o mais recente entra animado!)
  const doneItems = history.map((rec, idx) => {
    const isLatest = idx === history.length - 1;
    const mapped = SB_CHAR_BY_NAME[rec.character_name] || { id: "backend_dev", tag: "[DEV]" };
    const charId = isLatest && isAfter ? lastEvent.character.id : mapped.id;
    const charTag = isLatest && isAfter ? lastEvent.character.avatar_tag : mapped.tag;
    const mood = isLatest && isAfter ? lastEvent.mood : "happy";
    const msg = isLatest && isAfter ? lastEvent.character_reaction : rec.educational_note;

    return _sbRenderPostIt({
      colType: "done",
      charId,
      charTag,
      charName: rec.character_name,
      mood,
      title: `[${rec.option_id}] ${rec.option_label}`,
      message: msg,
      footerBadge: `<span class="sb-badge-done">✓ ENTREGUE (TURNO ${rec.turn})</span>`,
      moving: isLatest && isAfter,
    });
  }).reverse();

  const renderCol = (items, emptyText) =>
    items.length ? items.join("") : `<div class="sb-empty">${emptyText}</div>`;

  return `
    <div class="sb-wrapper">
      <div class="sb-sprint-track">${sprintTrackHtml}</div>
      <div class="sb-columns">
        <div class="sb-col sb-col-backlog">
          <div class="sb-col-header"><span>BACKLOG</span><span>${backlogItems.length}</span></div>
          <div class="sb-col-body">${renderCol(backlogItems, "Backlog zerado!")}</div>
        </div>
        <div class="sb-col sb-col-todo">
          <div class="sb-col-header"><span>A FAZER</span><span>${todoItems.length}</span></div>
          <div class="sb-col-body">${renderCol(todoItems, "Puxado p/ Sprint")}</div>
        </div>
        <div class="sb-col sb-col-doing">
          <div class="sb-col-header"><span>EM ANDAMENTO</span><span>${doingItems.length}</span></div>
          <div class="sb-col-body">${renderCol(doingItems, "Sprint concluída!")}</div>
        </div>
        <div class="sb-col sb-col-done">
          <div class="sb-col-header"><span>CONCLUÍDO</span><span>${doneItems.length}</span></div>
          <div class="sb-col-body">${renderCol(doneItems, "Nenhuma entrega ainda")}</div>
        </div>
      </div>
    </div>
  `;
};
