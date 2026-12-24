#!/usr/bin/env python3
"""只检索微信读书的公众号文章。小红书仅保留离线资料解析。"""
import argparse
import json
import os
import html
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

try:
    from playwright.sync_api import Error as BrowserError, sync_playwright
except ImportError:
    sys.exit("请先安装 Playwright 1.51 或更高版本及 Google Chrome")

HOME = {"xhs": "https://www.xiaohongshu.com/explore", "wechat": "https://weread.qq.com/"}
if sys.platform == "darwin":
    BASE = Path.home() / "Library/Application Support"
elif os.name == "nt":
    BASE = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
else:
    BASE = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
PROFILES = BASE / "portrait-shoot-planner"
CARDS = {"xhs": 'section.note-item,section:has(a[href*="/search_result/"]),section:has(a[href*="/explore/"]),section:has(a[href*="/note/"])',
         "wechat": ".search_list_item"}
LABEL = {"xhs": "小红书笔记", "wechat": "微信读书 · 搜一搜公众号文章"}

def search_url(site, query):
    q = quote(query, safe="")
    if site == "xhs":
        return "https://www.xiaohongshu.com/search_result?keyword=" + q + "&source=web_explore_feed"
    return "https://search.weixin.qq.com/cgi-bin/newsearchweb/userclientjump?path=page/search/weread&query=" + q + "&platform=pc"

MANUAL_ONLY = "小红书已停用自动登录和浏览。请使用公开索引或摄影师手动保存的材料。"

def require_wechat(*sites):
    if any(site != "wechat" for site in sites):
        raise ValueError(MANUAL_ONLY)

def launch(p, site, headless):
    require_wechat(site)
    profile = PROFILES / site
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    PROFILES.chmod(0o700)
    return p.chromium.launch_persistent_context(str(profile), channel="chrome", headless=headless,
             accept_downloads=False, viewport={"width": 1280, "height": 850}, timeout=20000)

def visit(page, url):
    response = page.goto(url, wait_until="domcontentloaded", timeout=25000)
    return response.status if response else 0

def auth(page, site):
    if urlsplit(page.url).hostname != urlsplit(HOME[site]).hostname:
        return "UNKNOWN"
    if page.get_by_text("登录",exact=True).filter(visible=True).count() or page.locator(".login-modal:visible,.login-container:visible,#login-btn:visible").count():
        return "LOGIN_REQUIRED"
    if site == "wechat":
        if page.get_by_text(re.compile("^(我的书架|继续阅读|退出登录)$")).filter(visible=True).count():
            return "SIGNED_IN"
    elif (page.get_by_text("我",exact=True).filter(visible=True).count() or
          page.locator('.side-bar a[href*="/user/profile/"]:visible, .side-bar-component a[href*="/user/profile/"]:visible').count()):
        return "SIGNED_IN"
    return "UNKNOWN"

