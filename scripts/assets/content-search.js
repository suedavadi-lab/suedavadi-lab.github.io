(() => {
  const panel = document.querySelector('.search-panel');
  if (!panel) return;
  const input = document.getElementById('post-search');
  const select = document.getElementById('tag-filter');
  const status = document.getElementById('search-status');
  const normalize = s => s.toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i');
  const groups = Array.from(document.querySelectorAll('.post-list[data-content-lang]'));
  let activeLang;
  function tags(card) { return JSON.parse(card.dataset.tags || '[]'); }
  function apply() {
    const lang = document.documentElement.lang === 'tr' ? 'tr' : 'en';
    const group = groups.find(g => g.dataset.contentLang === lang);
    if (!group) return;
    const cards = Array.from(group.querySelectorAll('.post-card[data-search]'));
    if (lang !== activeLang) {
      const previous = select.value;
      select.replaceChildren(new Option(lang === 'tr' ? 'Tüm etiketler' : 'All tags', ''));
      const choices = [...new Set(cards.flatMap(tags))].sort((a,b) => a.localeCompare(b,lang));
      choices.forEach(t => select.add(new Option(t,t)));
      if (choices.includes(previous)) select.value = previous;
      activeLang = lang;
    }
    input.placeholder = lang === 'tr' ? 'Başlık, içerik veya etiket…' : 'Title, text or tag…';
    const terms = normalize(input.value).trim().split(/\s+/).filter(Boolean);
    let shown = 0;
    cards.forEach(card => {
      const haystack = normalize(card.dataset.search);
      const match = terms.every(t => haystack.includes(t)) && (!select.value || tags(card).includes(select.value));
      card.hidden = !match;
      if (match) shown++;
    });
    const filtering = terms.length > 0 || !!select.value;
    status.textContent = !cards.length ? '' : shown === 0 ? (lang === 'tr' ? 'Aradığın şey burada yokmuş.' : 'Nothing matched that search.') : (lang === 'tr' ? `${shown} / ${cards.length} yazı` : `${shown} of ${cards.length} posts`);
    if (!filtering && !cards.length) status.textContent = '';
  }
  input.addEventListener('input',apply);
  select.addEventListener('change',apply);
  document.getElementById('clear-search').addEventListener('click', () => { input.value=''; select.value=''; apply(); input.focus(); });
  new MutationObserver(apply).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
  panel.hidden=false;
  apply();
})();