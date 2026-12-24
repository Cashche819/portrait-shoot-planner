"""Validate embedded images, editable slide text and optional shot-list coverage."""
from pathlib import Path
import argparse, json, posixpath, re, zipfile
from xml.etree import ElementTree as ET
from urllib.parse import unquote
from collections import Counter
def require(ok, why):
    if not ok:
        raise ValueError(why)
def norm(s):
    return re.sub(r'\s+', '', s)
def inspect(file,manifest=None,guest=False,expected=None):
    with zipfile.ZipFile(file) as z:
        require(z.testzip() is None,'CRC error')
        names=set(z.namelist())
        def read(p):
            return ET.fromstring(z.read(p))
        def txt(p):
            return norm(''.join(t.text or '' for t in read(p).iter() if t.tag.endswith('}t')))
        def links(p):
            base,name=posixpath.split(p)
            rel=posixpath.join(base,'_rels',name+'.rels')
            out={}
            for r in read(rel):
                target=unquote(r.get('Target'))
                kind=r.get('Type').split('/')[-1]
                if kind not in {'image','slide','notesSlide'}:
                    continue
                resolved=posixpath.normpath(posixpath.join(base,target)).lstrip('/')
                require(r.get('TargetMode')!='External' and resolved in names and z.getinfo(resolved).file_size>0,'Missing media or slide '+resolved)
                out[r.get('Id')]=(kind,resolved)
            return out
        def relid(node,what='id'):
            return next(v for k,v in node.attrib.items() if k.endswith('}'+what))
        root='ppt/presentation.xml'
        order=links(root)
        pages=[]
        for sl in read(root).findall('.//{*}sldId'):
            p=order[relid(sl)][1]
            rel=links(p)
            images=[]
            for blip in read(p).findall('.//{*}blip'):
                require(not any(k.endswith('}link') for k in blip.attrib),p+' external picture')
                images.append(rel[relid(blip,'embed')][1])
            notes=''.join(txt(t) for k,t in rel.values() if k=='notesSlide')
            require(txt(p),p+' missing editable text')
            require(not re.search(r'/Users/|file:///|[A-Za-z]:\\Users\\',txt(p)+notes),p+' contains local path')
            pages.append((txt(p),images,notes))
        require(len(pages)>0,'No slides')
        if manifest:
            d=json.loads(Path(manifest).read_text(encoding='utf-8'))
            from plan import build
            if expected is not None:
                plan=expected
            elif guest:
                from editions import client
                legacy='source' not in d['share'] and not any(x.get('portfolio_ok') for x in d['share'].get('photos',[]))
                plan=client(d,Path(manifest).parent,False,readback=legacy)['pages']
            else:
                if '摄影师版-' in Path(file).name:d.setdefault('stage','scout')
                plan=build(d,Path(manifest).parent,False,readback=True)['pages']
            if guest:
                from editions import PRIVATE
                from hashlib import sha256
                permitted={sha256((Path(manifest).parent/t['file']).read_bytes()).digest()
                           for a in plan for t in a['photos']}
                media={sha256(z.read(k)).digest() for k in names if k.startswith('ppt/media/') and not k.endswith('/')}
                require(media==permitted,'客人版图片与授权清单不一致')
                require(not any('TargetMode="External"' in z.read(k).decode('utf8') for k in names if k.endswith('.rels')),'客人版含外链关系')
                for text,_,notes in pages:
                    require(not PRIVATE.search(re.sub(r'https?://[^\s]*','',notes)) and not PRIVATE.search(text),'客人版含内部信息')
            require(len(plan)==len(pages),'页数不一致')
            for no,(a,(text,images,notes)) in enumerate(zip(plan,pages),1):
                def check(test,msg):
                    require(test,'第 '+str(no)+' 页 '+msg)
                title_ok=norm(a['title']) in text
                if a.get('kind')=='choice' and d.get('mode')=='proposal':
                    # Earlier proposals used a fixed closing title.
                    title_ok=title_ok or '选一个最想留下的画面' in text
                check(title_ok and len(images)==len(a['photos']),'标题或图片数')
                for x in a['photos']:
                    if a['type'] in ('pose','comparison'):
                        check(norm(x['caption']) in text,'缺少对应口令')
                    if not x.get('local'):check(norm(x['url']) in notes,'缺少来源')
                    if 'before' in d or guest:
                        check(norm(x['credit']) in notes and norm(x['license']) in notes,'缺署名或许可')
                if 'before' not in d: continue
                fields=[]
                if a['type']=='route':
                    fields.extend(a.get('guide',[]))
                    for time,name,num in a['entries']:
                        fields.extend([time,name,'第'+str(num)+'页'])
                        check(norm(name) in pages[num-1][0],'目录错位')
                elif a['type']=='front':fields=d['front']
                elif a['type'] in ('digest','show'):
                    fields=[v for row in a['items'] for v in row]
                    if guest:
                        check([sha256(z.read(k)).digest() for k in images]==
                              [sha256((Path(manifest).parent/t['file']).read_bytes()).digest() for t in a['photos']],
                              '客人版逐页选图或顺序错位')
                    for value in a.get('notes',[]):check(norm(value) in notes,'缺少合并前的依据')
                elif a['type']=='info':fields=[y for x in a['items'] for y in x]
                elif a['type']=='site':
                    l=d['loc'][a['index']]
                    fields=[l['camera'],a.get('gap') or l['fallback'],l['elements']]
                    if a.get('music_line'):
                        fields.append(a['music_line'])
                        for item in a.get('notes',[]):check(norm(item) in notes,'缺选曲出处')
                        music=d['sections'][a['index']]['music']
                        if d['brief'].get('music_check') and not music.get('quiet'):
                            check('选曲出处' in notes and all(norm(music[k]) in notes for k in ('place','scene','model')),'缺少歌单或适配信息')
                    for key in ('distance','subject','wind','must','approach'):
                        check(norm(l[key]) in notes,'缺机位备注 '+key)
                elif a['type']=='prep':
                    fields=[v for title,lines in a['groups'] for v in [title,*lines]]
                elif a['type']=='board':
                    fields=[a['label'],a['tip'],a['how'],a['ground_label']]
                    for t in a['photos'][:-1]:
                        fields.extend([t['caption'],t['angle']])
                        if t.get('proof'):check(norm(t['proof']) in notes,'缺图片核对依据')
                elif a.get('badge'):
                    fields=[a['tip'],a['label'],a['badge'],a['how']]+[t['angle'] for t in a['photos'][:-1]]
                else:fields=[a['tip'],a['label']]
                check(all(norm(v) in text for v in fields),'缺少预期正文')
        print(len(pages),'slides,',sum(len(x[1]) for x in pages),'pictures,',sum(bool(x[2]) for x in pages),'slides with notes')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pptx')
    parser.add_argument('--field')
    parser.add_argument('--guest',action='store_true')
    args=parser.parse_args()
    inspect(args.pptx,args.field,args.guest)