def login(p, sites, seconds, callback=None):
    require_wechat(*sites)
    active = {}
    saw_login=set()
    for site in sites:
        ctx = None
        try:
            ctx = launch(p, site, False)
            page = ctx.pages[0]
            visit(page, HOME[site])
            active[site] = ctx, page
            try:
                if auth(page,site)!="SIGNED_IN":page.get_by_text("登录",exact=True).first.click(timeout=4500)
            except BrowserError:
                pass
            if auth(page,site)!="SIGNED_IN":print(site, "请在官方页面自行登录。若有查询请保留窗口，结束后会自动关闭。", flush=True)
        except BrowserError:
            if ctx and site not in active:
                ctx.close()
            print(site, "BROWSER_OR_NETWORK_ERROR", flush=True)
    deadline = time.monotonic()+seconds
    ok = set()
    while active and time.monotonic()<deadline:
        for site, (ctx, page) in list(active.items()):
            try:
                if not page.is_closed():
                    warning=state(page.locator("body").inner_text(timeout=1800),0)
                    if warning=="VERIFICATION_REQUIRED" or "/website-login/captcha" in page.url:
                        continue  # Wait for the user to finish verification in the official window.
                    if warning in ("NETWORK_RESTRICTED","RATE_LIMITED"):
                        print(site,"平台已限制访问，请在官方页面确认。",flush=True)
                        ctx.close()
                        active.pop(site)
                        continue
                    status=auth(page,site)
                    if status=="LOGIN_REQUIRED":saw_login.add(site)
                    # A changed or collapsed sidebar can hide the account label.
                    # Check the query once after the login form disappears.
                    probe=(site=="xhs" and callback and site in saw_login and
                           status=="UNKNOWN" and urlsplit(page.url).hostname=="www.xiaohongshu.com")
                    if status!="SIGNED_IN" and not probe:continue
                    page.wait_for_timeout(1500)
                    if auth(page,site)=="LOGIN_REQUIRED" or gate(page,0,200) in WALLS:continue
                    print(site, "CHECKING_SEARCH" if probe else "SIGNED_IN", flush=True)
                    if callback:callback(site,ctx)
                    ok.add(site)
                ctx.close()
            except BrowserError:
                pass
            active.pop(site)
        time.sleep(1)
    for ctx, page in active.values():
        ctx.close()
    for site in set(sites)-ok:
        print(site, "SESSION_UNCONFIRMED", flush=True)
    return 0 if len(ok)==len(sites) else 2

def source_url(site, raw):
    """Keep public identifiers only. Never persist a browser session or a signed note URL."""
    try:
        u = urlsplit(raw)
    except ValueError:
        return ""
    if u.scheme != "https":
        return ""
    if site == "xhs":
        m = re.fullmatch(r"/(?:explore|search_result|note)/([0-9a-fA-F]{24})/?", u.path)
        return "https://www.xiaohongshu.com/explore/"+m[1] if m and u.netloc=="www.xiaohongshu.com" else ""
    if u.netloc != "mp.weixin.qq.com":
        return ""
    if re.fullmatch(r"/s/[A-Za-z0-9_-]+/?", u.path):
        return "https://mp.weixin.qq.com"+u.path.rstrip("/")
    params = dict(parse_qsl(u.query))
    if u.path not in ("/s", "/s/") or not all(params.get(k) for k in ("__biz","mid","idx","sn")):
        return ""
    return "https://mp.weixin.qq.com/s?" + urlencode([(k,params[k]) for k in ("__biz","mid","idx","sn","chksm") if params.get(k)])

def state(text, n, http=200, login_wall=False):
    if http==461 or re.search("当前网络存在风险|网络环境存在风险|安全限制|网络不安全",text):
        return "NETWORK_RESTRICTED"
    if http==429 or re.search("访问频繁|操作频繁|请求太频繁|搜索次数已达上限|访问频次异常|Requests too frequent",text):
        return "RATE_LIMITED"
    if re.search("安全验证|请完成验证|环境异常|拖动滑块|验证码验证|请验证|Scan with logged-in",text):
        return "VERIFICATION_REQUIRED"
    if login_wall or http==401 or re.search("登录后(才|可|查|搜|看)|请先登录|登录已过期|扫码登录|登录查看更多|登录后继续",text):
        return "LOGIN_REQUIRED"
    if http>=400:
        return "HTTP_ERROR"
    if n:
        return "OK"
    if re.search("没有找到相关|暂无搜索结果|没有搜索结果|暂无相关(内容|结果)|未找到相关|没有搜到相关",text):
        return "NO_RESULTS"
    if re.search("加载中|正在搜索", text):
        return "LOADING_TIMEOUT"
    return "PAGE_UNRECOGNIZED"

