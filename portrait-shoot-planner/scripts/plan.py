"""Compile the reviewed brief into a common, ordered slide plan. No network calls."""
import hashlib, json, re
from pathlib import Path
from collections import Counter
from urllib.parse import urlsplit
from intake import start
from elements import diversity,index_lines,SCALES
import editions
from boards import preparation,boards,audit_book

WEIGHTS=[25,20,20,15,10,10]
NEEDED={'model','style','styling','weather','camera','pack','shots','backup','wrap'}
def need(test,msg):
    if not test: raise ValueError(msg)
def read(f):return json.loads(Path(f).read_text(encoding='utf8'))
def config():
    a=read(Path(__file__).resolve().parents[1]/'assets/profile.example.json')
    p=Path(__file__).resolve().parents[1]/'assets/personal.json'
    if p.exists():a.update(read(p))
    return a
def valid(s):return isinstance(s,str) and bool(s.strip())
def source_ok(s):
    u=urlsplit(str(s))
    return u.scheme in ('http','https') and bool(u.hostname) and not u.username and not re.search('token=|signature=|sessionid=|cookie=',str(s),re.I)
def chunks(a,n):return [a[i:i+n] for i in range(0,len(a),n)]
def score(a,weights=WEIGHTS):
    need(len(weights)==len(a)==6 and sum(weights)==100 and min(weights)>=0 and
         all(type(x) in (float,int) and 0<=x<=5 for x in a),'评分应为六个 0–5 数值，权重合计 100')
    return round(sum(x*w/5 for x,w in zip(a,weights)),1)
def allowed(t,private):
    return t.get('rights') in ('licensed','owned','permission') or (
        private and not t.get('local') and t.get('rights')=='reference_only'
        and t.get('origin') and t.get('credit') and source_ok(t.get('url'))
        and '未获分发授权' in t.get('license',''))

def visual_key(im):
    """Screen for reposts and mirrors. Crops and near-duplicate poses still need visual review."""
    from PIL import ImageOps
    sample=im.convert('L').resize((17,16))
    def fingerprint(a):
        pix=list(a.getdata())
        return bytes(b>a for i,(a,b) in enumerate(zip(pix,pix[1:])) if i%17!=16)
    return min(fingerprint(sample),fingerprint(ImageOps.mirror(sample)))

def coverage(rows,profile):
    frames=[t for r in rows for t in r['refs']]
    views={r.get('view') for r in rows}
    need(all(v in {'正面','侧面','斜前','背面','低机位','高机位','斜后'} for v in views),'请逐组标明实际视角')
    need(all(t.get('framing') in SCALES and valid(t.get('move')) for t in frames),'请逐帧核对景别和动作，环境空镜与局部细节不计')
    need(all(t.get('human_detail') is True for t in frames if t['framing']=='特写'),'特写须能看清人物动作细节，空镜和静物不计')
    need(all(t.get('feet_visible') is True for t in frames if t['framing']=='全身'),'全身示范须能看清落脚点')
    need(len({t['move'].strip() for t in frames})==len(frames),'同站重复动作不能充数')
    need(all(valid(r.get('element')) and valid(r.get('position')) for r in rows),'缺少场地元素和拍摄站位')
    full=sum(t['framing']=='全身' for t in frames)
    return dict(full=full,views=sorted(views),distinct_actions=len(frames),
                short=full<profile.get('full',10) or len(views)<profile.get('views',4))

def choose(rows,profile,private=False):
    out=[]; reject=[]; keys=set()
    for r in rows:
        why=r.get('reject')
        if not why:
            pts=score(r['scores'],profile.get('weights',WEIGHTS))
            r['points']=pts
            if pts<profile.get('minimum',75) or min(r['scores'][:4])<3:why='风格、人物、场地或动作未达标'
            elif r.get('reviewed') is not True or not r.get('adapt') or not r.get('series'):why='缺看图确认、系列或适配说明'
            elif not 2<=len(r.get('refs',[]))<=3:why='需两三张独立动作'
            elif any(not allowed(t,private) for t in r['refs']):why='授权未确认'
            elif not r.get('action') or r['action'] in keys:why='动作重复或未标'
        if why: reject.append([r['name'],why]);continue
        keys.add(r['action']);out.append(r)
    return out,reject

