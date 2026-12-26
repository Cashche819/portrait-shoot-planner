"""Two independent presentations. Only opt-in fields and cleared media reach guests."""
from datetime import date
from pathlib import Path
import re
from elements import check, filled, SCALES, shot_queries
from intake import UNSET

STAGES={'scout':('勘景草案','拍摄提案'),'final':('拍摄定稿','拍摄安排')}
OBS=('evidence','position','distance','light','wind','access','transfer','fallback','revision')
PENDING=re.compile(r'待核|待确认|待复核|待实|未实勘|未核|待补|待定|待查|未定|未确认|暂定|未知|TBD',re.I)
PRIVATE=re.compile(r'内部|未获分发|体重|身高|体型|脸型|身材|缺陷|评分|检索记录|器材清单|机位|快门|光圈|[0-9]\s*(?:kg|公斤|斤)|file:|/Users/|[A-Za-z]:\\|https?://|(?:token|signature|sessionid|cookie)=',re.I)

def stage(d):
    s=d.get('stage','scout')
    check(s in STAGES,'stage 应为 scout 或 final')
    return s

def skeleton(d):
    """Editable private worksheet. Never overwrite observations on a return visit."""
    prior=d.get('visit',{})
    sites=prior.get('stations',{})
    result={}
    for s in d['sections']:
        key=s['keys'][0]
        old=sites.get(key,{})
        result[key]={**dict.fromkeys((*OBS,'basis'),''),**old,'elements':{
            t['name']:old.get('elements',{}).get(t['name'],'')
            for t in s['targets'] if t['status']!='排除'}}
    return {**dict.fromkeys(['date','time','meeting','changes'],''),**prior,'stations':result}

def ready(v):
    return filled(v) and v.strip().casefold() not in UNSET and not PENDING.search(v)

def visit_gaps(d):
    visit=d.get('visit',{})
    gaps=[]
    try:
        day=date.fromisoformat(visit.get('date',''))
        check(day<=date.today() and day<=date.fromisoformat(d['brief']['date']),'实勘日期不能晚于今天或拍摄日')
    except (ValueError,TypeError):
        gaps.append('补实际勘景日期')
    for k in ('time','meeting','changes'):
        if not ready(visit.get(k)):gaps.append('补实勘记录 '+k)
    if not re.search(r'(?:[01]?\d|2[0-3])[:：][0-5]\d',str(visit.get('time',''))):
        gaps.append('补实勘时刻')
    for s in d['sections']:
        v=visit.get('stations',{}).get(s['keys'][0],{})
        missing=[k for k in OBS if not ready(v.get(k))]
        if v.get('basis') not in ('photo','video','field_notes','photographer'):missing.append('实地记录来源')
        if v.get('elements') is not None and not isinstance(v['elements'],dict):missing.append('元素取舍格式')
        if re.search(r'网图|网络勘景|模拟勘景|线上勘景|公开索引',str(v.get('evidence',''))):missing.append('实地证据')
        for t in s['targets']:
            if t['status']=='排除':continue
            action=v.get('elements',{}).get(t['name'],'') if isinstance(v.get('elements'),dict) else ''
            if not ready(action) or not re.match(r'^(保留|调整|备选)[，、： ]+\S',action):
                missing.append(t['name']+' 的实勘取舍')
            elif action.startswith('备选')!=(t['status']=='条件可用'):
                missing.append(t['name']+' 与备选状态不符')
        if missing:gaps.append(s['name']+' 缺 '+ '、'.join(missing))
    return gaps

def check_stage(d):
    s=stage(d)
    if s=='scout':
        check(not any(v in d['front'][0] for v in ('定稿','最终','执行版','正式版')),'未实勘只能标作勘景草案')
        return
    gaps=visit_gaps(d)
    check(not gaps,'实勘后再定稿。'+'。'.join(gaps))
    check(not d.get('draft') and '草案' not in d['front'][0],'仍有草案标记，复核后再定稿')
    check(not d.get('weather_pending') and not d['brief'].get('pending'),'定稿前请处理天气及待确认项')

def expansion(s,rows):
    """Ask for missing visual differences per element, even if station totals pass."""
    items=[]
    for t in s['targets']:
        if t['status']=='排除':continue
        matches=[r for r in rows if r['element']==t['name']]
        frames=[x for r in matches for x in r['refs']]
        axes={k:sorted({r[k] for r in matches}) for k in ('view','height','composition')}
        axes['posture']=sorted({x['posture'] for x in frames}-{'细节'})
        axes['framing']=sorted({x['framing'] for x in frames})
        term=t.get('term') or t['name']
        more=[]
        for k,hint in [('posture','换重心或支点'),('view','侧后或斜前'),('height','高低机位对照'),
                       ('composition','留白或前景分层'),('framing','环境全身和局部')]:
            if len(axes[k])<2:more.append(term+' '+t['motion']+' '+hint+' 人像')
        counts={k:sum(x['framing']==k for x in frames) for k in SCALES}
        missing={k:q for k,q in shot_queries(t).items() if not counts[k]}
        items.append(dict(element=t['name'],photos=len(frames),**axes,scales=counts,
                          missing=missing,supplement=more))
    return items