def gate(page, count, http):
    text = page.locator("body").inner_text(timeout=2500)
    if "/website-login/captcha" in page.url:
        return "VERIFICATION_REQUIRED"
    if len(text)<500:
        warning=state(text,0,http)
        if warning in ("NETWORK_RESTRICTED","RATE_LIMITED","VERIFICATION_REQUIRED"):
            return warning
    return state(text if not count else " ".join(page.locator(
        '[role="dialog"]:visible,.login-container:visible,.verify-container:visible,.captcha-container:visible'
        ).all_inner_texts()), count, http,
        page.locator('.login-modal:visible,.login-container:visible,#login-btn:visible').count()>0)

def read_card(card, site):
    def pick(selector):
        x = card.locator(selector).first
        return " ".join(x.inner_text(timeout=1400).split())[:240] if x.count() else ""
    if site == "wechat":
        title, author, date = map(pick, [".article__title-text",".source__title",".source__text.date"])
        a = card.locator('a[href*="mp.weixin.qq.com/"]').first
    else:
        title = pick('.title,.note-title') or pick('a[href*="/search_result/"] span,a.cover span')
        author = pick('a.author .name,.author-name,.nick-name,.name') or pick('a[href*="/user/profile/"]')
        date = pick(".time,.date")
        # A generic explore anchor may precede the actual search cover.
        for selector in ('a.cover[href]', 'a[href*="/search_result/"]','a[href*="/explore/"],a[href*="/note/"]'):
            for raw in card.locator(selector).evaluate_all("aa=>aa.map(a=>a.href)"):
                public=source_url(site,raw)
                if public:
                    return dict(title=title,author=author,date_text=date,url=public),raw
        return dict(title=title,author=author,date_text=date,url=""),""
    raw = a.evaluate("a=>a.href") if a.count() else ""
    return dict(title=title,author=author,date_text=date,url=source_url(site,raw)), raw

WALLS={"NETWORK_RESTRICTED","LOGIN_REQUIRED","VERIFICATION_REQUIRED","RATE_LIMITED"}
def detail_page(page,site,expected,http=200):
    wx=site=="wechat"
    root="#js_content" if wx else "#noteContainer, .note-container, .note-detail-mask"
    for tick in range(20):
        present=page.locator(root).filter(visible=True).count()
        status=gate(page,present,http)
        if status not in ("LOADING_TIMEOUT","PAGE_UNRECOGNIZED"):
            break
        page.wait_for_timeout(350)
    if status!="OK":
        return {"status":status}
    if not expected or source_url(site,page.url)!=expected:
        return {"status":"URL_CHANGED"}
    selector=("#js_content img" if wx else
              ", ".join(r+" .swiper-slide:not(.swiper-slide-duplicate) img" for r in root.split(", ")))
    # Only aggregate DOM evidence. No image URLs or session material in logs.
    for attempt in range(6):
        if wx and attempt in (1,3,5):
            page.mouse.wheel(0,650)
            page.wait_for_timeout(300)
        stats=page.locator(selector).evaluate_all("""arr=>{
            const urls=new Set(), loaded=new Set();
            for(const i of arr){
                const live=i.currentSrc || i.src || "";
                const candidate=i.dataset.src || live;
                if(/^https:/.test(candidate))urls.add(candidate);
                // WeChat substitutes a rendered CDN variant for the lazy-load URL.
                if(!/^https:/.test(live) || !i.complete ||
                    i.naturalWidth<360 || i.naturalHeight<360)continue;
                const rect=i.getBoundingClientRect(), style=getComputedStyle(i);
                if(rect.width>0 && rect.height>0 && style.visibility!=="hidden" &&
                   style.opacity!=="0")loaded.add(live);
            }
            return {image_elements:urls.size,loaded_large:loaded.size};
        }""")
        if stats["loaded_large"]>=2 or (stats["loaded_large"] and stats["image_elements"]==1):break
        page.wait_for_timeout(250)
    status=gate(page,page.locator(root).filter(visible=True).count(),http)
    if status!="OK":return {"status":status}
    if source_url(site,page.url)!=expected:return {"status":"URL_CHANGED"}
    return dict(status="OPENED",**stats)

