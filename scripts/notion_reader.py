"""Read approved Notion data with the original retry behavior."""
import os, json, urllib.request, urllib.error, urllib.parse, time, shutil, html, uuid, re
from pathlib import Path
from html.parser import HTMLParser
from datetime import datetime, timezone
TOKEN = os.environ.get('NOTION_TOKEN', '')

def api(method, path, body=None):
    if not TOKEN:
        raise SystemExit('Missing NOTION_TOKEN secret.')
    req = urllib.request.Request('https://api.notion.com/v1/' + path,
        data=None if body is None else json.dumps(body).encode(), method=method,
        headers={'Authorization': 'Bearer ' + TOKEN, 'Notion-Version': '2025-09-03', 'Content-Type': 'application/json'})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                data = json.load(res)
            time.sleep(.35)
            return data
        except urllib.error.HTTPError as err:
            if err.code in (429, 500, 502, 503, 504) and attempt < 4:
                time.sleep(max(2 ** attempt, int(err.headers.get('Retry-After', '1'))))
                continue
            raise SystemExit(f'Notion API returned HTTP {err.code}. Check access and schema.') from None
    raise SystemExit('Notion API request failed.')

def paginate(method, path, body=None):
    cursor = None
    while True:
        params = dict(body or {}, page_size=100)
        if cursor:
            params['start_cursor'] = cursor
        result = api(method, path + '?' + urllib.parse.urlencode(params) if method == 'GET' else path, None if method == 'GET' else params)
        yield from result['results']
        if not result.get('has_more'):
            break
        cursor = result['next_cursor']

def plain(parts):
    return ''.join(p.get('plain_text', '') for p in parts)
def select(props, key):
    return (props[key]['select'] or {}).get('name', '')
