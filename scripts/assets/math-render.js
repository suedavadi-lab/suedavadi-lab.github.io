document.querySelectorAll('[data-tex]').forEach(el => {
  if (window.katex) {
    try { window.katex.render(el.dataset.tex, el, {displayMode: el.classList.contains('tex-block'), throwOnError: false, trust: false, maxExpand: 500, maxSize: 20}); } catch (_) { el.textContent = el.dataset.tex; }
  }
});