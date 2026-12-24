"""Run in a private shoot directory. Use a trusted, reviewed field.json only."""
import argparse,sys,os,shutil,subprocess,tempfile,json,importlib.util
from pathlib import Path
from plan import read,build,need,config
from intake import start
from elements import queries
from check_pptx import inspect
from wording import review
from boards import enforce
from editions import client, stage, STAGES, skeleton
HERE=Path(__file__).resolve().parent
def env():
    root=Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies'
    p=list((Path.home()/'.codex/plugins/cache/openai-primary-runtime/presentations').glob('*/skills/presentations'))
    return dict(NODE=os.getenv('NODE') or str(root/'node/bin/node'),PY=os.getenv('PY') or str(root/'python/bin/python3'),
        RUNTIME_NODE_MODULES=os.getenv('RUNTIME_NODE_MODULES') or str(root/'node/node_modules'),
        PRES=os.getenv('PRES') or (str(max(p,key=lambda f:f.stat().st_mtime)) if p else ''))
def doctor():
    a=env()
    return {**{k:Path(v).is_file() for k,v in a.items() if k in ['NODE','PY']},
      'layout':all((Path(a['PRES'])/'container_tools'/x).is_file() for x in ['native_layout_slots.mjs','artifact_tool_utils.mjs','inspect_presentation_package_integrity.py','inspect_presentation_layout_geometry.py']),
      'runtime':(Path(a['RUNTIME_NODE_MODULES'])/'@oai/artifact-tool').is_dir(),
      'pillow':bool(importlib.util.find_spec('PIL')),
      'playwright':bool(importlib.util.find_spec('playwright')),
      'chrome':bool(shutil.which('google-chrome') or Path('/Applications/Google Chrome.app').exists() or shutil.which('chrome')),
      'render':bool(shutil.which('soffice') or Path('/Applications/Keynote.app').exists())}
def printj(x): print(json.dumps(x,ensure_ascii=False,indent=2))
def source_mix(plan,approved=False):
    stats=plan["summary"]
    def count_site(domain):
        return sum(n for host,n in stats["domains"].items() if host==domain or host.endswith("."+domain))
    sina=count_site("sina.com.cn")+count_site("sina.cn")
    stats["reference_hosts"]={"xhs":count_site("xiaohongshu.com"),"wechat":count_site("mp.weixin.qq.com"),"sina":sina}
    majority=2*sina>sum(stats["domains"].values())
    if majority and not approved:
        stats["warnings"].append("新浪来源 "+str(sina)+" 张，已超过摆姿参考的一半。正式版请先补其他来源")
    return majority and not approved

