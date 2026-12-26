"""Compile the client briefing. Photo roles never depend on file order."""
import re
from collections import defaultdict
from elements import check, filled


def briefing(share, photos, when, meeting, final, line, clean, pending):
    check(share.get('source','client')=='client' and 'stories' not in share,
          '新版客人版请按用途重新选图，移除旧 stories 和 portfolio 来源')
    slots=defaultdict(list)
    for raw,pic in zip(share.get('photos',[]),photos):
        role=raw.get('role')
        check(role in ('cover','shoot','prep','portfolio','flatlay','garment'),'客人图缺少明确用途')
        check(not raw.get('clothing_only') or role in ('flatlay','garment'),'单品图片只能用于穿搭页')
        check(pic.get('local') is True and not raw.get('url'),'客人版只收本次允许嵌入的本地图片')
        check(not raw.get('portfolio_ok') or role=='portfolio','往期作品只能进独立拼图页')
        check(not raw.get('subject_ok') or role in ('cover','shoot','prep'),'本人照片只能进封面、试拍或准备页')
        if role=='portfolio':
            check(raw.get('portfolio_ok') is True and pic['rights']=='owned','往期作品须为自摄且获准展示')
        elif role in ('cover','shoot','prep'):
            check(raw.get('subject_ok') is True,'本人旧照需要本次对客嵌入许可')
        else:
            check(raw.get('clothing_only') is True,'穿搭仅用单品实物或无人平铺示意')
        slots[role].append(pic)
    check(len({t['file'] for t in photos})==len(photos),'不要重复使用客人版图片')
    check(all(len(v)<=(5 if k=='portfolio' else 1) for k,v in slots.items()),
          '往期作品最多五张，其余用途各一张')
    check(not (slots['garment'] and slots['flatlay']),'有实物时优先选实物')
    look=share.get('wardrobe')
    check(isinstance(look,dict),'缺少穿搭建议 share.wardrobe')
    def reason(key):
        check(filled(look.get(key)),'穿搭缺少 '+key)
        return clean(look[key],54)
    reasons=[reason(k) for k in ('environment','color','person','weather')]
    check(len(set(reasons))==4,'请分别写明场景、配色、本人和天气怎样影响选择')
    if pending:
        check(not re.search(r'\d\s*(?:℃|°|度|m/s|级风)',reasons[3])
              and any(w in reasons[3] for w in ('复核','再查','再确认','再看','核对')),
              '天气待查时写复核时间和条件建议，不编造数值')
    warnings=[]
    pages=[]
    def add(kind,title,rows,images=()):
        pages.append(dict(type='show',kind=kind,title=title,items=rows,photos=list(images)))
    missing=[role for role in ('cover','shoot','prep') if not slots[role]]
    if missing:warnings.append('缺可用本人照，改用文字并核对指图语句 '+', '.join(missing))
    add('clientCover',line('title',15),[[line('place',24)],[when],[line('direction',62)]],slots['cover'])
    add('guidance','现场怎么拍',[
        ['先试拍，一起看回放',line('warmup',62)],['拍摄安排',line('shoot',62)],
        ['动作与角度',line('choice',62)]],slots['shoot'])
    if slots['portfolio']:
        add('portfolio','往期人像作品',[],slots['portfolio'])
    else:warnings.append('没有合适的授权作品，已省略作品页')
    clothes=slots['garment'] or slots['flatlay']
    if not clothes:warnings.append('缺实物或平铺图，已保留独立穿搭文字页')
    label='穿搭建议'+(' · 搭配示意' if slots['flatlay'] else ' · 单品实拍' if slots['garment'] else '')
    add('wardrobe',label,[['推荐搭配',line('outfit',54)],
        *[[k,s] for k,s in zip(('拍摄环境','颜色搭配','适合你的细节','气温与穿法'),reasons)]],clothes)
    add('preparation','出门前的准备',[
        ['提前试穿',line('fitting',62)],['妆发',line('styling',62)],
        ['随身带什么',line('bring',62)]],slots['prep'])
    route=share.get('schedule')
    check(isinstance(route,list) and 1<=len(route)<=6 and
          all(isinstance(r,list) and len(r)==2 for r in route),'请提供 1–6 段时间与行程')
    steps=[[clean(t,12),clean(desc,25)] for t,desc in route]
    if final:
        from editions import ready
        check(all(ready(v) for row in steps for v in row),'实勘后请确认行程')
    add('itinerary','集合与行程',[[when],[('集合地点　' if final else '拟集合地点　')+meeting],
        *steps,['联系与休息',line('confirm',56)],['天气有变化',line('backup',56)],[line('consent',52)]])
    return dict(pages=pages,summary=dict(mode='guest',source='client',stage='final' if final else 'scout',
        slides=len(pages),pictures=len(photos),photo_counts={k:len(v) for k,v in slots.items() if v},
        title_index=[a['title'] for a in pages],warnings=warnings))
