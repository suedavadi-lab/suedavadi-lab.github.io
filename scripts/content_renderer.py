"""Render approved Notion blocks and safely copy supported media."""
import os, json, urllib.request, urllib.error, urllib.parse, time, shutil, html, uuid, re
from pathlib import Path
from html.parser import HTMLParser
from datetime import datetime, timezone
def esc(text):
    return html.escape(str(text), quote=True)

def rich(parts):
    output = []
    for p in parts:
        if p.get('type') == 'equation':
            output.append(math_markup(p.get('equation', {}).get('expression', ''), False))
            continue
        value = esc(p.get('plain_text', '')).replace('\n', '<br>')
        for flag, tag in [('code', 'code'), ('bold', 'strong'), ('italic', 'em'), ('strikethrough', 's'), ('underline', 'u')]:
            if p.get('annotations', {}).get(flag):
                value = f'<{tag}>{value}</{tag}>'
        url = p.get('href') or ''
        if urllib.parse.urlsplit(url).scheme in ('http', 'https'):
            value = f'<a href="{esc(url)}" rel="noopener noreferrer">{value}</a>'
        output.append(value)
    return ''.join(output)

# Only approved pages reach these functions. Never publish signed Notion URLs.
ASSET_DIR = Path('_site/assets/media')
MAX_FILE_BYTES = 15 * 1024 * 1024
MAX_TOTAL_BYTES = 150 * 1024 * 1024
media_bytes = 0

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

media_opener = urllib.request.build_opener(NoRedirect())

def math_markup(expression, display):
    tag = 'div' if display else 'span'
    mode = 'block' if display else 'inline'
    return f'<{tag} class="tex-{mode}" data-tex="{esc(expression)}">{esc(expression)}</{tag}>'

def safe_hosted_url(url):
    u = urllib.parse.urlsplit(url)
    host = u.hostname or ''
    # Notion supplies signed URLs; restrict outbound downloads to its known storage hosts.
    aws = re.fullmatch(r'(?:[a-z0-9.-]+\.)?s3(?:[.-][a-z0-9-]+)?\.amazonaws\.com', host)
    notion = host in {'secure.notion-static.com', 'prod-files-secure.s3.us-west-2.amazonaws.com', 'file.notion.so', 'files.notion.so'}
    return u.scheme == 'https' and not u.username and not u.password and u.port in (None,443) and bool(aws or notion)

def media_extension(data, kind):
    if data.startswith(b'%PDF-') and kind != 'image': return 'pdf'
    if kind == 'pdf': return None
    if data.startswith(b'\x89PNG\r\n\x1a\n'): return 'png'
    if data.startswith(b'\xff\xd8\xff'): return 'jpg'
    if data[:6] in (b'GIF87a', b'GIF89a'): return 'gif'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP': return 'webp'
    return None

def download_media(url, ident, kind):
    global media_bytes
    if not safe_hosted_url(url):
        raise SystemExit('Unsupported Notion storage host. No file was published.')
    try:
        # No Notion token, cookies or other credentials sent to storage hosts.
        with media_opener.open(urllib.request.Request(url), timeout=30) as response:
            data = response.read(MAX_FILE_BYTES+1)
    except (OSError, ValueError):
        raise SystemExit('Notion media download failed. Check the attachment and retry.') from None
    if len(data) > MAX_FILE_BYTES or media_bytes + len(data) > MAX_TOTAL_BYTES:
        raise SystemExit('Media limit exceeded (15 MiB/file or 150 MiB/build). Reduce file size.')
    ext = media_extension(data, kind)
    if not ext:
        raise SystemExit('Unsupported or invalid media. Use PNG, JPEG, GIF, WebP or PDF.')
    name = f'{uuid.UUID(ident).hex}.{ext}'
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    (ASSET_DIR/name).write_bytes(data)
    media_bytes += len(data)
    return f'../assets/media/{name}', ext

def render_media(block, lang):
    kind = block['type']; data = block[kind]
    caption = rich(data.get('caption', []))
    alt = plain(data.get('caption', [])) or ('Yazı görseli' if lang == 'TR' else 'Article illustration')
    if data.get('type') == 'external':
        url = data.get('external', {}).get('url', '')
        u = urllib.parse.urlsplit(url)
        if u.scheme != 'https' or not u.hostname or u.username or u.password:
            raise SystemExit('External media must use a public HTTPS link.')
        # External files are links only; do not download arbitrary user-provided URLs.
        label = 'Dış bağlantıyı aç' if lang == 'TR' else 'Open external attachment'
        content = f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">{label} ↗</a>'
    elif data.get('type') == 'file':
        url = data.get('file', {}).get('url', '')
        path, ext = download_media(url, block['id'], kind)
        if ext == 'pdf':
            label = 'PDF’yi aç' if lang == 'TR' else 'Open PDF'
            dl = 'İndir' if lang == 'TR' else 'Download'
            content = f'<div class="pdf-card"><a href="{path}" target="_blank" rel="noopener noreferrer">{label} ↗</a><a href="{path}" download>{dl} ↓</a></div>'
        else:
            content = f'<img src="{path}" alt="{esc(alt)}" loading="lazy" decoding="async">'
    else:
        raise SystemExit('Unsupported attachment. Upload the file directly to Notion.')
    return '<figure class="article-media">'+content+(f'<figcaption>{caption}</figcaption>' if caption else '')+'</figure>'
def render_blocks(blocks, lang='EN'):
    out, current_list = [], None
    for block in blocks:
        kind = block['type']; data = block.get(kind, {})
        # Fail safely instead of silently exposing linked pages or losing content.
        if kind not in {'paragraph', 'heading_1', 'heading_2', 'heading_3', 'quote', 'bulleted_list_item', 'numbered_list_item', 'code', 'divider', 'equation', 'callout', 'image', 'pdf', 'file'}:
            raise SystemExit(f'Unsupported Notion block: {kind}. Keep this page Draft until support is added.')
        if block.get('has_children') and kind not in {'bulleted_list_item', 'numbered_list_item', 'callout', 'paragraph', 'quote'}:
            raise SystemExit('Unsupported nested block. Keep this page Draft.')
        tag = {'bulleted_list_item':'ul','numbered_list_item':'ol'}.get(kind)
        if current_list and current_list != tag:
            out.append(f'</{current_list}>'); current_list = None
        if tag and tag != current_list:
            out.append(f'<{tag}>'); current_list = tag
        content = rich(data.get('rich_text', []))
        children = render_blocks(paginate('GET', f"blocks/{block['id']}/children"), lang) if block.get('has_children') else ''
        if tag: out.append(f'<li>{content}{children}</li>')
        elif kind == 'divider': out.append('<hr>')
        elif kind == 'code': out.append(f"<pre><code>{esc(plain(data.get('rich_text', [])))}</code></pre>")
        elif kind == 'equation': out.append(math_markup(data.get('expression', ''), True))
        elif kind in ('image','pdf','file'): out.append(render_media(block, lang))
        else:
            t = {'paragraph':'p','heading_1':'h2','heading_2':'h3','heading_3':'h4','quote':'blockquote','callout':'blockquote'}[kind]
            out.append(f'<{t}>{content}</{t}>{children}')
    if current_list: out.append(f'</{current_list}>')
    return '\n'.join(out)
