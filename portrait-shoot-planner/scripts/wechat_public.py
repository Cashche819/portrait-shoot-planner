"""Read public results and photo lists. Never evaluate a page or persist transient links."""
import html
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit, parse_qsl, quote

SEARCH = 'https://so.qq.com/isearch?tab=weixin_article&query='


def result_url(raw):
    """Accept only public result links, with the search engine's query intact."""
    if not isinstance(raw, str) or len(raw) > 2048 or not raw.isascii():
        return None
    if re.search(r'[\x00-\x20\\#]', raw):
        return None
    try:
        u = urlsplit(raw)
        if (u.netloc != 'mp.weixin.qq.com' or u.path != '/s' or
                u.scheme not in ('http', 'https')):
            return None
        args = parse_qsl(u.query, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return None
    values = dict(args)
    if len(args) != 5 or set(values) != {'src','timestamp','ver','signature','new'}:
        return None
    if any(not values[k].isdigit() for k in ('src','timestamp','ver','new')):
        return None
    if not re.fullmatch(r'[A-Za-z0-9*+_/=. -]{12,1024}', values['signature']):
        return None
    return 'https://mp.weixin.qq.com/s?' + u.query


class Cards(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.card = self.field = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'article':
            self.card = {}
            self.field = None
        if self.card is None or tag != 'a':
            return
        try:
            meta = json.loads(a.get('data-log') or '{}')
        except ValueError:
            return
        if not isinstance(meta, dict):
            return
        self.field = meta.get('linkid')
        if self.field == 'title':
            self.card['href'] = a.get('href','')
        if self.field == 'cover' and re.fullmatch(r'\d{5,30}', str(meta.get('docid',''))):
            self.card['id'] = str(meta['docid'])

    def handle_data(self, data):
        if self.card is not None and self.field in ('source','title','summary'):
            self.card[self.field] = self.card.get(self.field,'') + data

    def handle_endtag(self, tag):
        if tag == 'a':
            self.field = None
        if tag == 'article' and self.card is not None:
            if self.card.get('title') and self.card.get('href'):
                self.rows.append(self.card)
            self.card = self.field = None


def clean(text):
    text = re.sub(r'https?://\S+|\S*(?:signature|token|cookie|ticket)=\S*','',text,flags=re.I)
    return ' '.join(text.split())[:170]


def candidates(text, q, public_url):
    parser = Cards()
    parser.feed(text)
    seen = set()
    rows = []
    for item in parser.rows:
        title = clean(item['title'])
        url = result_url(item['href']) or public_url(item['href'],'post')
        if not title or not url:
            continue
        source = re.split(r'https?://mp\.weixin\.qq\.com',item.get('source',''))
        account = clean(source[0])
        date = clean(source[-1]) if len(source)>1 else ''
        key = item.get('id') or (account,title,date)
        if key in seen:
            continue
        seen.add(key)
        terms = [word for word in q.split() if word in title]
        summary = item.get('summary','')
        # A short caption prioritizes inspection only. It never proves item type.
        score = (len(terms), int(bool(re.search('写真|拍照|人像|摄影|约拍|客片|姿势|坐姿',title))),
                 int(len(summary)<120))
        public = dict(account=account, title=title, date=date, matched=terms,
                      lookup=SEARCH+quote((account+' '+title).strip()), status='UNVERIFIED')
        rows.append((score,public,url))
    return sorted(rows,key=lambda x:x[0],reverse=True)


class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.url = self.title = ''

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag=='meta' and a.get('property')=='og:url':
            self.url = a.get('content','')
        elif tag=='link' and a.get('rel')=='canonical':
            self.url = a.get('href','')
        elif tag=='meta' and a.get('property')=='og:title':
            self.title = clean(a.get('content') or '')


# Only parse literal arrays. Do not evaluate JS, decode computed expressions or
# fall back to a global search for cdn_url (includes thumbnails and watermarks).
ARRAY = re.compile(r"""\b(share_imageinfo|picture_page_info_list)\b['"]?\s*[:=]\s*(?=\[)""")
LEX = re.compile(r"""\s+|//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[a-zA-Z_$][\w$]*|.""", re.S)


def literal_array(text, start):
    stack = []
    frames = []
    current = None
    field = None
    for match in LEX.finditer(text,start,min(len(text),start+800000)):
        token = match[0]
        if token.isspace() or token.startswith(('//','/*')):
            continue
        if token in ('"', "'", '`'):
            return None
        if token in ('[','{','('):
            if len(stack)==1:
                if token!='{' or current is not None:
                    return None
                current = {}
            stack.append(token)
            field = None
        elif token in (']','}',')'):
            if not stack or stack.pop() != {']':'[','}':'{',')':'('}[token]:
                return None
            if len(stack)==1:
                frames.append(current)
                current = None
            elif not stack:
                return frames
            field = None
        elif len(stack)==1 and token!=',':
            return None
        elif len(stack)==2:
            if field=='cdn_url' and token==':':
                field='value'
            elif field=='value':
                if token[0] not in ('"',"'") or 'cdn_url' in current:
                    return None
                raw=token[1:-1].replace(r'\/','/').replace(r'\u0026','&').replace(r'\x26','&')
                current['cdn_url']=html.unescape(raw)
                field='end'
            elif field=='end' and token!=',':
                return None
            else:
                field='cdn_url' if token.strip('"\'')=='cdn_url' else None
    return None


def gallery(text):
    types = set(re.findall(r"""\bitem_show_type\b['"]?\s*[:=]\s*['"]?(\d+)""", text))
    if types!={'8'}:
        return None
    arrays=[]
    for match in ARRAY.finditer(text):
        items=literal_array(text,match.end())
        if items is None:
            return None
        if items and any(x.get('cdn_url') for x in items):
            if arrays:
                return None
            arrays.append((match[1],items))
    return arrays[0] if arrays else None
