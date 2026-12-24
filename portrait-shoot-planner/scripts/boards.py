"""Field edition: count accepted portraits, pin examples to the actual site and paginate."""
from collections import Counter
from urllib.parse import urlsplit
from elements import filled, check, SCALES

MINIMUM = 100
ROLES = dict(editorial='杂志大片', xhs_site='小红书实地样片', local_client='当地客片', pose='动作对照')
STAGES = dict(early='确定地点时', two_days='拍摄前两天', eve='拍摄前一天', day='拍摄当天')


def preparation(data):
    groups = []
    check(isinstance(data,dict),'preparation 须按阶段填写')
    for key, title in STAGES.items():
        lines = data.get(key)
        check(isinstance(lines, list) and 2 <= len(lines) <= 4 and
              all(filled(v) and len(v) <= 25 and '\n' not in v for v in lines),
              title+' 请写 2–4 条准备事项，每条至多 25 字')
        groups.append([title, lines])
    return dict(type='prep', title='拍摄前要确认的事', groups=groups, photos=[])


def role(photo):
    kind = photo.get('use', 'pose')
    check(kind in ROLES, '检查图片用途 '+str(kind))
    if kind != 'pose':
        check(filled(photo.get('proof')), ROLES[kind]+' 缺刊物或场地核对依据')
        check(filled(photo.get('url')) or photo.get('local') is True, '补原作或本地依据')
    if kind == 'xhs_site':
        host = (urlsplit(photo['url']).hostname or '').lower() if photo.get('url') else ''
        check(host == 'xiaohongshu.com' or host.endswith('.xiaohongshu.com'), '小红书实地样片需原笔记链接')
        path=urlsplit(photo['url']).path.rstrip('/')
        check(any(path.startswith(prefix) and len(path)>len(prefix) for prefix in
                  ('/explore/', '/discovery/item/')), '小红书实地样片需原笔记链接')
    return kind


def audit_book(rows_by_station, data):
    totals = Counter()
    gaps = []
    by_site = []
    for name, rows in rows_by_station:
        counts = Counter(role(t) for r in rows for t in r['refs'])
        totals.update(counts)
        by_site.append(dict(site=name, uses=dict(counts)))
    n = sum(totals.values())
    if n < MINIMUM:
        gaps.append(f'人像参考 {n}/{MINIMUM}，还差 {MINIMUM-n} 张')
    for key in ('editorial','xhs_site','local_client'):
        if not totals[key]:
            gaps.append('缺'+ROLES[key])
    if data.get('preparation') is None:
        gaps.append('缺分阶段准备清单 preparation')
    if not any(it.get('kind')=='venue' and it.get('items') for it in data['before']):
        gaps.append('缺地点基本信息页 venue')
    return dict(minimum=MINIMUM, count=n, uses=dict(totals), by_site=by_site, gaps=gaps, ready=not gaps)


def enforce(data, report):
    """Only a scoped custom request, style proposal or explicitly documented draft can be shorter."""
    if not report or report['ready']:
        return
    if data.get('draft') is True and '草案' in data['front'][0]:
        check(data.get('preparation') is not None,'请先补分阶段准备清单 preparation')
        check(isinstance(data.get('book_retry'),list) and any(map(filled,data['book_retry'])),
              '草案请填写整册补搜记录 book_retry')
        return
    raise ValueError('正式版请先补齐。'+'。'.join(report['gaps']))


def batches(rows):
    # A group stays intact. Balance page sizes so 4 triples produce 6 + 6 instead of 9 + 3.
    best = {0:(0,[])}
    for end in range(1,len(rows)+1):
        choices = []
        for start in range(max(0,end-5),end):
            part = rows[start:end]
            size = sum(len(r['refs']) for r in part)
            if size <= 10:
                cost, prior = best[start]
                choices.append((cost+12+(size-9)**2, prior+[part]))
        best[end] = min(choices,key=lambda pair:pair[0])
    return best[len(rows)][1]


def ordered_batches(group):
    # Keep every photo bound to its own camera notes when the viewing order changes.
    pairs=[(r,t) for r in group for t in r['refs']]
    pairs.sort(key=lambda pair:SCALES.index(pair[1]['framing']))
    size=len(pairs)
    n=(size+9)//10
    for j in range(n):
        part=pairs[j*size//n:(j+1)*size//n]
        yield [dict(r,refs=[dict(t,angle=t['framing'][0]+'  '+t['angle'])]) for r,t in part]

def boards(section, rows, ground, first,ordered=False):
    groups = {}
    for r in rows:
        groups.setdefault(r['element'],[]).append(r)
    targets = {t['name']:t for t in section['targets']}
    pages, guide = [], []
    for element, group in groups.items():
        target = targets[element]
        backdrop = ground[target['groundIndex']]
        guide.append(f'{element} {first+len(pages)}')
        for batch in (ordered_batches(group) if ordered else batches(group)):
            refs, memo = [], []
            for r in batch:
                check(filled(r.get('note')),element+' 缺摄影提示')
                check(filled(r.get('light')),element+' 请写明实际用光或替代拍法 light')
                start = len(refs)+1
                refs.extend(r['refs'])
                memo += [("图 "+str(start)+("–"+str(len(refs)) if len(refs)>start else "")+"  "+r['name']), r['position'],r['height'],r['view'],
                         r['composition'],r['how'],r['note'],r['light'],r['adapt'],r['series']]
            memo += [target['feature'],target.get('fallback')]
            for i,t in enumerate(refs,1):
                memo.append(f"{i}  {ROLES[role(t)]}  {t.get('proof','')}  {t['angle']}  {t['caption']}")
            lead = batch[0]
            condition = target['status']=='条件可用'
            tip = '　'.join([lead['note'],lead['light']])
            how = lead['how']
            check(len(tip)<=49 and len(how)<=48, element+' 精简首组摄影提示和现场调整')
            check(all(len(t['angle'])<=(10 if ordered else 7) and len(t['caption'])<=10 for t in refs),
                  element+' 取景标签限 7 字，动作口令限 10 字')
            title=element+'　'+lead['name']
            if ordered:
                title=element+'　'+'、'.join(dict.fromkeys(t['framing'].replace('全身','全景') for t in refs))
                if any(p['title']==title for p in pages):title+='　'+str(len(pages)+1)
            pages.append(dict(type='board',title=title,element=element,
                        label=section['name']+'　'+section['time'],tip=tip,how=how,
                        ground=backdrop,photos=list(refs),notes=memo,
                        ground_label='条件备选' if condition else '现场位置'))
    return pages, '　'.join(guide)
