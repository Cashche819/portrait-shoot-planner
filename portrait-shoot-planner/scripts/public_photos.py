"""Anonymous candidate collection. No browser, credentials, retries or paid APIs."""
import argparse
import hashlib
import html
import io
import json
from datetime import datetime, timezone
from pathlib import Path
import re
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit, urlunsplit, parse_qsl, urlencode
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler

from PIL import Image
import search360
import wechat_public as wx

WX = 'mp.weixin.qq.com'
RESTRICTED = re.compile(r'当前环境异常|访问过于频繁|访问异常，请验证|完成验证后|安全验证后|登录后继续|请先登录|请输入验证码|<title[^>]*>[^<]*(?:验证|登录|captcha|access denied)', re.I)


class StopSource(Exception):
    """Never retry a challenged or unrecognized response."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, image=False):
    # No cookie jar, browser profile, proxy, referrer, custom UA or redirect.
    limit = (16 if image else 6) * 1024 * 1024
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(url, timeout=14) as r:
            buf = r.read(limit + 1)
            if len(buf) > limit:
                raise ValueError('SIZE_LIMIT')
            if image and not r.headers.get_content_type().startswith('image/'):
                raise StopSource('UNEXPECTED_IMAGE_RESPONSE')
    except HTTPError as e:
        if 300 <= e.code < 400 and re.search('captcha|verify|/login', (e.headers or {}).get('Location',''), re.I):
            raise StopSource('VERIFICATION_REQUIRED') from None
        if e.code in (404, 410):
            raise ValueError('NOT_FOUND') from None
        raise StopSource('HTTP_' + str(e.code)) from None
    except OSError:
        raise StopSource('NETWORK_ERROR') from None
    if image:
        if buf.lstrip().startswith(b'<'):
            raise StopSource('UNEXPECTED_IMAGE_RESPONSE')
        return buf
    text = buf.decode('utf-8-sig', 'replace')
    if RESTRICTED.search(text):
        raise StopSource('VERIFICATION_REQUIRED')
    return text


def public_url(raw, kind):
    if not isinstance(raw, str) or not raw or len(raw) > 2048:
        return None
    raw = html.unescape(raw)
    if re.search(r'[\x00-\x20\\]|(?:token|cookie|session|signature|auth|pass_ticket|access_key|key|ticket|uin)=',raw,re.I):
        return None
    try:
        u = urlsplit(raw)
    except ValueError:
        return None
    if u.scheme not in ('https', 'http') or not u.netloc or not u.path.startswith('/'):
        return None
    host, path, query = u.netloc.lower(), u.path, u.query
    if kind == 'note':
        if host not in ('www.xiaohongshu.com', 'xiaohongshu.com') or not re.fullmatch(
                r'/(?:explore|discovery/item)/[a-fA-F0-9]{24}/?', path):
            return None
        query = ''
    elif kind == 'xhs':
        if host != 'ci.xiaohongshu.com' and not re.fullmatch(r'(?:sns-webpic|sns-img|sns-na-img)[a-z0-9-]*\.xhscdn\.com', host):
            return None
        if query and not query.startswith(('imageView2/', 'imageMogr2/')):
            return None
    elif kind == 'post':
        if host != WX:
            return None
        if re.fullmatch(r'/s/[a-zA-Z0-9_-]{10,64}/?', path):
            query = ''
        elif path == '/s':
            args = dict(parse_qsl(query))
            if not all(re.fullmatch(r'[a-zA-Z0-9_+=/-]+', args.get(k, '')) for k in ('__biz','mid','idx','sn')):
                return None
            query = urlencode([(k, args[k]) for k in ('__biz','mid','idx','sn')])
        else:
            return None
    elif kind == 'wechat':
        if host not in ('mmbiz.qpic.cn','mmbiz.qlogo.cn') or not re.fullmatch(
                r'/(?:[a-z]+_)?mmbiz(?:_[a-z]+)?/[a-zA-Z0-9_-]+/[0-9]+', path):
            return None
        if any(k not in ('wx_fmt','wxfrom','wx_lazy','wx_co','tp','from','fmt') for k, _ in parse_qsl(query,keep_blank_values=True)):
            return None
    elif kind == 'feed':
        if host != 'raw.githubusercontent.com' or query or not path.endswith('.json'):
            return None
    else:
        return None
    return urlunsplit(('https', host, path, query, ''))


def keywords(q):
    q = ' '.join(q.split())
    if not q or len(q) > 64 or re.search(r'[/\\@:：=]|\d{7}|体重|身高|身份证|手机号|微信号|\d+\s*(?:cm|kg|岁|斤)',q,re.I):
        raise ValueError('仅输入公开地点、动作或风格词')
    return q


def xhs_index(text, q):
    script = re.search(r'<script\b[^>]*\bid=["\']initData["\'][^>]*>(.*?)</script>',text,re.S)
    if not script:
        raise StopSource('INDEX_UNRECOGNIZED')
    rows = json.loads(script[1]).get('list')
    anchors = [terms for terms in (('台阶','阶梯','楼梯','石阶'),('长椅','长凳','座椅','椅子'),
               ('栏杆','护栏','扶手','围栏'),('栈桥','栈道','步道'),('红墙','红色墙'),
               ('斑马线','人行横道')) if any(word in q for word in terms)]
    if not isinstance(rows, list):
        raise StopSource('INDEX_UNRECOGNIZED')
    ranked = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        post = public_url(row.get('link'), 'note')
        img = public_url(row.get('img'), 'xhs')
        title = str(row.get('title',''))[:160]
        if not post or not img or re.search('购物笔记|壁纸|玄关|家具|头像|沙发|背景图',title):
            continue
        score = sum(3 for word in q.split() if word.lower() in title.lower())
        score += sum(8 for terms in anchors if any(word in title for word in terms))
        score += len(re.findall('拍照|人像|写真|约拍|坐姿|街拍|摆姿|机位|侧坐|回眸|构图|姿势', title))
        if score:
            ranked.append((score,dict(title=title,post=post,images=[img],evidence='external_image_index')))
    return [r for _,r in sorted(ranked,key=lambda t:-t[0])]


def wx_record(item, origin, q=None):
    if str(item.get('item_show_type')) != '8':
        return None
    post = public_url(item.get('link') or item.get('url'), 'post')
    images = item.get('share_imageinfo')
    title = str(item.get('title') or '')[:256]
    if not post or not isinstance(images,list) or not images:
        return None
    if q and not all(w.lower() in title.lower() for w in q.split()):
        return None
    # Keep source positions even if a URL is invalid or repeated. Never add covers.
    return dict(title=title,post=post,images=[public_url(i.get('cdn_url'),'wechat')
                if isinstance(i,dict) else None for i in images],evidence=origin)


def wx_feed(text, q):
    def records(node, depth=0):
        if depth > 16:
            return
        if isinstance(node,dict):
            record = wx_record(node,'public_json_type_8',q)
            if record:
                yield record
            for value in node.values():
                yield from records(value, depth+1)
        elif isinstance(node,list):
            for value in node:
                yield from records(value,depth+1)
        elif isinstance(node,str) and node.lstrip().startswith(('{','[')) and 'share_imageinfo' in node:
            try:
                inner = json.loads(node)
            except ValueError:
                return
            yield from records(inner,depth+1)
    return list(records(json.loads(text)))


def wx_page(text, post, title):
    info=wx.gallery(text)
    if not info:
        return None
    _,images=info
    meta=wx.Metadata()
    meta.feed(text)
    link=public_url(meta.url,'post') or public_url(post,'post')
    return wx_record(dict(link=link,title=meta.title or title,item_show_type=8,
                          share_imageinfo=images),'public_page_type_8')


def wx_search(q, report, index_only=False):
    report.update(mode='external_post_index',index=wx.SEARCH+quote(q),candidates=[],
                  indexed_links=0,inspected_pages=0)
    page=fetch(report['index'])
    ranked=wx.candidates(page,q,public_url)
    if not ranked:
        # A plain public permalink can also appear in a conventional result page.
        status,rows=search360.parse(page)
        for row in rows:
            post=public_url(row['url'],'post')
            if post:
                ranked.append((0,dict(title=wx.clean(row['title']),lookup=post,
                                      status='UNVERIFIED'),post))
        if not ranked and status!='NO_RESULTS' and not re.search('暂无相关结果|未找到相关|没有找到相关',page):
            raise StopSource('INDEX_UNRECOGNIZED')
    report['candidates']=[item for _,item,_ in ranked]
    report['indexed_links']=len(ranked)
    if index_only:
        return
    for _,item,href in ranked[:3]:
        report['inspected_pages']+=1
        report['phase']='post'
        try:
            page=fetch(href)
            record=wx_page(page,href,item['title'])
        except StopSource as exc:
            item['status']=str(exc)
            raise
        except ValueError:
            item['status']='UNREADABLE'
            continue
        if not record:
            item['status']='NO_CANONICAL_LINK' if wx.gallery(page) else 'NOT_CONFIRMED'
            continue
        record['index_account']=item.get('account','')
        record['index_date']=item.get('date','')
        item.update(status='TYPE_8',post=record['post'])
        yield record


def discover(site, q, report, feed, post_url=None, index_only=False):
    if site == 'xhs':
        report['mode']='external_image_index'
        url = 'https://image.so.com/i?q=' + quote(q + ' 小红书')
        report['index'] = url
        yield from xhs_index(fetch(url),q)
    elif post_url:
        report.update(index=post_url, inspected_pages=1,mode='known_public_post')
        record=wx_page(fetch(post_url),post_url,'')
        if record:
            yield record
    elif feed:
        report['mode']='bounded_feed'
        report['index'] = feed
        yield from wx_feed(fetch(feed),q)
    else:
        yield from wx_search(q,report,index_only)


def inspect(data):
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>25000000 or getattr(im,'is_animated',False):
                raise ValueError('UNSUPPORTED')
            im.load()
            if min(im.size)<600 or max(im.size)<1000:
                raise ValueError('TOO_SMALL')
            digest=hashlib.sha256(str(im.size).encode()+im.convert('RGB').tobytes()).hexdigest()
            return im.width,im.height,digest,im.format.lower()
    except (OSError,Image.DecompressionBombError):
        raise ValueError('INVALID_IMAGE') from None


def collect(site,q,out,limit,feed=None,post_url=None,index_only=False):
    report = dict(site=site,query=q,checked=datetime.now(timezone.utc).isoformat(),
                  groups=[],saved=0,attempted=0,approved=0,status='RUNNING')
    seen,urls,posts=set(),set(),set()
    try:
        for group in discover(site,q,report,feed,post_url,index_only):
            if group['post'] in posts and site=='wechat':
                continue
            posts.add(group['post'])
            images=group.pop('images')
            group.update(expected=len(images),frames=[],complete=False)
            report['groups'].append(group)
            for n,url in enumerate(images,1):
                row=dict(position=n,source=url,status='PENDING')
                group['frames'].append(row)
                if not url or url in urls:
                    row['status']='DUPLICATE_URL' if url else 'UNSUPPORTED_URL'
                    continue
                urls.add(url)
                report['attempted']+=1
                report['phase']='image'
                try:
                    data=fetch(url,True)
                    w,h,digest,ext=inspect(data)
                    row.update(width=w,height=h,pixel_sha256=digest)
                    if digest in seen:
                        row['status']='DUPLICATE_IMAGE'
                    else:
                        seen.add(digest)
                        name=f'{site}-{len(report["groups"]):02}-{n:02}-{digest[:10]}.{ext}'
                        with (out/name).open('xb') as f:
                            f.write(data)
                        row.update(file=name,status='REVIEW')
                        report['saved']+=1
                except ValueError as exc:
                    row['status']=str(exc)
                except StopSource as exc:
                    row['status']=str(exc)
                    raise
                if report['saved']>=limit or report['attempted']>=limit+3:
                    break
            group['complete']=(site=='wechat' and len(group['frames'])==len(images)
                               and all(i['status']=='REVIEW' for i in group['frames']))
            if report['saved']>=limit or report['attempted']>=limit+3 or len(report['groups'])>=30:
                break
        report['status']='CANDIDATES' if report['saved'] else ('NO_USABLE_IMAGES' if posts else 'NO_VERIFIED_MATCH')
        if report.get('indexed_links') and not posts:
            report['status']='INDEX_ONLY' if index_only else 'NO_CONFIRMED_ALBUM'
    except StopSource as exc:
        report['status']=str(exc)
        report['stopped_at']=report.get('phase','post' if report.get('inspected_pages') else 'index')
    except (ValueError,AttributeError,RecursionError):
        report['status']='INDEX_UNRECOGNIZED'
    report.pop('phase',None)
    report['unique_links']=len(posts)
    report['complete_groups']=sum(g['complete'] for g in report['groups'])
    report['hd_complete_groups']=sum(g['complete'] and all(min(i['width'],i['height'])>=1080
                                           for i in g['frames']) for g in report['groups'])
    report['review_only']=True
    (out/(site+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('-q',type=keywords)
    p.add_argument('--site',choices=('both','xhs','wechat'),default='both')
    p.add_argument('--limit',type=int,default=None,help='每站图片上限，1–20。微信默认 20，小红书默认 9')
    p.add_argument('--out',type=Path,required=True)
    source=p.add_mutually_exclusive_group()
    source.add_argument('--wx-index-only',action='store_true',help='仅检索元宝公众号频道，不访问微信原帖')
    source.add_argument('--wx-post',help='已独立核实可公开访问的贴图链接，单帖不计为关键词发现')
    source.add_argument('--wx-feed',help='公开 GitHub 原始 JSON 地址，仅在此清单内匹配标题')
    args=p.parse_args()
    if args.wx_index_only and args.site!='wechat':
        p.error('仅检索公众号时指定 --site wechat')
    post_url=public_url(args.wx_post,'post')
    if args.wx_post is not None:
        if not post_url or args.site!='wechat' or args.q:
            p.error('单帖模式只接受 --site wechat --wx-post 公开贴图链接，不能传入检索词')
    elif not args.q:
        p.error('需要检索词 -q')
    feed=public_url(args.wx_feed,'feed')
    if args.wx_feed is not None and (not feed or args.site=='xhs'):
        p.error('需要公开的 raw.githubusercontent.com JSON 地址和微信模式')
    if (args.limit is not None and not 1<=args.limit<=20) or args.out.exists():
        p.error('请使用新的输出目录和 1–20 的图片上限')
    args.out.mkdir(parents=True,mode=0o700)
    reports=[]
    for site in (('xhs','wechat') if args.site=='both' else (args.site,)):
        if reports and reports[-1].get('stopped_at') == 'index' and not feed:
            report = dict(site=site,query=args.q,status='SKIPPED_INDEX_STOP',unique_links=0,saved=0)
            (args.out/(site+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        else:
            report=collect(site,args.q,args.out,args.limit or (20 if site=='wechat' else 9),feed,post_url,args.wx_index_only)
        reports.append(report)
        print(site,report['status'],'索引',report.get('indexed_links','—'),'核对页面',report.get('inspected_pages','—'),
              '有图链接',report['unique_links'],'图片',report['saved'],'完整组',report.get('complete_groups',0),flush=True)
    if args.wx_index_only and reports[0]['status']=='INDEX_ONLY':
        return 0
    return 0 if all(r['status']=='CANDIDATES' and (r['site']=='xhs' or
                    r['complete_groups']==len(r['groups'])) for r in reports) else 2


if __name__=='__main__':
    raise SystemExit(main())