def photographer(d,pages,summary):
    final=stage(d)=='final'
    check(not final or summary['book']['ready'],'定稿前请补齐参考和准备资料')
    summary.update(stage=stage(d),visit_gaps=visit_gaps(d),target=max(150,36*len(d["sections"]),12*sum(len(s["points"]) for s in summary["stations"])))
    summary['target_remaining']=max(0,summary['target']-summary['poses'])
    slides=[]
    toc=[p for p in pages if p['type']=='route']
    sites=[p for p in pages if p['type']=='site']
    rest=[p for p in pages if p['type'] not in ('front','route','site','board')]
    # Build each three-station block from the actual board objects, never stale page numbers.
    for j,p in enumerate(toc):
        p['title']=d['front'][0].replace('草案','').strip()+' · '+STAGES[stage(d)][0]+'（内部）'
        if j:p['title']+=' '+str(j+1)
        p['photos']=pages[0]['photos'] if j==0 else p['photos']
        p['notes']=[*d['front'],d['direction'],d['route'][2]]
        p['entries']=[];p['guide']=[]
        slides.append(p)
        for i in range(j*3,min(j*3+3,len(sites))):
            s=d['sections'][i]
            boards=[a for a in pages if a.get('station_index')==i]
            check(boards,s['name']+' 缺动作图页')
            p['entries'].append([s['time'],s['name'],len(slides)+1])
            index={}
            for a in boards:
                index.setdefault(a['element'],len(slides)+1)
                a['ground_label']=('备选' if a['ground_label']=='条件备选' else '实景')+('' if final else '待勘')
                slides.append(a)
            p['guide'].append('　'.join(f'{k} {v}' for k,v in index.items()))
    summary['first_board']=next(i for i,a in enumerate(slides,1) if a['type']=='board')
    if 'digest' in d:
        from compact import appendix
        slides.extend(appendix(d,sites,rest,summary))
        summary['slides']=len(slides)
        return slides
    # v0.7.0 readback and incomplete audits only.
    visit=d.get('visit',{})
    appendix_start=len(slides)
    for i,a in enumerate(sites):
        s=d['sections'][i]
        slides.append(a)
        v=visit.get('stations',{}).get(s['keys'][0],{})
        by_name={point['element']:point for point in summary['stations'][i]['points']}
        if final:
            rows=[['站位和退距',v['position']+'。'+v['distance']],['光线和来风',v['light']+'。'+v['wind']],
                  ['通行和转场',v['access']+'。'+v['transfer']],['现场调整',v['revision']+'。'+v['fallback']]]
            title=s['name']+'的实勘结果'
            notes=[visit['date'],visit['time'],visit['meeting'],visit['changes'],v['evidence'],*v['elements'].values()]
        else:
            rows=[]
            for t in s['targets']:
                if t['status']=='排除':continue
                note=v.get('elements',{}).get(t['name'])
                todo=t.get('verify') or '试拍'+t['motion']+'。核对站位、退距和通行。'
                gaps=by_name[t['name']]['missing']
                heading=t['name']+('　补'+'、'.join(k.replace('全身','全景') for k in gaps) if gaps else '')
                rows.append([heading,note if filled(note) else todo])
            title=s['name']+'要试的机位'
            notes=['在约拍时段走一遍，拍入口、支点和反打。记光线、风向、人流、步行时间和备选。']
        for start in range(0,len(rows),4):
            slides.append(dict(kind='visit',type='info',title=title+('（续）' if start else ''),
                               photos=[],items=rows[start:start+4],notes=notes))
    if final:
        slides.insert(appendix_start,
                      dict(kind='visit',type='info',title='实勘后的调整',photos=[],
                           items=[['实勘时间',visit['date']+' '+visit['time']],['集合地点',visit['meeting']],['变动',visit['changes']]]))
    slides+=rest
    summary['slides']=len(slides)
    return slides

def public_line(value,limit):
    check(filled(value) and len(value)<=limit and '\n' not in value and not PRIVATE.search(value),
          '请缩短客人版文案，去掉私人信息、内部评价、技术参数和链接')
    return value.strip()