def clicked_article(page,card,check):
    old=page.url
    opened=[]
    def remember(p):opened.append(p)
    page.on("popup",remember)
    url=""
    try:
        card.locator(".article__title-text").first.click(timeout=3500)
        for _ in range(32):
            target=opened[0] if opened else page
            url=source_url("wechat",target.url)
            if url:
                if check:return url,detail_page(target,"wechat",url)
                target.wait_for_load_state("domcontentloaded",timeout=6000)
                status=gate(target,1,200) if target.locator("#js_content").count() else gate(target,0,200)
                return url,({"status":status} if status in WALLS else None)
            if target.url!=old and "wappoc_appmsgcaptcha" in target.url:
                return "",{"status":"VERIFICATION_REQUIRED"}
            page.wait_for_timeout(180)
        return "",None
    except BrowserError:
        return url,{"status":"DETAIL_ERROR"}
    finally:
        page.remove_listener("popup",remember)
        for child in opened:
            if not child.is_closed():child.close()
        if not page.is_closed() and page.url!=old:
            page.go_back(wait_until="domcontentloaded",timeout=12000)
            page.locator(CARDS["wechat"]).first.wait_for(timeout=6500)

def inspect(ctx,site,raw):
    require_wechat(site)
    page=ctx.new_page()
    try:
        return detail_page(page,site,source_url(site,raw),visit(page,raw))
    except BrowserError:
        return {"status":"DETAIL_ERROR"}
    finally:
        page.close()

def metrics(records):
    summary={}
    for site in dict.fromkeys(x["site"] for x in records):
        subset=[x for x in records if x["site"]==site]
        rows=[r for x in subset for r in x["results"]]
        def unique(test):
            return len({r["url"] for r in rows if r["url"] and test(r.get("detail",{}))})
        summary[site]=dict(states=[x["status"] for x in subset],cards=len(rows),
           links=unique(lambda d:True),opened=unique(lambda d:d.get("status")=="OPENED"),
           multi_image_pages=unique(lambda d:d.get("loaded_large",0)>=2))
    return summary

STOP = {"NETWORK_RESTRICTED","LOGIN_REQUIRED","VERIFICATION_REQUIRED","RATE_LIMITED","HTTP_ERROR","LOADING_TIMEOUT","PAGE_UNRECOGNIZED","NETWORK_ERROR","BROWSER_ERROR"}

