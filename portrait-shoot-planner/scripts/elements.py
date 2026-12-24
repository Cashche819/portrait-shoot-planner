"""Plan public queries from reviewed scene details and check selected groups offline."""
from collections import Counter

POSES = set('站立 坐姿 蹲跪 倚撑 俯卧 躺卧 行走 跑跳 起落 探身 旋转 细节'.split())
SUPPORT = set('坐姿 蹲跪 倚撑 俯卧 躺卧 起落'.split())
LAYOUTS = set('引导线 对角线 三角形 对称 框景 前景遮挡 留白 色块分割 倒影 光影 层次 横向动势 局部切分 中心 三分法'.split())
HEIGHTS = {'俯拍','平视','仰拍'}
DIRECTIONS = {'正面','背面','斜前','斜后','侧面'}

def check(ok, message):
    if not ok:
        raise ValueError(message)

def filled(value):
    return isinstance(value, str) and bool(value.strip())

def targets(section, photos, reviewed):
    items = section.get('targets')
    check(isinstance(items,list) and items, section['name']+' 请先拆分实景元素 targets')
    result = {}
    for item in items:
        name = item['name']
        check(filled(name) and name == name.strip() and name not in result, '元素名为空或重复')
        result[name] = item
        status = item['status']
        check(status in ('已核实','条件可用','排除'),name+' 请核对可用性')
        if status != '已核实':
            check(filled(item.get('fallback')),name+' 缺少限制与替代')
        if status == '排除':
            continue
        j = item.get('groundIndex')
        check(type(j) is int and 0 <= j < len(photos),name+' 缺少本站对应实景')
        check(filled(photos[j].get('caption')) and filled(item.get('feature')),name+' 缺可辨认的支点或线条')
        check(all(filled(item.get(k)) for k in ['motion','shot']),name+' 缺动作与机位构图检索词')
        check(isinstance(item.get('wanted'),list) and item['wanted'] and set(item['wanted']) <= POSES,
              name+' 请依据实景注明至少一种要找的姿态 wanted')
        if reviewed:
            logs = item.get('searches')
            check(isinstance(logs,list) and logs and all(
                all(filled(q.get(k)) for k in ['site','query','status']) for q in logs),
                name+' 缺实际检索记录，建议词不能当搜索结果')
    check(any(t['status']=='已核实' for t in items),section['name']+' 至少需要一个可独立拍摄的已核实元素')
    return result

SCALES = ('远景','全身','中景','近景','特写')
SHOT_TERMS = {
    '远景':'环境人像 远景 小人物 空间留白',
    '全身':'全景 全身 脚位 重心',
    '中景':'中景 半身 手肘 肩线',
    '近景':'近景 肩部 眼神 侧光',
    '特写':'人像特写 眼神 指尖 动作细节'
}

def shot_queries(t):
    term=t.get('term') or t['name']
    return {k:f"{term} {t['motion']} {words}" for k,words in SHOT_TERMS.items()}

def queries(data):
    """No IO or network. Do not forward the brief, private locations or other fields."""
    for s in data['sections']:
        photos = data['sites'][s['keys'][0]]['sites']
        for name,t in targets(s,photos,False).items():
            if t['status']=='排除':
                continue
            term=t.get('term') or name
            local=' '.join(x for x in [s.get('publicPlace'),term,'人像'] if x)
            yield dict(scales=shot_queries(t),editorial=f"{term} {t['motion']} {t['shot']} 时尚杂志 人像 光线",
                       xhs_site=(local+' 实拍 机位') if s.get('publicPlace') else None,
                       local_client=(local+' 摄影师 客片') if s.get('publicPlace') else None,
                       element=name,status=t['status'],same_place=local if s.get('publicPlace') else None,
                       pose=f"{term} {t['motion']} 写真",camera=f"{term} {t['shot']} 人像",
                       combined=f"{term} {t['motion']} {t['shot']}".strip())

def diversity(section,rows,photos,profile):
    items=targets(section,photos,True)
    counts=Counter()
    observed={k:set() for k in items}
    heights,dirs,layouts,poses=Counter(),Counter(),Counter(),Counter()
    combos=set()
    for r in rows:
        name=r['element']
        t=items.get(name)
        check(t and t['status']!='排除',name+' 未列入本站可用元素')
        check(r.get('groundIndex',t['groundIndex'])==t['groundIndex'],name+' 和实景编号不一致')
        check(filled(r.get('how')),name+' 要说明如何借用实景')
        check(len({t.get('angle') for t in r['refs']})>1,name+' 同页取景提示应能区分示范')
        check(r.get('composition') in LAYOUTS, name+' 请标记主构图')
        check(r.get('height') in HEIGHTS and r.get('view') in DIRECTIONS, name+' 分别记录摄影师方向与机位高度')
        check(all(filled(x.get('caption')) for x in r['refs']),name+' 缺逐图口令')
        check(len({x['caption'].strip() for x in r['refs']})==len(r['refs']),name+' 同组口令重复')
        for x in r['refs']:
            check(filled(x.get('angle')) and x.get('posture') in POSES,name+' 缺逐图取景标签或身体姿态')
            poses[x['posture']]+=1
            observed[name].add(x['posture'])
        counts[name]+=1
        heights[r['height']]+=1
        dirs[r['view']]+=1
        layouts[r['composition']]+=1
        combos.add((name,r['view'],r['height'],r['composition'],frozenset(x['posture'] for x in r['refs'])))
    gaps=[]
    for name,t in items.items():
        if t['status']!='排除' and not counts[name]:
            gaps.append(name+' 缺同元素动作页，补搜 '+(t.get('term') or name)+' '+t['motion']+' '+t['shot'])
        elif counts[name] and not observed[name].intersection(t['wanted']):
            gaps.append(name+' 未找到目标姿态，补搜 '+'、'.join(t['wanted'])+' '+t['shot'])
    n=sum(poses.values())
    supported=sum(poses[x] for x in SUPPORT)
    if 3*poses['站立']>n:gaps.append('静态站姿超过三分之一，替换为有重心变化的动作')
    if 3*supported<n:gaps.append('坐、蹲、倚撑等支撑变化不足三分之一')
    if len(set(poses)-{'细节'})<3:gaps.append('身体姿态少于三类')
    if len(heights)<3:gaps.append('缺机位 '+'、'.join(sorted(HEIGHTS-set(heights))))
    if len(layouts)<4:gaps.append('主构图不足四类，已有 '+'、'.join(layouts))
    if len(combos)<8:gaps.append('元素、姿态、机位与构图组合不足八种')
    if len(dirs)<profile['views']:gaps.append('拍摄方向不足，已有 '+'、'.join(dirs))
    return dict(elements={k:counts[k] for k,t in items.items() if t['status']!='排除'},
                postures=dict(poses),support=supported,heights=dict(heights),compositions=dict(layouts),
                combinations=len(combos),gaps=gaps)

def index_lines(rows,first):
    # Page numbers follow filtering and pagination. Keep every active element.
    entries={}
    for i,r in enumerate(rows,first):
        entries.setdefault(r['element'],i)
    return '　'.join(f'{name} {page}' for name,page in entries.items())
