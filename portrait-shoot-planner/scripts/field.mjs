import fs from 'node:fs/promises';
import path from 'node:path';
import {Presentation,PresentationFile} from '@oai/artifact-tool';
const tools=process.env.PRES+'/container_tools/';
const {defineLayoutSlot,fillLayoutSlot,addSlideNumber}=await import(tools+'native_layout_slots.mjs');
const {makeSpeakerNotesParagraphs,finalizePresentation}=await import(tools+'artifact_tool_utils.mjs');
const d=JSON.parse(await fs.readFile('plan.json','utf8')),P=Presentation.create({slideSize:{width:1280,height:720}});
const font=d.font||'PingFang SC',ink='#202224',red='#A12A35',grey='#54595F';
const box=(left,top,width,height)=>({left,top,width,height});
const style=(pt,bold=false,color=ink,alignment='left',verticalAlignment='middle')=>({typeface:font,fontSize:pt+'pt',bold,color,alignment,verticalAlignment,autoFit:'none',insets:0,wrap:'square'});
const body=P.masters.add('现场'),cover=P.masters.add('封面');
addSlideNumber(body,{position:box(1198,659,44,40),style:style(14,true,grey,'right')});
function layout(name,slots,master=body){
 const l=P.layouts.add(name);l.setParentLayoutId(master.id);
 const fields=slots.map(([name,position,style],index)=>defineLayoutSlot(l,{name,position,style,index,type:index?'body':'title'}));
 return (...strings)=>{const p=P.slides.add({layoutId:l.id});p.background.fill='#FFFFFF';fields.forEach((v,i)=>fillLayoutSlot(p,v,strings[i]));return p}
}
const title=['标题',box(49,21,814,65),style(31,true)],section=['场次',box(870,29,359,47),style(16,true,red,'right')];
const front=layout('封面',[['主题',box(58,235,705,109),style(51,true)],['拍摄对象',box(62,167,635,48),style(21,true,red)],['时间',box(63,372,630,50),style(20)],['器材',box(63,600,641,58),style(17,false,grey)]],cover);
const intro=layout('拍摄安排',[['题目',box(50,36,720,78),style(32,true)]]);
const opener=layout('现场勘景',[title,section,['现场重点',box(51,83,1170,43),style(18,false,grey)],['拍摄方法',box(51,581,1178,48),style(19,true)],['备选',box(51,636,1129,56),style(16,false,grey)]]);
const groups=[2,3].map(n=>layout(n+' 张摆姿对照',[title,section,...Array.from({length:n},(_,i)=>['口令'+(i+1),box(46+i*(1204/n),554,1204/n-18,77),style(17,true,ink,'center')]),['摄影提示',box(49,642,1121,57),style(16,false,grey)]]));
const field=[2,3].map(n=>layout('实景与'+n+'个动作',[title,section,
 ['实景说明',box(40,96,246,41),style(15,true,red)],
 ['地标',box(40,403,250,58),style(17,true)],
 ['现场调整',box(40,477,246,133),style(16,false,grey,'left','top')],
 ...Array.from({length:n},(_,i)=>['取景'+(i+1),box(316+i*930/n,522,930/n-14,43),style(15,true,red,'center')]),
 ...Array.from({length:n},(_,i)=>['引导'+(i+1),box(316+i*930/n,565,930/n-14,57),style(16,true,ink,'center')]),
 ['摄影提示',box(40,634,1128,65),style(17,false,ink)]]));
const notes=(p,cues,sources)=>p.speakerNotes.text=makeSpeakerNotesParagraphs({cues,sources});
const source=t=>{
 if(!t.credit || !(t.local || /^https?:[/][/]/.test(t.url))) throw Error('Check attribution '+t.file);
 return [t.credit,t.origin,t.local?'本次本地资料':t.url,t.license,t.timecode].filter(Boolean).join('  ');
};
async function pic(p,t,x,y,w,h){
 const width=Math.min(w,h*t.ratio),height=width/t.ratio;
 p.images.add({blob:await fs.readFile(t.file),contentType:t.mime,alt:t.caption,fit:'contain',position:box(x+(w-width)/2,y+(h-height)/2,width,height)});
}
function text(p,name,value,x,y,w,h,s){
 let a=p.shapes.add({name,position:box(x,y,w,h),geometry:'textbox',fill:'none',line:{fill:'none',width:0,style:'solid'}});
 a.text=value;a.text.style=s;
}

