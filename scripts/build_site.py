"""Build the static site. Run from repository root."""
import os, json, urllib.request, urllib.error, urllib.parse, time, shutil, html, uuid, re
from pathlib import Path
from html.parser import HTMLParser
from datetime import datetime, timezone
from notion_reader import api, paginate, plain, select
from content_renderer import esc, render_blocks
from site_copy import SECTIONS, META_TR, TR_COPY, VOICE_COPY
from site_ui import ASSETS, EXTRA, READING_JS, MATH_JS, SEARCH_JS, search_text, search_panel, page, language_groups, metadata, section_posts, bilingual, make_tiles

def build():
    sources = [s for s in paginate('POST','search',{'query':'Content Library','filter':{'property':'object','value':'data_source'}}) if plain(s.get('title', [])) == 'Content Library']
    if len(sources) != 1:
        raise SystemExit('Expected exactly one accessible Content Library data source.')
    source_id = str(uuid.UUID(sources[0]['id']))
    props = api('GET','data_sources/'+source_id)['properties']
    expected = {'Title':'title','Category':'select','Content Type':'select','Language':'select','Status':'select','Summary':'rich_text','Featured':'checkbox','Publish Date':'date','Tags':'multi_select'}
    if any(props.get(k, {}).get('type') != v for k,v in expected.items()):
        raise SystemExit('Content Library schema mismatch.')
    posts = []
    for p in paginate('POST',f'data_sources/{source_id}/query',{'filter':{'or':[{'property':'Status','select':{'equals':'Ready'}},{'property':'Status','select':{'equals':'Published'}}]}}):
        q = p['properties']
        if p.get('archived') or p.get('in_trash') or select(q,'Status') not in ('Ready','Published'): continue
        title = plain(q['Title']['title']).strip(); category = select(q,'Category'); lang = select(q,'Language'); typ = select(q,'Content Type')
        if not title or not category or lang not in ('EN','TR') or not typ:
            raise SystemExit('An approved post lacks Title, Category, Language or Content Type.')
        date = (q['Publish Date']['date'] or {}).get('start','')
        if date and date[:10] > datetime.now(timezone.utc).date().isoformat(): continue
        ident = uuid.UUID(p['id']).hex
        body = render_blocks(paginate('GET',f"blocks/{p['id']}/children"), lang)
        if not body.strip(): raise SystemExit('An approved post has no body. Add text or set Draft.')
        pair=plain(q.get('Article Key', {}).get('rich_text', [])).strip().casefold()
        source=(q.get('Original Language', {}).get('select') or {}).get('name','')
        method=(q.get('Writing Method', {}).get('select') or {}).get('name','')
        posts.append(dict(id=ident,title=title,category=category,lang=lang,typ=typ,summary=plain(q['Summary']['rich_text']),featured=q['Featured']['checkbox'],date=date[:10],body=body,pair=pair,source=source,method=method,tags=[t['name'] for t in q['Tags']['multi_select'] if t.get('name')]))
    pairs={}
    for p in posts:
        if not p['pair']: continue
        group=pairs.setdefault(p['pair'],{})
        if p['lang'] in group: raise SystemExit('Duplicate approved language for an Article Key. Check Content Library.')
        group[p['lang']]=p
    for group in pairs.values():
        if len(group)==2:
            if group['TR']['category'] != group['EN']['category']: raise SystemExit('Linked articles must have the same Category.')
            origins={p['source'] for p in group.values() if p['source']}
            if len(origins)>1: raise SystemExit('Linked articles must agree on Original Language.')
    posts.sort(key=lambda p:(p['featured'],p['date'],p['title']), reverse=True)
    out=Path('_site'); out.mkdir(exist_ok=True); (out/'posts').mkdir(exist_ok=True)
    for name in ('index.html','style.css','script.js','social-preview.jpg'): shutil.copyfile(name,out/name)
    shutil.copytree('experiments/2026-wrapped', out/'experiments/2026-wrapped', dirs_exist_ok=True)
    with (out/'style.css').open('a',encoding='utf-8') as css_file:
        css_file.write((ASSETS / "responsive.css").read_text(encoding="utf-8"))
    (out/'reading-language.js').write_text(READING_JS,encoding='utf-8')
    (out/'math-render.js').write_text(MATH_JS,encoding='utf-8')
    (out/'content-search.js').write_text(SEARCH_JS,encoding='utf-8')
    def card(p, searchable=True):
        attrs=''
        tag_html=''
        if searchable:
            content=' '.join([p['title'],p['summary'],p['category'],META_TR.get(p['category'],p['category']),p['typ'],META_TR.get(p['typ'],p['typ']),*p['tags'],search_text(p['body'])])
            attrs=f' data-search="{esc(content)}" data-tags="{esc(json.dumps(p["tags"],ensure_ascii=False))}"'
            if p['tags']: tag_html='<div class="post-tags">'+''.join(f'<span>{esc(t)}</span>' for t in p['tags'])+'</div>'
        return f'<article class="post-card"{attrs}><div class="post-meta">{metadata(p)}</div><h3><a href="posts/{p["id"]}.html">{esc(p["title"])}</a></h3><p>{esc(p["summary"])}</p>{tag_html}</article>'
    (out/'categories').mkdir(exist_ok=True)
    links=[]
    for s in SECTIONS:
        slug,en,tr,symbol,color,cats,desc,desc_tr=s
        selected=section_posts(posts,s)
        en_link=f"{en} · {sum(p['lang']=='EN' for p in selected)}"
        tr_link=f"{tr} · {sum(p['lang']=='TR' for p in selected)}"
        links.append(f'<a href="categories/{slug}.html" {bilingual(en_link,tr_link)}>{esc(en_link)}</a>')
        listing=language_groups(selected,card,prefix='../')
        extra=f'<p><a class="post-link" href="../index.html#lab" {bilingual("Try the mathematics experiment ↗","Matematik deneyini dene ↗")}>Try the mathematics experiment ↗</a></p>' if slug in ('numbers','projects') else ''
        if slug == 'projects': extra += '<p><a class="post-link" href="../experiments/2026-wrapped/" data-en="Explore my 2026 AI Wrapped ↗" data-tr="2026 AI Wrapped deneyimimi keşfet ↗">Explore my 2026 AI Wrapped ↗</a></p>'
        body=f'<p class="eyebrow">{esc(symbol)}</p><h1 {bilingual(en,tr)}>{esc(en)}</h1><p {bilingual(desc,desc_tr)}>{esc(desc)}</p>{extra}{search_panel()}{listing}'
        (out/'categories'/f'{slug}.html').write_text(page(en,body,prefix='../',listing=True),encoding='utf-8')
    unknown=[p for p in posts if not any(p['category'] in s[5] for s in SECTIONS)]
    if unknown: raise SystemExit('Unmapped approved category. Update SECTIONS before publishing.')
    all_cards=language_groups(posts,card)
    library=f'<p class="eyebrow" {bilingual("WRITING","YAZILAR")}>WRITING</p><h1 {bilingual("Things I’ve managed to put into words.","Yazıya dökebildiklerim.")}>Things I’ve managed to put into words.</h1><p {bilingual("Essays, notes, reviews and experiments","Yazılarım, notlarım, yorumlarım ve deneylerim.")}>Essays, notes, reviews and experiments</p><div class="category-links">{"".join(links)}</div>{search_panel()}{all_cards}'
    (out/'library.html').write_text(page('Content Library',library,listing=True),encoding='utf-8')
    for p in posts:
        meta=f'<p class="eyebrow">{metadata(p)}</p>'
        tr=p['lang']=='TR'
        other=pairs.get(p['pair'],{}).get('EN' if tr else 'TR') if p['pair'] else None
        switch=f'<a class="language-link" hreflang="{other["lang"].lower()}" href="{other["id"]}.html">{"Read in English" if tr else "Türkçe oku"} ↗</a>' if other else ''
        notes=[]
        if p['source'] in ('TR','EN'):
            notes.append(('Orijinal dili: '+('Türkçe' if p['source']=='TR' else 'İngilizce')) if tr else ('Originally written in '+('Turkish' if p['source']=='TR' else 'English')))
        methods={'AI-Assisted Translation':('Yapay zekâ destekli çeviri','AI-assisted translation'),'Co-Writing':('Yapay zekâ desteğiyle yazıldı','AI-assisted writing'),'English Original':('İngilizce yazıldı','Written in English'),'Author Original':('Yazarın kendi metni','Author-written')}
        if p['method'] in methods:
            notes.append(methods[p['method']][0 if tr else 1])
            if p['method'] in ('AI-Assisted Translation','Co-Writing'): notes.append('Yayın onayı: yazar' if tr else 'Author approved')
        note=f'<aside class="language-note"><small>{esc(" · ".join(notes))}</small></aside>' if notes else ''
        back='← Tüm yazılar' if tr else '← All writing'
        body=f'<div class="article-nav"><a href="../library.html">{back}</a>{switch}</div>{meta}<h1>{esc(p["title"])}</h1>{p["body"]}{note}'
        (out/'posts'/f'{p["id"]}.html').write_text(page(p['title'],body,p['lang'].lower(),'../'),encoding='utf-8')
    index=(out/'index.html').read_text(encoding='utf-8')
    anchor='<a href="#lab" data-en="The lab"'
    if anchor not in index or '<section id="lab"' not in index: raise SystemExit('Homepage structure changed. Review integration points.')
    tile_start=index.index('<div class="tiles">')
    tile_end=index.index('</section>',tile_start)
    index=index[:tile_start]+make_tiles(posts)+'\n    '+index[tile_end:]
    index=index.replace('data-en="A mind in" data-tr="Sürekli hareket">A mind in','data-en="Curiosity is my" data-tr="Her şey">Curiosity is my').replace('data-en="motion." data-tr="halinde bir zihin.">motion.','data-en="favorite variable." data-tr="merakla başlar.">favorite variable.')
    index=index.replace('</head>','<style>.hero h1{font-size:clamp(47px,5.7vw,83px)}.tiles{grid-template-columns:repeat(4,minmax(0,1fr))}.tile{min-height:200px}.system-details{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.system-details div{padding:18px;border:1px solid #36525a;background:#173943;border-radius:4px}.system-details strong{display:block;font-size:1.2rem}.system-details small{color:#b4c8c7}@media(max-width:1000px){.tiles{grid-template-columns:repeat(2,1fr)}}@media(max-width:520px){.tiles,.system-details{grid-template-columns:1fr}.hero h1{font-size:48px}}</style></head>',1)
    stamp=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    status=f'<section class="section" id="system"><div class="section-head"><div><p class="eyebrow">BEHIND THE PLAYGROUND</p><h2 data-en="How it works." data-tr="Bu site nasıl çalışıyor?">How it works.</h2></div></div><div class="system-details"><div><small data-en="Published content" data-tr="Yayındaki içerik sayısı">Published content</small><strong {bilingual(str(sum(p["lang"]=="EN" for p in posts)),str(sum(p["lang"]=="TR" for p in posts)))}>{sum(p["lang"]=="EN" for p in posts)}</strong></div><div><small data-en="Content last fetched (UTC)" data-tr="Notion verilerinin son alınma zamanı (UTC)">Content last fetched (UTC)</small><strong>{stamp}</strong></div><div><small data-en="Scheduled sync" data-tr="Güncelleme sıklığı">Scheduled sync</small><strong data-en="Hourly · :17" data-tr="Her saat, :17">Hourly · :17</strong></div></div><p style="margin-top:18px;color:#b4c8c7">Notion API → Python → GitHub Actions → GitHub Pages. <span data-en="Built with AI assistance; AI-assisted editing and translation are available on request." data-tr="Bu siteyi yapay zekâ desteğiyle geliştirdim. Yazılarımı istediğimde yapay zekâ ile düzenleyip çevirebiliyorum.">Built with AI assistance; AI-assisted editing and translation are available on request.</span></p><a class="tile-link" href="https://github.com/suedavadi-lab/suedavadi-lab.github.io/actions" data-en="View workflow runs ↗" data-tr="Otomasyonun çalışma kayıtları ↗">View workflow runs ↗</a></section>\n    '
    index=index.replace('<section id="about"',status+'<section id="about"',1)
    index=index.replace(anchor,'<a href="library.html" data-en="Writing" data-tr="Yazılar">Writing</a>\n      '+anchor,1)
    index=index.replace('<section id="lab"', '<section id="wrapped" class="section"><div style="background:#21192f;border:1px solid #65517f;border-radius:16px;padding:32px;color:#eee5ff"><p class="eyebrow" style="color:#a2e4cc" data-en="ANNUAL RECAP · 2026" data-tr="YILIN ÖZETİ · 2026">ANNUAL RECAP · 2026</p><h2 style="color:#c8b3ff">My 2026 AI Wrapped</h2><p data-en="A year of learning, building and digital curiosity." data-tr="Öğrenmek, üretmek ve merak etmekle geçen bir yıl.">A year of learning, building and digital curiosity.</p><a href="experiments/2026-wrapped/" style="color:#a2e4cc" data-en="Explore my 2026 ↗" data-tr="2026 yılımı keşfet ↗">Explore my 2026 ↗</a></div></section><section id="lab"',1)
    recent=language_groups(posts,lambda p: card(p,False),limit=3)
    section='<section id="writing" class="section"><div class="section-head"><div><p class="eyebrow" data-en="CONTENT LIBRARY" data-tr="YAZILAR">CONTENT LIBRARY</p><h2 data-en="Latest writing." data-tr="Son yazılarım">Latest writing.</h2></div><a class="tile-link" href="library.html" data-en="All writing ↗" data-tr="Tüm yazılarım ↗">All writing ↗</a></div>'+recent+'</section>\n    '
    index=index.replace('<section id="lab"',section+'<section id="lab"',1).replace('</head>',EXTRA+'</head>',1)
    index=index.replace('This is version 1.0; automated publishing is a future experiment.','Content Library is built from approved Notion posts.').replace('Bu, 1.0 sürümü; otomatik içerik yayını sonraki deneylerden biri.','Notion’da hazırlayıp yayına onay verdiğim yazılar bu siteye otomatik aktarılıyor.').replace('· v1.0','· v2.3.1')
    # Turkish editorial copy is adapted for natural language, not translated literally.
    tr_copy = TR_COPY
    for original, localized in tr_copy.items():
        index=index.replace('data-tr="'+original+'"','data-tr="'+esc(localized)+'"')
    # Apply the approved editorial voice to static interface text only.
    voice_copy = VOICE_COPY
    import re
    def localize_node(match):
        en = html.unescape(match.group(1))
        if en not in voice_copy: return match.group(0)
        new_en, new_tr = voice_copy[en]
        return bilingual(new_en,new_tr)+'>'+esc(new_en)
    index = re.sub(r'data-en="([^"]*)" data-tr="([^"]*)">([^<]*)',localize_node,index)
    def voice_paragraph(en,tr):
        return f'<p {bilingual(en,tr)}>{esc(en)}</p>'
    # Keep the approved two-part introduction together, with a separate paragraph.
    motto = f'<p class="motto" {bilingual(*voice_copy["Think creatively. Prove rigorously. Evolve continuously."])}>{esc(voice_copy["Think creatively. Prove rigorously. Evolve continuously."][0])}</p>'
    index=index.replace(motto,'',1)
    hero_end=esc(voice_copy["A little mathematics, a little cinema, a lot of curiosity. Exploring ideas, building useful things and learning along the way."][0])+'</p>'
    index=index.replace(hero_end,hero_end+voice_paragraph(*voice_copy["Think creatively. Prove rigorously. Evolve continuously."]),1)
    about_extra=voice_paragraph("This site is my attempt to make room for all those characters. I'm curious to see how well they'll get along.","Bu site de biraz bütün bu karakterlere yer açma çabam. Hepsinin aynı anda ne kadar uyumlu çalışacağını ben de merak ediyorum.")
    index=index.replace('<div class="socials">',about_extra+'<div class="socials">',1)
    index=index.replace('>Source code ↗</a>',' data-en="Source code ↗" data-tr="Kaynak kod ↗">Source code ↗</a>')
    index=index.replace('<p class="eyebrow">BEHIND THE PLAYGROUND</p>','<p class="eyebrow" data-en="BEHIND THE PLAYGROUND" data-tr="PERDE ARKASI">BEHIND THE PLAYGROUND</p>')
    index=index.replace('</head>','<style>.hero-copy>p:not(.eyebrow){max-width:46ch}.hero-copy>p+ p{margin-top:12px}.hero h1{font-size:clamp(42px,5.1vw,73px);overflow-wrap:anywhere}.hero-copy>.primary{margin-top:16px}</style></head>',1)
    missing=[s for s in ("My mind is a little","Kafamın içi biraz","Yazıya dökebildiklerim.","Kendi içimde birçok karakteri oynayan biriyim bence.") if s not in index]
    if missing: raise SystemExit('Expected personality text missing. Check homepage structure.')
    error_body='<p class="eyebrow">404</p><h1 '+bilingual("Apparently, I missed something here too.","Belli ki burada da bir şeyleri gözden kaçırmışım.")+'>Apparently, I missed something here too.</h1><p><a href="/index.html" '+bilingual("Back home","Ana sayfaya dön")+'>Back home</a></p>'
    (out/'404.html').write_text(page('404',error_body,prefix='/',listing=True),encoding='utf-8')
    (out/'index.html').write_text(index,encoding='utf-8')
    print(f'Build complete: {len(posts)} approved post(s). Drafts excluded. No Notion changes made.')

if __name__ == '__main__': build()
