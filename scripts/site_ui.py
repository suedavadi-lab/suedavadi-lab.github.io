"""HTML components, category cards, search, and language controls."""
import os, json, urllib.request, urllib.error, urllib.parse, time, shutil, html, uuid, re
from pathlib import Path
from html.parser import HTMLParser
from datetime import datetime, timezone
from content_renderer import esc
from site_copy import SECTIONS, META_TR
ASSETS = Path(__file__).resolve().parent / "assets"
MATH_HEAD = '''<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/katex.min.css" integrity="sha384-WwGtaC6ywCHxA5cstpj/3+xIZvTez8dq2IcBQaXRkenHZ7FVVq1ZROtURwfbtTlG" crossorigin="anonymous"><script defer src="https://cdn.jsdelivr.net/npm/katex@0.19.1/dist/katex.min.js" integrity="sha384-a1WQdjRj162i159OYq041X6I4K8NenkrI09LlPmiHg0YOb7CR+wJOraXwK9abpnE" crossorigin="anonymous"></script><style>.article-media{margin:28px 0}.article-media img{max-width:100%;height:auto;border-radius:6px;display:block;margin:auto}.article-media figcaption{font-size:.85rem;color:#b4c8c7;margin-top:10px;text-align:center}.pdf-card{display:flex;gap:20px;flex-wrap:wrap;padding:20px;background:#173943;border:1px solid #36525a;border-radius:6px}.tex-block{overflow-x:auto;padding:14px 0;margin:16px 0}.tex-inline{white-space:normal}</style>'''

MATH_JS = (ASSETS / 'math-render.js').read_text(encoding="utf-8")
SEARCH_JS = (ASSETS / 'content-search.js').read_text(encoding="utf-8")
READING_JS = (ASSETS / 'reading-language.js').read_text(encoding="utf-8")
EXTRA = "<style>" + (ASSETS / "reading.css").read_text(encoding="utf-8") + "</style>"
SEARCH_CSS = "<style>" + (ASSETS / "search.css").read_text(encoding="utf-8") + "</style>"
class SearchText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
    def handle_data(self, data):
        self.parts.append(data)

def search_text(body):
    parser=SearchText(); parser.feed(body); parser.close()
    return ' '.join(' '.join(parser.parts).split())

def search_panel():
    return '<div class="search-panel" hidden><label for="post-search"><span '+bilingual('Find something to read','Bir şeyler ara')+'>Find something to read</span><input id="post-search" type="search" autocomplete="off"></label><label for="tag-filter"><span '+bilingual('Filter by tag','Etikete göre filtrele')+'>Filter by tag</span><select id="tag-filter"></select></label><button type="button" id="clear-search" '+bilingual('Clear','Temizle')+'>Clear</button><p role="status" aria-live="polite" id="search-status"></p></div>'
def page(title, body, lang='en', prefix='', listing=False):
    nav_label='Yazılar' if lang=='tr' else 'Writing'
    home_label='Ana sayfa' if lang=='tr' else 'Home'
    nav_attrs=bilingual('Writing','Yazılar') if listing else ''
    home_attrs=bilingual('Home','Ana sayfa') if listing else ''
    controls='<div class="reading-language" aria-label="Language"><button type="button" data-reading-lang="en" aria-pressed="true">EN</button><button type="button" data-reading-lang="tr" aria-pressed="false">TR</button></div>' if listing else ''
    script=f'<script src="{prefix}reading-language.js" data-listing="{"yes" if listing else "no"}" defer></script>'
    search_head=SEARCH_CSS if 'class="search-panel"' in body else ''
    search_script=f'<script src="{prefix}content-search.js" defer></script>' if search_head else ''
    math_head=MATH_HEAD if 'data-tex=' in body else MATH_HEAD[MATH_HEAD.index('<style>'):]
    math_script=f'<script src="{prefix}math-render.js" defer></script>' if 'data-tex=' in body else ''
    return f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)} | Digital Playground</title><link rel="stylesheet" href="{prefix}style.css">{EXTRA}{math_head}{search_head}</head><body><header class="shell topbar"><a class="brand" href="{prefix}index.html"><span class="monogram">sv<span>.</span></span><span class="brand-name">DIGITAL<br>PLAYGROUND</span></a><nav><a href="{prefix}library.html" {nav_attrs}>{nav_label}</a></nav>{controls}</header><main class="reading">{body}</main><footer class="shell footer"><span>Digital Playground · Sueda Vadi</span><a href="{prefix}index.html" {home_attrs}>{home_label}</a></footer>{script}{math_script}{search_script}</body></html>'''

def language_groups(posts, card, limit=None, prefix=''):
    groups=[]
    for lang, empty in [('EN','Nothing written here in English yet.'),('TR','Henüz buraya Türkçe bir şey yazmadım.')]:
        selected=[p for p in posts if p['lang']==lang]
        if limit is not None: selected=selected[:limit]
        items=''.join(card(p) for p in selected).replace('href="posts/',f'href="{prefix}posts/') or f'<p>{empty}</p>'
        groups.append(f'<div class="post-list" data-content-lang="{lang.lower()}">{items}</div>')
    return ''.join(groups)
def metadata(p):
    cat,typ=p['category'],p['typ']
    if p['lang']=='TR': cat,typ=META_TR.get(cat,cat),META_TR.get(typ,typ)
    return f'{esc(cat)} · {esc(typ)} · {p["lang"]} {esc(p["date"])}'

def section_posts(posts, section):
    return [p for p in posts if p['category'] in section[5]]

def bilingual(en, tr):
    return f'data-en="{esc(en)}" data-tr="{esc(tr)}"'

def make_tiles(posts):
    tiles=[]
    for i,s in enumerate(SECTIONS,1):
        slug,en,tr,symbol,color,cats,desc,desc_tr=s
        count_en=sum(p['lang']=='EN' for p in section_posts(posts,s))
        count_tr=sum(p['lang']=='TR' for p in section_posts(posts,s))
        label_en=f"{count_en} published " + ("article" if count_en==1 else "articles")
        label_tr=f'{count_tr} içerik' if count_tr else 'Henüz içerik yok' 
        tiles.append(f'<a class="tile" style="background:{color}" href="categories/{slug}.html"><span class="tile-number">{i:02d} / {esc(symbol)}</span><h3 {bilingual(en,tr)}>{esc(en)}</h3><p {bilingual(desc,desc_tr)}>{esc(desc)}</p><span class="tile-link" {bilingual(label_en+" ↗",label_tr+" ↗")}>{esc(label_en)} ↗</span></a>')
    return '<div class="tiles">'+''.join(tiles)+'</div>'