def search(ctx, site, item, limit, details, cache=None):
    require_wechat(site)
    if cache is None:cache={}
    page=ctx.new_page()
    try:
        restricted = []
        if site=="xhs":
            def check_status(response):
                if response.status == 461 and urlsplit(response.url).hostname in {"edith.xiaohongshu.com","www.xiaohongshu.com"}:
                    restricted.append(461)
            page.on("response",check_status)
        http=visit(page,item["search_url"])
        item["http"]=http
        cards=page.locator(CARDS[site]).filter(visible=True)
        for _ in range(24):
            page.wait_for_timeout(500)
            if restricted:
                item.update(status="NETWORK_RESTRICTED",component_http=461)
                return
            status=gate(page,cards.count(),http)
            if status not in ("LOADING_TIMEOUT","PAGE_UNRECOGNIZED"):
                break
        if status!="OK":
            item["status"]=status
            return
        if urlsplit(page.url).hostname!=urlsplit(item["search_url"]).hostname:
            item["status"]="PAGE_UNRECOGNIZED"
            return
        seen=set()
        # Hydration can lag behind the first visible card. Scroll only on demand.
        for _ in range(3):
            if cards.count()>=limit or cards.count() < 4:break
            before=cards.count()
            page.mouse.wheel(0,750)
            page.wait_for_timeout(950)
            status=gate(page,cards.count(),http)
            if restricted or status in WALLS:
                item["status"]="NETWORK_RESTRICTED" if restricted else status
                return
            if cards.count()<=before:break
        page.evaluate("window.scrollTo(0,0)")
        page.wait_for_timeout(400)
        for i in range(min(cards.count(),limit*2)):
            if len(item["results"])>=limit:
                break
            card=cards.nth(i)
            if card.locator("xpath=self::*[contains(@class,'query-note-item')]").count():
                continue
            row,raw=read_card(card,site)
            if not row["title"] and not (site=="xhs" and row["url"]):
                continue
            detail=None
            if site=="wechat" and not row["url"] and not raw:
                row["url"],detail=clicked_article(page,card,len(item["results"])<details)
                if detail and detail["status"] in WALLS:
                    item["status"]=detail["status"]
                    return
            key=row["url"] or (row["title"],row["author"])
            if key in seen:
                continue
            seen.add(key)
            row["status"]="CANDIDATE" if row["url"] else "LINK_UNRESOLVED"
            item["results"].append(row)
            if row["url"] and len(item["results"])<=details:
                url=row["url"]
                if detail is None:
                    detail=cache.get(url) or (inspect(ctx,site,raw) if raw else {"status":"DETAIL_ERROR"})
                row["detail"]=detail
                if detail["status"]=="OPENED":cache[url]=detail
                if restricted or detail["status"] in WALLS:
                    item["status"]="NETWORK_RESTRICTED" if restricted else detail["status"]
                    return
            if row["url"] and row["url"] in cache:row["detail"]=cache[row["url"]]
        item["status"]="OK" if item["results"] else "PAGE_UNRECOGNIZED"
        if any(not r["url"] or (r.get("detail") and r["detail"]["status"]!="OPENED") for r in item["results"]):
            item["status"]="PARTIAL"
    finally:
        page.close()

def run(p, args, sites, active=None):
    require_wechat(*sites)
    records=[]
    for site in sites:
        ctx=active
        blocked=""
        cache={}
        try:
            for q in dict.fromkeys(args.query):
                item=dict(site=site, query=q, search_url=search_url(site,q), status="PENDING", results=[])
                records.append(item)
                if blocked:
                    item.update(status="SKIPPED",reason=blocked)
                    continue
                try:
                    if not ctx:
                        ctx=launch(p,site,args.headless)
                    if site=="wechat":
                        home=ctx.pages[0]
                        if home.url=="about:blank" or urlsplit(home.url).hostname!="weread.qq.com":
                            visit(home,HOME[site])
                            home.wait_for_timeout(2000)
                        item["session"]=auth(home,site)
                    search(ctx,site,item,args.limit,args.inspect,cache)
                    if item.get("session")=="LOGIN_REQUIRED" and item["status"] in ("PAGE_UNRECOGNIZED","LOADING_TIMEOUT","NO_RESULTS"):
                        item["page_state"]=item["status"]
                        item["status"]="LOGIN_REQUIRED"
                except BrowserError as exc:
                    item["status"]="BROWSER_ERROR" if not ctx else "NETWORK_ERROR"
                    item["diagnostic"]=next(iter(re.findall(r"net::ERR_[A-Z_]+",str(exc))),type(exc).__name__)
                if item["status"] in STOP:
                    blocked=item["status"]
                print(site, q, item["status"], len(item["results"]),flush=True)
        finally:
            if ctx and active is None:
                ctx.close()
    return records

