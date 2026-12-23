"""Search 360 for public source leads. Never submit a private brief or session."""
import argparse, json, re, subprocess
from html.parser import HTMLParser
from urllib.parse import urlsplit,quote
from datetime import datetime
from pathlib import Path

class Results(HTMLParser):
    def __init__(self):
        super().__init__()
        self.heading=False
        self.url=''
        self.parts=[]
        self.items={}
    def handle_starttag(self, tag, attrs):
        if tag=='h3':self.heading=True
        if self.heading and tag=='a':
            a=dict(attrs)
            self.url=a.get('data-mdurl') or a.get('href') or ''
            self.parts=[]
    def handle_data(self, s):
        if self.url:self.parts.append(s)
    def handle_endtag(self, tag):
        if tag=='h3':self.heading=False
        if tag not in ('a','h3') or not self.url:return
        url,self.url=self.url,''
        try:u=urlsplit(url)
        except ValueError:return
        title=''.join(self.parts).strip()
        if not title or title in ('反馈','·反馈') or u.scheme not in ('https','http') or not u.hostname or u.username:return
        if u.hostname in ('www.so.com','image.so.com','info.so.com','ai.so.com') or re.search('token=|signature=|sessionid=|cookie=',url,re.I):return
        kind='wechat_link' if u.hostname=='mp.weixin.qq.com' and u.path.startswith('/s') else 'web_lead'
        self.items[url]=dict(title=title,url=url,kind=kind)

def parse(body):
    if re.search(r'访问验证|安全验证后继续|验证您不是机器人|访问异常，请验证',body):return 'VERIFICATION_REQUIRED',[]
    parser=Results()
    parser.feed(body)
    if parser.items:return 'LEADS',list(parser.items.values())
    if '抱歉，未找到相关搜索结果' in body:return 'NO_RESULTS',[]
    return 'PAGE_UNRECOGNIZED',[]

def search(q):
    url='https://www.so.com/s?q='+quote(q)
    try:
        raw=subprocess.check_output(['curl','-fsSL','--compressed','--max-time','18',url],stderr=subprocess.DEVNULL)
        state,items=parse(raw.decode('utf8','replace'))
    except (OSError,subprocess.CalledProcessError):
        state,items='NETWORK_ERROR',[]
    return dict(query=q,search_url=url,status=state,leads=items,checked=datetime.now().astimezone().isoformat(timespec='minutes'))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('-q',action='append',required=True,help='公开地点或匿名动作词，每个查询用一次 -q')
    p.add_argument('--out',required=True,type=Path)
    args=p.parse_args()
    records=[]
    for q in dict.fromkeys(args.q):
        if len(q)>120 or re.search(r'/Users/|https?://|\d{11}|[\w.]+@[\w.]|体重|身高|身份证|手机号',q):p.error('仅可使用公开关键词')
        r=search(q)
        records.append(r)
        if r['status'] not in ('LEADS','NO_RESULTS'):break
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x',encoding='utf8') as f:json.dump(records,f,ensure_ascii=False,indent=2)
    for r in records:print(r['status'],len(r['leads']))
