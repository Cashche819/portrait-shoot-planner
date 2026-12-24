"""Image-led guest spreads and a short, editable field appendix."""
import re
from elements import check, filled

def short(value,limit):
    check(filled(value) and '\n' not in value and len(value)<=limit,
          f'请把摘要改成 {limit} 字内的短句，详情保留在原资料中。{str(value)[:32]}')
    return value.strip()

def appendix(d,sites,rest,summary):
    digest=d['digest']
    stations=digest['stations']
    final=d['stage']=='final'
    visit=d.get('visit',{})
    check(set(stations)=={s['keys'][0] for s in d['sections']},'摘要站点与本次路线不符')
    output=[]
    # Keep original supporting facts and credits with each topic, never on guest slides.
    def page(kind,title,items,photos,inputs,notes=(),links=()):
        facts=list(notes)
        refs=list(links)
        for p in inputs:
            facts.extend([p['title'],p.get('tip'),*p.get('notes',[])])
            facts.extend('　'.join(pair) for pair in p.get('items',[]))
            facts.extend('　'.join([k,*v]) for k,v in p.get('groups',[]))
            refs.extend(p.get('links',[]))
            for x in p['photos']:
                refs.append('  '.join(filter(None,[x['credit'],x.get('url'),x['license']])))
        output.append(dict(type='digest',kind=kind,title=title,items=items,photos=photos,
                           notes=list(dict.fromkeys(str(x) for x in facts if x)),links=list(dict.fromkeys(refs))))
    def group(p):
        k=p.get('kind')
        if k in ('model','style','styling'):return 'style'
        if k in ('weather','music','backup'):return 'weather'
        if k in ('shots','venue','local','leads','limit'):return 'visit'
        return 'check'
    parts={k:[p for p in rest if group(p)==k] for k in ('style','weather','visit','check')}
    tasks=[];conditions=[]
    for i,(s,loc,site) in enumerate(zip(d['sections'],d['loc'],sites)):
        key=s['keys'][0]
        a=stations[key]
        rec=visit.get('stations',{}).get(key,{})
        active=[t for t in s['targets'] if t['status']!='排除']
        names=[t['name'] for t in active]
        check(set(a['checks'])==set(names),s['name']+' 逐点试拍摘要需对应所有有效元素')
        details=[loc[k] for k in ('camera','elements','approach','subject','distance','wind','must','cue','alternative','confidence','fallback')]
        details.extend([s['adapt'],site.get('gap'),*[t.get('verify') for t in active]])
        details.extend(rec.get(k) for k in ('evidence','position','distance','light','wind','access','transfer','fallback','revision'))
        details.extend(rec.get('elements',{}).values())
        details.extend(t['element']+' 补'+'、'.join(t['missing']) for t in summary['stations'][i]['points'] if t['missing'])
        links=[v['source'] for v in loc.get('evidence',[])]
        label=short(s['time']+'  '+s['name'],23)
        ix=a.get('photo',0)
        check(type(ix)==int and 0<=ix<len(site['photos']),'实景序号超出范围')
        for offset in range(0,len(names),4):
            tasks.append(([label,*[short(a['checks'][n],25) for n in names[offset:offset+4]]],
                          site['photos'][ix],details,links,site))
        conditions.append([label,short(a['forecast'],43),short(a['action'],57),
                           short(site['music_line'],53) if site.get('music_line') else short(loc['wind'],53)])
    # Each recce column holds up to four real targets. Extend only at capacity.
    for start in range(0,len(tasks),3):
        block=tasks[start:start+3]
        intro=short(digest['meeting'],59)
        if final:
            check(visit['meeting'] in intro,'实勘摘要需包含已核实的集合点')
        page('visit','实勘后的路线和机位' if final else '勘景时要试的机位',
             [[intro],*[b[0] for b in block],[short(digest['transfer'],62)]],
             [b[1] for b in block], [b[4] for b in block]+(parts['visit'] if not start else []),
             [visit.get(k) for k in ('date','time','changes','meeting')]+[v for b in block for v in b[2]],
             [v for b in block for v in b[3]])
    def pairs(key,lo,hi):
        value=digest[key]
        check(isinstance(value,list) and lo<=len(value)<=hi and all(isinstance(row,list) and len(row)==2 for row in value),
              f'{key} 需 {lo}–{hi} 组短标题和说明')
        return [[short(k,20),short(v,49)] for k,v in value]
    pics={}
    for kind in ('style','styling'):
        for p in sorted(parts['style'],key=lambda p:-len(p['photos'])):
            if p.get('kind')==kind:
                for t in p['photos'][:3]:pics[t['file']]=t
                if p['photos']:break
    page('style','试拍、穿搭和妆发',pairs('style',4,4),list(pics.values()),parts['style'])
    for i in range(0,len(conditions),3):
        title='各站的风、光线和音乐' if d['brief'].get('music_player') else '各站的风和光线'
        page('weather',title,[[short(digest['weather'],60)],*conditions[i:i+3],[short(digest['fallback'],60)]],
             [],parts['weather']+[p for p in sites[i:i+3] if p.get('music_line')])
    page('check','出门前、到场和收工',pairs('check',6,8),[],parts['check'])
    summary['appendix_pages']=len(output)
    return output