def save(folder,records):
    folder.mkdir(exist_ok=True,parents=True)
    stamp=datetime.now().astimezone()
    name=stamp.strftime("search-%Y%m%d-%H%M%S-%f")
    path=folder/(name+".json")
    path.write_text(json.dumps({"at":stamp.isoformat(),"searches":records,"summary":metrics(records)},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    def plain(value):
        clean = html.escape(" ".join(value.split()), quote=False)
        return "".join(chr(92)+c if c in r"\`*_{}[]()#!|" else c for c in clean)
    lines=["# 站内选片线索", "",stamp.isoformat(timespec="minutes"),"",
           "按场景回看原帖。候选尚未逐图核验，正文图片元素数含装饰图，不计入可用摆姿。",""]
    for site,info in metrics(records).items():
        lines.append(f"{LABEL[site]} · 卡片 {info['cards']} · 独立链接 {info['links']} · 原页打开 {info['opened']} · 加载至少两张大图 {info['multi_image_pages']}")
    lines.append("")
    for item in records:
        lines.extend(["## "+LABEL[item["site"]]+" · "+plain(item["query"]),"",
            "[打开站内检索]("+item["search_url"]+")　"+item["status"]+" "+item.get("reason",""),""])
        for r in item["results"]:
            label=plain(r["title"] or "无标题笔记")
            dest="["+label+"]("+r["url"]+")" if r["url"] else label+"（待确认原文）"
            detail=r.get("detail",{})
            count=(" · 图片元素 "+str(detail["image_elements"])) if "image_elements" in detail else ""
            if "loaded_large" in detail:count+=" · 已加载大图 "+str(detail["loaded_large"])
            lines.append("- "+dest+" · "+plain(r["author"] or "待核署名")+" "+plain(r["date_text"])+" "+detail.get("status","")+count)
        lines.append("")
    path.with_suffix(".md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(path)
    return path

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["login","search"])
    parser.add_argument("--site",choices=["both","xhs","wechat"],default="wechat")
    parser.add_argument("-q","--query",action="append",help="仅限公开场地与画面关键词，可重复传入")
    parser.add_argument("--out",type=Path)
    parser.add_argument("--limit",type=int,default=6)
    parser.add_argument("--inspect",type=int,default=None,help="每词核查前 N 条详情，默认 2，0 仅查标题")
    parser.add_argument("--headless",action="store_true")
    parser.add_argument("--seconds",type=int,default=240)
    args=parser.parse_args()
    if args.site!="wechat":parser.error(MANUAL_ONLY)
    if args.inspect is None:args.inspect=min(args.limit,2)
    if args.action=="login" and args.headless:parser.error("扫码登录需要可见窗口")
    if args.query and any(len(q)>100 or re.search(r"https?://|/Users/|\d{11}|[\w.]+@[\w.]|体重|身高|身份证|手机号|cookie=|token=",q,re.I) for q in args.query):
        parser.error("仅使用公开地点与动作词，不输入个人信息和链接")
    sites=list(HOME) if args.site=="both" else [args.site]
    if (args.action=="search" or args.query or args.out) and (not args.query or not args.out or any(not q.strip() for q in args.query)):
        parser.error("search 必须指定 -q 和 --out")
    if not (1<=args.limit<=20 and 0<=args.inspect<=args.limit and 1<=args.seconds<=900):
        parser.error("limit 1–20，inspect 不大于 limit，seconds 1–900")
    os.umask(0o077)
    with sync_playwright() as p:
        if args.action=="login":
            if not args.query:return login(p,sites,args.seconds)
            checked={}
            def verify(site,ctx):
                rows=run(p,args,[site],active=ctx)
                save(args.out,rows)
                checked[site]=rows
            login(p,sites,args.seconds,verify)
            for site in sites:
                if site not in checked:
                    save(args.out,[dict(site=site,query=q,search_url=search_url(site,q),status="SESSION_UNCONFIRMED",results=[]) for q in dict.fromkeys(args.query)])
            return 0 if all(site in checked and all(x["status"] in ("OK","NO_RESULTS") for x in checked[site]) for site in sites) else 2
        records=run(p,args,sites)
        save(args.out,records)
        return 0 if all(r["status"] in ("OK","NO_RESULTS") for r in records) else 2

if __name__=="__main__":
    raise SystemExit(main())
