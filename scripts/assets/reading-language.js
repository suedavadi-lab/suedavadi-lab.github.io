(() => {
  const listing = document.currentScript.dataset.listing === 'yes';
  const buttons = document.querySelectorAll('[data-reading-lang]');
  function setReadingLanguage(lang) {
    document.documentElement.lang = lang;
    document.querySelectorAll('[data-en][data-tr]').forEach(el => { el.textContent = el.dataset[lang]; });
    buttons.forEach(btn => btn.setAttribute('aria-pressed', String(btn.dataset.readingLang === lang)));
    try { localStorage.setItem('playground-language', lang); } catch (_) {}
  }
  if (listing) {
    let lang = 'en';
    try { if (localStorage.getItem('playground-language') === 'tr') lang = 'tr'; } catch (_) {}
    buttons.forEach(btn => btn.addEventListener('click', () => setReadingLanguage(btn.dataset.readingLang)));
    setReadingLanguage(lang);
  } else {
    try { localStorage.setItem('playground-language', document.documentElement.lang); } catch (_) {}
  }
})();