def legacy(d):
    # Read-only compatibility with v0.3 and the expanded V2 case. No private names in this adapter.
    def b(x):
        i,h,rows,notes,urls=x
        return dict(title=h,items=rows,photos=[d['extra'][i]],notes=notes,links=urls)
    pages=[dict(title=h,tip=t,photos=refs) for h,t,refs in d.get('old',[])]
    pages.extend(b(x) for x in [d['briefs'][0],d.get('makeup'),d['briefs'][1],d.get('camera')] if x)
    finish=[b(d['briefs'][2])]
    if d.get('old'):pages+=finish;finish=[]
    return pages,finish
def music_pages(sites,player):
    """Use only the tracks chosen in this shoot. Never resolve or embed audio."""
    if player is False or player is None:
        return [], {}
    need(valid(player),'请填播放器名称，取消选曲用 false')
    items=[]
    lines={}
    for i,site in enumerate(sites):
        music=site.get('music')
        where=site['name']
        need(isinstance(music,dict) and valid(music.get('cue')),where+' 缺现场选曲或安静拍摄的引导')
        if valid(music.get('quiet')):
            label='不放音乐'
            detail=music['quiet']
        else:
            for key in ('mood','weather','style','title','artist','reason','backup'):
                need(valid(music.get(key)),where+' 选曲缺 '+key)
            label='《'+music['title']+'》 '+music['artist']
            detail='，'.join(music[k] for k in ('weather','style','mood'))+'。'+music['reason']+' '+music['backup']
        items.append([site['time']+'  '+where+'    '+label,detail])
        lines[i]=label+'    '+music['cue']
    return [dict(kind='music',title=player+'选曲建议',items=items)],lines

