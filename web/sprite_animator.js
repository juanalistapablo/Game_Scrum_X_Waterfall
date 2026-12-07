/* Motor simples de animação em loop de frames PNG (sem alterar os pixels da imagem) */

(function () {
  const activeTimers = new WeakMap();

  window.stopSpriteLoop = function stopSpriteLoop(containerEl) {
    if (!containerEl) return;
    const timer = activeTimers.get(containerEl);
    if (timer) {
      clearInterval(timer);
      activeTimers.delete(containerEl);
    }
  };

  window.startSpriteLoop = function startSpriteLoop(
    containerEl,
    frameUrls,
    intervalMs = 680,
    altText = "Personagem"
  ) {
    if (!containerEl || !frameUrls || !frameUrls.length) return;
    window.stopSpriteLoop(containerEl);

    // Pré-carrega os frames para trocar sem piscar
    frameUrls.forEach((url) => {
      const preload = new Image();
      preload.src = url;
    });

    containerEl.innerHTML = "";
    const imgEl = document.createElement("img");
    imgEl.className = "animated-portrait-img";
    imgEl.alt = altText;
    imgEl.src = frameUrls[0];
    containerEl.appendChild(imgEl);

    if (frameUrls.length > 1) {
      let frameIdx = 0;
      const timer = setInterval(() => {
        frameIdx = (frameIdx + 1) % frameUrls.length;
        imgEl.src = frameUrls[frameIdx];
      }, intervalMs);
      activeTimers.set(containerEl, timer);
    }
  };
})();