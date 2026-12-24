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
def inspect(file,manifest=None):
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
            plan=build(d,Path(manifest).parent,False,readback=True)['pages']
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
                    if 'before' in d:
                        check(norm(x['credit']) in notes and norm(x['license']) in notes,'缺署名或许可')
                if 'before' not in d: continue
                fields=[]
                if a['type']=='route':
                    fields.extend(a.get('guide',[]))
                    for time,name,num in a['entries']:
                        fields.extend([time,name,'第'+str(num)+'页'])
                        check(norm(name) in pages[num-1][0],'目录错位')
                elif a['type']=='front':fields=d['front']
                elif a['type']=='info':fields=[y for x in a['items'] for y in x]
                elif a['type']=='site':
                    l=d['loc'][a['index']]
                    fields=[l['camera'],a.get('gap') or l['fallback'],l['elements']]
                    for key in ('distance','subject','wind','must','approach'):
                        check(norm(l[key]) in notes,'缺机位备注 '+key)
                elif a.get('badge'):
                    fields=[a['tip'],a['label'],a['badge'],a['how']]+[t['angle'] for t in a['photos'][:-1]]
                else:fields=[a['tip'],a['label']]
                check(all(norm(v) in text for v in fields),'缺少预期正文')
        print(len(pages),'slides,',sum(len(x[1]) for x in pages),'pictures,',sum(bool(x[2]) for x in pages),'slides with notes')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pptx')
    parser.add_argument('--field')
    args=parser.parse_args()
    inspect(args.pptx,args.field)