def spreads(share,clean,when,meeting,final,line,public_line,boards,readback=False):
    # Old manifests keep their original layout for verification.
    source=share.get('source','references' if readback else 'portfolio')
    check(source in ('portfolio','references'),'请确认客人版的图片来源')
    own=source=='portfolio'
    if not own and not readback:
        check(filled(share.get('reference_request')),'客人版默认用本人往期作品，改用参考图需摄影师明确指定')
    # Only external references must come from the photographer's approved boards.
    originals={t['file']:t for p in boards if p['type']=='board' for t in p['photos'][:-1]}
    frames=set()
    seen=set()
    for t,x in zip(clean,share['photos']):
        check(t['file'] not in seen,'客人版重复使用同一张图')
        seen.add(t['file'])
        if own:
            check(t.get('local') is True and t['rights']=='owned' and not x.get('url')
                  and x.get('portfolio_ok') is True,'请用本人拍摄、获准向新客人展示的往期作品，不能自动补网图')
            check(x.get('framing') in ('远景','全景','全身','中景','近景','特写'),'往期作品请标记实际景别')
            frames.add(x['framing'])
            continue
        src=originals.get(t['file'])
        check(src is not None,'客人图必须来自摄影师版已入选的人像，实景与落选图不能替代')
        check(all(src.get(k)==t.get(k) for k in ('rights','url','credit','license')) and
              bool(src.get('local'))==bool(t.get('local')) and (not t.get('local') or src.get('allow_embed') is True),
              '两版来源或分享许可不一致，请先核实原图授权')
        frames.add(src['framing'])
    stories=share['stories']
    check(isinstance(stories,list) and (0 if own and len(clean)<7 else 1)<=len(stories)<=5,'客人版用 3–5 组场景，缺图时如实注明')
    shortfall=len(clean)<12 or len(stories)<3
    check(own or not shortfall or filled(share.get('shortfall')),'请补搜至 12 张、3 组以上，确实缺图时在 share.shortfall 记录原因')
    if not shortfall:
        check(frames.intersection(('远景','全景','全身')) and frames.intersection(('近景','特写')),
              '客人版既要看清人与环境，也要看清表情或细节')
    pages=[]
    def add(kind,title,items,photos):
        pages.append(dict(type='show',kind=kind,title=title,items=[[x] for x in items],photos=photos))
    label='拍摄安排' if final else '拍摄提案'
    place=('集合　' if final else '拟集合　')+meeting
    cursor=2
    if own:
        check(clean,'请先提供能展示给新客人的往期作品')
        check(all(type(s.get('count'))==int and s['count'] in (1,2,3) for s in stories),'每组用 1–3 张往期作品')
        outside=len(clean)-sum(s['count'] for s in stories)
        check(1<=outside<=5,'场景组图之外需留 1–5 张往期作品给封面、穿搭和结尾')
        cursor=min(2,outside)
    legacy=not own and readback
    if not legacy:
        credit='我的往期作品' if own else '风格参考'
        add('welcome',line('title',12),[label+'　·　'+credit,line('direction'),line('warmup')],clean[:cursor])
    else:
        add('start',line('title',12),[label+'　·　风格参考',when,place,line('route'),line('direction')],clean[:2])
    for story in stories:
        count=story['count']
        check(type(count)==int and (count in (2,3) or (own and count==1)),'请核对场景张数')
        title,tip=public_line(story['title'],18),public_line(story['tip'],49)
        check(final or not re.search('已踩点|已实勘|已勘景|定稿|最终方案',title+tip),'场景不能提前承诺已实勘')
        add('story',title,[tip],clean[cursor:cursor+count])
        cursor+=count
    if not own:
        check(cursor+3==len(clean),'客人图顺序应为封面 2 张、各场景、穿搭 2 张、结尾 1 张')
    if not legacy:
        outfit=[line(k) for k in ('outfit','styling','bring')]
        schedule=[when,place,line('route'),line('backup'),line('confirm')]
        tail=clean[cursor:]
        if len(tail)<2:
            add('together','见面前的小准备',outfit+schedule,tail)
        else:
            add('look',line('look_title',12) if share.get('look_title') else '挑一身你穿着自在的衣服',outfit,tail[:-1])
            add('meet',line('meet_title',12) if share.get('meet_title') else '我们到时见',schedule,tail[-1:])
        return pages,shortfall
    add('look','当天怎么穿',[line(k) for k in ('outfit','styling','bring')],clean[-3:-1])
    add('meet','见面后怎么拍',[when,place,line('backup'),line('warmup'),line('confirm')],clean[-1:])
    return pages,shortfall