def run(source,out):
    d=read(source)
    need('before' in d,'旧数据只做回读，新生成请使用 0.4 字段')
    if d.get('mode')!='proposal':
        need(d.get('review_mode') in ('directing','custom'),'新项目请填写 review_mode 及逐帧景别，旧项目可用 check_pptx.py 回读')
        if d.get('review_mode')=='custom':need(str(d.get('custom_reason') or '').strip(),'定制范围请说明摄影师的具体要求')
    d.setdefault('loc',[])
    d.setdefault('sections',[])
    d.setdefault('route',[])
    paired=d.get('review_mode')=='directing' and d.get('mode')!='proposal'
    if paired:
        d.setdefault('stage','scout')
    plan=build(d,source.parent,audit_only=out is None)
    guest=None
    if paired and ('digest' not in d or 'stories' not in (d.get('share') or {})):
        message='生成双版需先整理 digest 四页摘要和 share.stories 场景精选，见 references/editions.md'
        need(out is None,message)
        plan['summary']['warnings'].append(message)
    elif paired and d['share'].get('photos')==[] and d['share'].get('source','portfolio')=='portfolio':
        plan['summary']['warnings'].append('缺少获准展示的往期作品，本次仅生成摄影师版，客人版待补图')
        plan['summary']['guest']={'status':'NEEDS_PORTFOLIO','pictures':0,'slides':0}
    elif paired:
        guest=client(d,source.parent,boards=plan["pages"])
        guest['summary']['copy_review']=review(guest['pages'],{})
        plan['summary']['guest']=guest['summary']
    allow=isinstance(d.get("sina_request"),str) and bool(d["sina_request"].strip())
    blocked=source_mix(plan,allow)
    plan['summary']['copy_review']=review(plan['pages'],d)
    if out is None:
        plan['summary']['title_index']=[f"{i}  {page['title']}" for i,page in enumerate(plan['pages'],1)]
    printj(plan['summary'])
    if out and blocked and not (d.get("draft") is True and "草案" in d["front"][0]):
        raise ValueError("新浪图文占多数，先补其他来源。摄影师明确指定时记录 sina_request")
    if out is None:return
    enforce(d,plan["summary"]["book"])
    need(out.suffix.lower()=='.pptx','请提供 .pptx 文件名')
    need(all(doctor()[k] for k in ('NODE','PY','runtime','layout','pillow')),'运行 doctor 核对环境')
    jobs=[(out,plan,False)]
    if paired:
        pro,label=STAGES[stage(d)]
        jobs=[(out.with_name(out.stem+'-摄影师版-'+pro+'.pptx'),plan,False)]
        if guest:
            jobs.append((out.with_name(out.stem+'-客人版-'+label+'.pptx'),guest,True))
        else:
            print('客人版待补往期作品，本次仅导出摄影师版。')
    need(all(not target.exists() for target,_,_ in jobs),'已有同名文件，请换版本名')
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pair-',dir=source.parent) as scratch:
        files=[]
        for target,book,public in jobs:
            tmp=Path(scratch)/target.name
            render(source,d,tmp,book,public)
            files.append((tmp,target))
        written=[]
        try:
            for tmp,target in files:
                with target.open('xb') as dst,tmp.open('rb') as src:
                    written.append(target)
                    shutil.copyfileobj(src,dst)
        except Exception:
            for target in written:target.unlink(missing_ok=True)
            raise
        for target in written: print('已通过结构检查，请逐页渲染复核',target)

def render(source,d,out,plan,public):
    settings=env()
    with tempfile.TemporaryDirectory(prefix='render-',dir=source.parent) as tmp:
        wd=Path(tmp)
        (wd/'node_modules').symlink_to(Path(settings['RUNTIME_NODE_MODULES']).resolve(),target_is_directory=True)
        shutil.copy(HERE/'field.mjs',wd)
        for pg in plan['pages']:
            for im in pg['photos']:im['file']=str((source.parent/im['file']).resolve())
        doc={'sources':[]} if public else {k:d[k] for k in ('front','direction','route','sources','loc','sections')}
        if not public and plan['summary'].get('stage'):
            doc['route']=[d['route'][0], *d['route'][1:]]
            doc['route'][1]=d['front'][2]+'　'+d['front'][3]+'　'+d['route'][1]
        doc.update(pages=plan['pages'],font=d.get('font','PingFang SC'))
        (wd/'plan.json').write_text(json.dumps(doc,ensure_ascii=False),encoding='utf8')
        subprocess.run([settings['NODE'],'field.mjs','1'],cwd=wd,env={**os.environ,**settings},check=True)
        target=wd/'out/field1.pptx'
        inspect(target,source,public,expected=plan['pages'])
        for name,data in [('audit',plan['summary']),('validation',read(wd/'tmp/validation1.json'))]:
            (source.parent/(out.stem+'.'+name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
        shutil.copyfile(target,out)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['doctor','start','queries','audit','build','profile','visit'])
    p.add_argument('source',type=Path,nargs='?')
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    if a.action=='doctor':printj(doctor());return
    if a.action=='profile':printj(config());return
    if a.action=='start':
        x=start(read(a.source) if a.source else {},config());printj(x)
        return 2 if x['status']=='ASK' else 0
    if not a.source or (a.action=='build' and not a.out):p.error('需要 field.json，build 另需 --out 文件.pptx')
    try:
        if a.action=='visit':
            printj(skeleton(read(a.source)))
            return
        if a.action=='queries':
            printj(list(queries(read(a.source))))
            return
        run(a.source.resolve(),a.out.resolve() if a.action=='build' else None)
    except (ValueError,KeyError,TypeError,OSError,IndexError) as e:p.error('请核对输入或环境 '+str(e))
if __name__=='__main__':
    os.umask(0o077)
    sys.exit(main())