def client(d,base,check_files=True,boards=None,readback=False):
    """Construct from an allowlist, never by removing private slides from the field deck."""
    from plan import allowed, source_ok
    share=d.get('share')
    check(isinstance(share,dict),'缺客人版 share，请按双版本说明整理可分享信息')
    final=stage(d)=='final'
    check_stage(d)
    b=d['brief']
    when=date.fromisoformat(b['date']).strftime('%Y.%m.%d')+'   '+public_line(b['period'],22)
    def clean_text(value,n):
        v=public_line(value,n)
        if not final:check(not re.search(r'已踩点|已实勘|已勘景|定稿|最终方案',v),'客人版不能提前承诺已实勘')
        return v
    def line(k,n=47):
        v=clean_text(share.get(k),n)
        if final and k in ('meeting','route'):check(ready(v),'客人版集合与路线仍待定')
        return v
    meeting=line('meeting',32)
    if final:check(meeting==d['visit']['meeting'],'两版集合点不一致')
    modern='wardrobe' in share or share.get('source')=='client' or any(
        k in share for k in ('schedule','fitting','choice'))
    photos=share.get('photos',[])
    check(isinstance(photos,list),'share.photos 应为按页精选的图片数组')
    own=share.get('source','references' if readback else 'portfolio')=='portfolio'
    clean=[]
    images=set()
    for x in photos:
        check(isinstance(x,dict) and x.get('share_ok') is True and allowed(x,False) and ready(x.get('license')) and
              '未获' not in x['license'] and '内部' not in x['license'],'图片缺客人版分享许可')
        if modern:
            check(filled(x.get('file')) and not Path(x['file']).is_absolute() and '..' not in Path(x['file']).parts,'客人图片使用项目内相对路径')
        t={k:x[k] for k in ['file','caption','credit','license','rights']}
        for k,n in [('caption',20),('credit',100),('license',160)]:public_line(t[k],n)
        if x.get('local') is True:
            check(x.get('allow_embed') is True,'本地资料缺嵌入许可')
            t['local']=True
        else:
            check(source_ok(x.get('url')) and '?' not in x['url'],'分享图缺稳定原作地址')
            t['url']=x['url']
        if check_files:
            from PIL import Image
            path=(base/t['file']).resolve()
            check(path.is_relative_to(base.resolve()),'分享图不在本次目录')
            with Image.open(path) as im:
                check(im.format in ('JPEG','PNG') and not im.getexif() and not any(k in im.info for k in ('exif','xmp','comment','XML:com.adobe.xmp','photoshop')) and not getattr(im,'text',{}),'请清除客人版图片元数据')
                t.update(mime=im.get_format_mimetype(),ratio=im.width/im.height)
                im.load()
                if modern or (own and 'stories' in share):
                    from plan import visual_key
                    key=visual_key(im)
                    check(key not in images,'客人版有重复或镜像作品，请重新选片')
                    images.add(key)
        clean.append(t)
    if modern:
        from guest import briefing
        return briefing(share,clean,when,meeting,final,line,clean_text,d.get('weather_pending'))
    # Earlier manifests are retained for deck readback and explicit reference projects.
    items=[
        (line('title',12)+' · '+STAGES[stage(d)][1],
         [['时间',when],['集合地点' if final else '拟集合地点',meeting],['想拍的画面',line('direction')],['拍摄顺序' if final else '预计路线',line('route')]]),
        ('当天怎么穿',[['衣服和鞋',line('outfit')],['妆发',line('styling')],['随身带',line('bring')]]),
        ('见面后怎么拍',[['先试几张',line('warmup')],['天气有变化',line('backup')],['出发前',line('confirm')]])]
    if 'stories' in share:
        from compact import spreads
        if boards is None and not own:
            from plan import build
            boards=build(d,base,check_files,readback=True)['pages']
        pages,gap=spreads(share,clean,when,meeting,final,line,public_line,boards or [],readback)
        return dict(pages=pages,summary=dict(mode='guest',stage=stage(d),slides=len(pages),pictures=len(clean),
            curated=True,source='portfolio' if own else 'references',stories=len(share['stories']),title_index=[a['title'] for a in pages],
            warnings=['可分享人像不足，客人版已缩短'] if gap else []))
    # Compatibility for reading older decks only.
    check(readback or not photos,'生成客人版请填写 share.stories，按往期作品编排')
    check(len(clean)<=6,'请按新版 share.stories 分组')
    pages=[dict(type='info',kind='guest',title=title,items=lines,photos=clean[i:i+1]) for i,(title,lines) in enumerate(items)]
    if len(clean)>=5:
        pages.insert(1,dict(type='comparison',kind='guest',label='动作示意',title='可以试试这几个动作',
                            photos=clean[3:],tip=line('demo')))
    elif len(clean)==4:
        pages[2]['photos']=[]
        pages.insert(1,dict(type='comparison',kind='guest',label='动作示意',title='可以试试这几个动作',
                            photos=clean[2:],tip=line('demo')))
    return dict(pages=pages,summary=dict(mode='guest',stage=stage(d),slides=len(pages),pictures=len(clean),
        title_index=[a['title'] for a in pages],warnings=[] if clean else ['暂无获准分享的照片，客人版仅用文字']))