const links=d.sources.map(x=>x.join('  '));
if(!/^[a-zA-Z0-9_-]+$/.test(process.argv[2]||'1'))throw Error('Invalid revision');
await Promise.all(['tmp','out'].map(dir=>fs.mkdir(dir,{recursive:true})));
for(const a of d.pages){
 const t=a.photos[0],refs=a.photos;
 const sources=refs.map((x,j)=>(j+1)+'  '+source(x)).concat(a.links||[]);
 const memo=[...(a.notes||[])].filter(Boolean);
 let p;
 if(a.type==='front'){
   p=front(...d.front);await pic(p,t,800,0,480,720);
   memo.push(d.direction);sources.push(...links);
 }else if(a.type==='route'){
   p=intro(a.title);await pic(p,t,800,0,480,648);
   for(const [j,[time,name,num]] of a.entries.entries()){
     const y=132+j*62;
     text(p,'时间',time,52,y,202,51,style(18,false,grey));
     text(p,'场景',name,265,y,340,51,style(19,true));
     text(p,'起始页','第 '+num+' 页',612,y,119,51,style(17,true,red,'right'));
   }
   for(const [j,v] of a.guide.entries()){
      text(p,'动作页码','第 '+a.entries[j][2]+' 页',52,354+j*70,105,67,style(16,true,red));
      text(p,'元素导航',v,160,354+j*70,606,67,style(16,false,grey));
   }
   text(p,'时间安排',d.route[1],52,585,676,90,style(17,false,grey));
   memo.push(d.route[2]);sources.push(...links);
 }else if(a.type==='info'){
   p=intro(a.title); if(t)await pic(p,t,800,0,480,648);
   for(const [j,[label,line]] of a.items.entries()){
     const y=139+j*132;
     text(p,label,label,52,y,t?697:1150,40,style(18,true,red));
     text(p,label+'说明',line,52,y+44,t?695:1150,83,style(17,false,ink,'left','top'));
   }
 }else if(a.type==='site'){
   const l=d.loc[a.index],s=d.sections[a.index];
   p=opener(s.name,(l.label||'实景')+'　'+s.time,l.elements+'　　'+s.heading,l.camera,a.gap?'缺口 · '+a.gap:l.fallback);
   const total=refs.reduce((sum,x)=>sum+x.ratio,0),h=Math.min(435,(1170-24*(refs.length-1))/total);
   let x=(1280-h*total-24*(refs.length-1))/2;
   for(const v of refs){await pic(p,v,x,138,v.ratio*h,435);x+=v.ratio*h+24}
   memo.push(...[l.approach,l.subject,l.distance,l.wind,l.must,l.cue,l.alternative,s.adapt,l.confidence].filter(Boolean));
   if(a.gap)memo.push(l.fallback);
   sources.push(...(l.evidence||[]).map(v=>v.source));
 }else if(a.type==='pose' && a.badge){
   const n=refs.length-1,examples=refs.slice(0,n),here=refs[n];
   p=field[n-2](a.title,a.label,a.badge,here.caption,a.how,...examples.map(v=>v.angle),...examples.map(v=>v.caption),a.tip);
   await pic(p,here,40,141,244,255);
   for(const [j,v] of examples.entries())await pic(p,v,316+j*930/n,96,930/n-14,418);
   memo.push(a.tip);
 }else{
   const n=refs.length;
   p=groups[n-2](a.title,a.label,...refs.map(v=>v.caption),a.tip);
   for(const [j,v] of refs.entries())await pic(p,v,46+j*1204/n,99,1204/n-18,448);
   memo.push(a.tip);
 }
 notes(p,memo,[...new Set(sources)]);
}
const workspaceDir=process.cwd(),v=process.argv[2]||'1',candidatePath=path.resolve('tmp/candidate'+v+'.pptx'),finalPath=path.resolve('out/field'+v+'.pptx');
await(await PresentationFile.exportPptx(P)).save(candidatePath);
console.log('exported',candidatePath);
await finalizePresentation({workspaceDir,candidatePath,finalPath,pythonExecutable:process.env.PY,integrityValidatorPath:tools+'inspect_presentation_package_integrity.py',layoutValidatorPath:tools+'inspect_presentation_layout_geometry.py',layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry'],requiredNativeTableOwnerSlides:[],fontPolicy:{basis:'design',families:[font]},verifyArtifactToolImport:true,receiptPath:path.resolve('tmp/validation'+v+'.json')});
console.log(finalPath)