def build(d,base,check_files=True,readback=False,audit_only=False):
    modern='before' in d or d.get('mode')=='proposal'
    proposal=d.get('mode')=='proposal'
    private=d.get('audience')=='private_study' and d.get('redistribute') is False
    directing=d.get('review_mode')=='directing'
    guided=directing and not proposal and not (readback and all('targets' not in s for s in d['sections']))
    paired=guided and 'stage' in d
    if paired:
        editions.check_stage(d)
        need(d.get('preparation') is not None,'双版缺 preparation')
    if private:need('内部' in d['front'][1],'私人参考须在封面明确标注内部用途')
    warn=[]; audit=[]; seen=set(); domains=Counter(); nphotos=0
    profile={**config(),**d.get('profile',{})} if modern else {}
    if guided:
        for key,minimum in dict(groups=10,photos=26,full=10,views=4).items():
            profile[key]=max(profile[key],minimum)
    elif directing and readback:
        profile.update(groups=8,photos=20)
    if not directing and 'review_mode' not in d:
        profile={**profile,'groups':4,'photos':12,**d.get('profile',{})}
    if modern:
        need(len(d['front'])==4 and all(map(valid,d['front'])),'请补齐封面四项')
        need(isinstance(d['sources'],list) and all(len(x)==2 and valid(x[0]) and source_ok(x[1]) for x in d['sources']),'请核对公共资料出处')
        if not proposal:need(len(d['route'])==3 and all(map(valid,d['route'])),'请补齐动线与转场提醒')
    if proposal:
        need(start(d['brief'],profile)['kit']==d['front'][3],'提案器材与配置不一致')
        need(start(d['brief'],profile)['status']=='PROPOSE','只在风格未定时生成提案')
        before,after=d['before'],[]
        need(2<=len(before)<=4 and len(set(x['title'] for x in before))==len(before),'提供两至四个不同方向')
        for x in before:
            need(x.get('kind')=='style' and 'items' not in x and x.get('links') and len(x.get('photos',[]))>=2,'提案每个方向至少两图和来源')
        need(valid(d.get('direction')) and valid(d.get('recommend')),'写明方向依据及首选')
        after=[dict(kind='choice',title='拍摄风格怎么选',items=[['首选和理由',d['recommend']],['可调整的部分',d['direction']]],photos=[])]
    elif modern:
        state=start(d['brief'],dict(profile,music_library=None) if readback else profile)
        need(state['status']=='READY','先完成问询和风格选择')
        before,after=d['before'],d['after']
        types={x['kind'] for x in before+after}
        need({'model','style','styling','weather','camera','pack'}<={x['kind'] for x in before},'请在 before 数据里补齐准备模块')
        need({'shots','backup','wrap'}<={x['kind'] for x in after},'缺少收尾模块')
        need(any(x.get('photos') and x['kind']=='styling' for x in before),'缺少服化道视觉依据')
        need(any(x.get('links') and x['kind']=='weather' for x in before) or d.get('weather_pending'),'缺天气来源或待查说明')
        need(not NEEDED-types,'缺少模块 '+str(sorted(NEEDED-types)))
        need(all(valid(d.get(k)) for k in ('direction','selection','matching','wind','checked_at')),'补齐风格依据、选片标准、来风、查询时间')
        need(d['selection']==d['brief']['style'],'风格与确认记录不一致')
        need(state['kit']==d['front'][3],'封面器材与当次配置不一致')
        for k in ['xhs','wechat']:
            need(valid(d.get('channels',{}).get(k)),k+' 缺检索状态')
            if d['channels'][k]!='OK':warn.append(k+' '+d['channels'][k])
        if d.get('photographer') and len(set(x for x in d.get('works',[]) if source_ok(x)))<2:
            need(valid(d.get('style_limit')),'明确披露作者作品不足')
            before=list(before)+[dict(kind='limit',title='风格依据待补充',items=[['目前可确认的范围',d['style_limit']]])]
            warn.append('指定作者的独立系列不足，按暂定方向呈现')
        for x in before+after:
            if x['kind']=='style':need(x.get('photos') and x.get('links'),'风格依据缺图或来源')
    else:
        before,after=legacy(d);warn.append('旧版仅兼容读取，未通过新版素材审核')
    def expand(rows):
        pages=[]
        for it in rows:
            photos=it.get('photos',[])
            if 'items' in it:
                need(len(photos)<=1 and it['items'],'说明页放零或一张图且有正文')
                for a,pairs in enumerate(chunks(it['items'],4)):
                    pages.append(dict(it,type='info',items=pairs,title=it['title']+('（续 %d）'%(a+1) if a else ''),photos=photos))
            else:
                need(2<=len(photos)<=3 and valid(it.get('tip')),'对照页需要 2–3 张图和提示')
                pages.append(dict(it,type='comparison',label=it.get('label','拍摄参考')))
        return pages
    pages=[dict(type='front',title=d['front'][0],photos=d['extra'][:1])]
    sites=[] if proposal else d['sections']
    if not proposal:need(len(sites)==len(d['loc'])>0,'站点与机位数不符')
    need(len(set(l['id'] for l in d.get('loc',[])))==len(sites),'重复站点编号')
    per_toc=3 if guided else 7
    toc=[]
    for i in range(0,len(sites),per_toc):
        toc.append(dict(type='route',title=d['route'][0]+('（续）' if i else ''),entries=[],guide=[],photos=d['extra'][1:2]))
    music,lines=[],{}
    if modern and not proposal:
        player=d['brief'].get('music_player')
        if not readback and 'music_player' not in d['brief'] and profile.get('music_player'):
            raise ValueError('请把本次播放器写入 brief.music_player 并逐站选曲，关闭请填 false')
        music,lines=music_pages(sites,player)
        from music_library import music_profile
        profile=music_profile(profile,player)
        if player and profile.get('music_library') and not readback:
            from music_library import verify_music
            if verify_music(profile,d['brief'],sites)=='CACHED':
                warn.append('本次未能在线核对歌单，沿用已保存版本')
    pages.extend(toc);pages.extend(expand(before+music))
    compact=guided and d.get('preparation') is not None
    accepted=[]
    if compact:pages.append(preparation(d['preparation']))
    last=-1
    for i,(s,l) in enumerate(zip(sites,d.get('loc',[]))):
        need(s['keys']==[l['id']],'机位次序不一致')
        site=d['sites'][l['id']]['sites']
        need(1<=len(site)<=3,'每站须有 1–3 张实景')
        rows=s['rows']
        if modern:
            need(all(valid(s.get(k)) for k in ('name','heading','adapt')),'缺少机位标题或适配依据')
            for k in ['camera','elements','approach','cue','alternative','confidence','fallback','subject','wind','must','distance','access']:
                need(valid(l.get(k)),s['name']+' 缺 '+k)
            need(l['access'] in ('outside','inside') and d['brief'].get('scope','both') in ('both',l['access']),'室内外限制不符')
            clocks=re.findall(r'(?:[01]\d|2[0-3]):[0-5]\d',s['time'])
            need(len(clocks)==2 and clocks[0]<clocks[1] and (last==-1 or clocks[0]>=last),'时段无效或重叠')
            last=clocks[1]
            window=[t.replace("：",":").zfill(5) for t in re.findall(r'\d{1,2}[:：]\d\d',d['brief']['period'])]
            if len(window)==2:need(window[0]<=clocks[0] and clocks[1]<=window[1],'超出拍摄时段')
            rows,rejected=choose(rows,profile,private)
            count=sum(len(r['refs']) for r in rows)
            audit.append(dict(site=s['name'],groups=len(rows),photos=count,rejected=rejected,accepted=[[r['name'],r['points']] for r in rows]))
            if directing:
                if paired:
                    for row in rows:
                        for t in row['refs']:
                            if t.get('framing')=='全景':t['framing']='全身'
                audit[-1].update(coverage(rows,profile))
                audit[-1]['sources']=len({t.get('url') or t['file'] for r in rows for t in r['refs']})
                if guided:
                    audit[-1].update(diversity(s,rows,site,profile))
                    gaps=audit[-1]['gaps']
                    if paired:
                        station=audit[-1]
                        station['points']=editions.expansion(s,rows)
                        for point in station['points']:
                            if point['missing']:
                                gaps.append(point['element']+' 缺'+'、'.join(k.replace('全身','全景') for k in point['missing']))
                            if len(point['view'])<2 or len(point['composition'])<2 or len(point['posture'])<2:
                                gaps.append(point['element']+' 需要至少两种身体姿态、方向和构图')
                        if len(set(station['postures'])-{'细节'})<5:gaps.append('身体姿态不足五类')
                        if len(station['compositions'])<6:gaps.append('主构图不足六类')
                        if station['combinations']<10:gaps.append('机位与动作组合不足十种')
                    for label,qty,key in [('动作组',len(rows),'groups'),('参考图',count,'photos'),('全身',audit[-1]['full'],'full')]:
                        if qty<profile[key]:gaps.append(f"{label} {qty}/{profile[key]}")
                    audit[-1]['short']=bool(gaps)
            if len(rows)<profile['groups'] or count<profile['photos'] or audit[-1].get('short'):
                if audit_only and paired:
                    warn.append(s['name']+' '+ '。'.join(audit[-1]['gaps']))
                else:
                    if directing:need(d.get('draft') is True and '草案' in d['front'][0],s['name']+' 请补搜后再出正式版。'+'。'.join(audit[-1].get('gaps',[])))
                    need(valid(s.get('gap')) and isinstance(s.get('retry'),list) and any(map(valid,s['retry'])),'补搜 '+s['name']+'，仍不足请填写 retry 检索记录和 gap 缺口')
                    warn.append(s['name']+' '+s['gap'])
        need(rows,'没有可用动作组，请换机位或继续补搜')
        toc[i//per_toc]['entries'].append([s['time'],s['name'],len(pages)+1])
        pages.append(dict(type='site',title=s['name'],index=i,photos=site))
        if i in lines:
            pages[-1]['music_line']=lines[i]
            origin=s['music'].get('source')
            if valid(origin) and not valid(s['music'].get('quiet')):
                need(not re.search(r'://|/Users/|(?:token|signature|sessionid|cookie)=',origin,re.I),'选曲来源只填公开名称')
                pages[-1]['notes']=['选曲出处 · '+origin]
                for k in ('place','scene','model'):
                    if valid(s['music'].get(k)):pages[-1]['notes'].append(s['music'][k])
        if guided:
            accepted.append((s['name'],rows))
            lookup={t['name']:t for t in s['targets']}
            if audit[-1]['short']:pages[-1]['gap']=s.get('gap')
            if compact:
                packed,guide=boards(s,rows,site,len(pages)+1,ordered=paired)
                if paired:
                    for pg in packed:pg['station_index']=i
                toc[i//per_toc]['guide'].append(guide)
                pages.extend(packed)
                nphotos+=count
                continue
            toc[i//per_toc]['guide'].append(index_lines(rows,len(pages)+1))
        for r in rows:
            if not modern:
                for t in r['refs']:
                    if not t.get('credit'): t['credit']=r.get('credit')
            need(2<=len(r['refs'])<=3 and valid(r['note']),'动作页需 2–3 张图与执行提示')
            pages.append(dict(type='pose',title=r['name'],label=s['name']+'　'+s['time'],tip=r['note'],photos=list(r['refs']),notes=[r.get('adapt',''),r.get('series','')]))
            if guided:
                item=lookup[r['element']]
                heading='条件备选' if item['status']=='条件可用' else l.get('label','实景')
                pages[-1].update(ground=site[item['groundIndex']],how=r['how'],element=item['name'],
                                 badge=heading+' · '+item['name'])
                pages[-1]['notes'].extend([r['position'],r['view'],r['height'],r['composition'],item['feature'],item.get('fallback')])
            nphotos+=len(r['refs'])
    book=audit_book(accepted,d) if guided else None
    if book and book['gaps']:
        warn.extend(book['gaps'])
        if d.get('draft') is True and '草案' in d['front'][0] and compact:
            pages.extend(expand([dict(kind='limit',title='还要补拍或补找的参考',items=[['当前缺口',v] for v in book['gaps']])]))
    pages.extend(expand(after))
    fingerprints={}
    excluded=set()
    for pg in pages:
        need(valid(pg['title']),'缺页标题')
        if pg['type'] in ('front','route'):need(pg['photos'],'封面和目录各需一张图')
        if modern:
            need(not any(re.search(r'/Users/|file:///|[?&](?:token|signature|sessionid|cookie)=',str(v),re.I) for v in pg.get('links',[])),'私密链接不得进入备注')
        if pg['type']=='info':need(all(len(x)==2 and all(map(valid,x)) for x in pg['items']),'检查说明文字')
        for t in pg['photos']:
            need(valid(t.get('credit')) and valid(t.get('caption')) and (t.get('local') or source_ok(t.get('url'))),'缺署名、口令或稳定链接')
            if modern:
                need(str(t.get('license','')).strip().lower() not in ('unknown','tbd','待定','未核实','未知','待确认'),'授权未确认')
                need(allowed(t,private) and valid(t.get('license')),'缺使用依据 '+t['file'])
                if t.get('local'):need(t.get('allow_embed') is True,'本地照片未确认嵌入范围')
                if pg['type'] in ('pose','board'):
                    domains[urlsplit(t.get('url','')).hostname or 'local']+=1
                    need(valid(t.get('origin')),'缺来源类型')
            if check_files:
                from PIL import Image
                f=(base/t['file']).resolve()
                if modern:need(f.is_relative_to(base.resolve()),'图片应位于本次目录')
                with Image.open(f) as im:
                    need(im.format in ('JPEG','PNG'),'请使用 JPEG/PNG')
                    t.update(mime=im.get_format_mimetype(),ratio=im.width/im.height)
                    if modern:
                        need(not im.getexif().get(34853),'移除 GPS 信息')
                        if compact and (pg['type']=='site' or pg.get('kind') in ('model','styling')):
                            excluded.add(visual_key(im))
                        if pg['type'] in ('pose','board') or (proposal and pg['type']=='comparison'):
                            h=hashlib.sha256(im.convert('RGB').tobytes()).digest()
                            need(h not in seen,'重复摆姿 '+f.name);seen.add(h)
                            if compact:
                                signature=visual_key(im)
                                need(signature not in fingerprints,'疑似重复或翻转，请复核 '+f.name+' '+fingerprints.get(signature,''))
                                fingerprints[signature]=f.name
                            need(max(im.size)>=650,'像素不足 '+f.name)
                    im.load()
    for key in excluded.intersection(fingerprints):
        raise ValueError('实景、旧照和造型图不能充当摆姿参考 '+fingerprints[key])
    # Already validated on its site page. Never count this repeated image as a pose.
    for pg in pages:
        if 'ground' in pg:
            pg['photos'].append(dict(pg.pop('ground')))
    if private:warn.append('内部阅片含公开作品引用，未获分发授权，不进入测试包或对外稿')
    if modern and not proposal and max(domains.values(),default=0)>.7*nphotos:warn.append('单一域名超过七成，请复核作品、作者和系列多样性')
    summary=dict(book=book,mode='proposal' if proposal else 'field',channels=d.get('channels',{}),slides=len(pages),poses=nphotos,domains=dict(domains),stations=audit,warnings=warn)
    if paired:
        if any(s['short'] for s in audit):
            book['ready']=False
            book['gaps'].extend(s['site']+' '+g for s in audit for g in s['gaps'])
        pages=editions.photographer(d,pages,summary)
    return dict(pages=pages,summary=summary)
