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
const musicIntro=layout('选曲安排',[['题目',box(50,36,1170,78),style(32,true)]]);
const opener=layout('现场勘景',[title,section,['现场重点',box(51,83,1170,43),style(18,false,grey)],['拍摄方法',box(51,581,1178,48),style(19,true)],['备选',box(51,636,1129,56),style(16,false,grey)]]);
const groups=[2,3].map(n=>layout(n+' 张摆姿对照',[title,section,...Array.from({length:n},(_,i)=>['口令'+(i+1),box(46+i*(1204/n),554,1204/n-18,77),style(17,true,ink,'center')]),['摄影提示',box(49,642,1121,57),style(16,false,grey)]]));
const field=[2,3].map(n=>layout('实景与'+n+'个动作',[title,section,
 ['实景说明',box(40,96,246,41),style(15,true,red)],
 ['地标',box(40,403,250,58),style(17,true)],
 ['现场调整',box(40,477,246,133),style(16,false,grey,'left','top')],
 ...Array.from({length:n},(_,i)=>['取景'+(i+1),box(316+i*930/n,522,930/n-14,43),style(15,true,red,'center')]),
 ...Array.from({length:n},(_,i)=>['引导'+(i+1),box(316+i*930/n,565,930/n-14,57),style(16,true,ink,'center')]),
 ['摄影提示',box(40,634,1128,65),style(17,false,ink)]]));
const board=layout('现场与动作参考',[
  ['标题',box(20,2,790,50),style(24,true)],
  ['场次',box(815,4,445,46),style(15,true,grey,'right')],
  ['现场调整',box(22,646,1155,32),style(15,true)],
  ['拍摄提示',box(22,678,1155,32),style(15,false,grey)]]);
const prep=layout('拍前确认',[['标题',box(44,18,1160,65),style(30,true)]]);
function arrange(images){
 // Compare equal strips with a full-height location photo. Preserve every edge and the reading order.
 const fits=[],gap=6;
 for(const hero of [0,1]){
   const side=hero?534*images[0].ratio+gap:0;
   if(side>540)continue;
   const tail=images.slice(hero),width=1240-side;
   const cell=(t,h)=>Math.max(t.ratio*h,Math.max(136,t.caption.length*18+6,(t.angle?.length||0)*17+32));
   for(let split=1;split<=tail.length;split++){
     const lines=[tail.slice(0,split),tail.slice(split)].filter(x=>x.length);
     const available=584-50*lines.length-gap*(lines.length-1);
     const measure=(r,h)=>r.reduce((s,t)=>s+cell(t,h),0)+gap*(r.length-1);
     if(lines.some(r=>r.length>6||measure(r,0)>width))continue;
     const heights=lines.map(r=>{
       let lo=0,hi=available;
       for(let i=0;i<20;i++){const h=(lo+hi)/2;if(measure(r,h)<=width)lo=h;else hi=h}
       return lo;
     });
     const scale=Math.min(1,available/heights.reduce((a,b)=>a+b));
     const rows=lines.map((r,i)=>{
        const h=heights[i]*scale;
        return {h,images:r,span:measure(r,h),area:r.reduce((s,t)=>s+h*h*t.ratio,0)};
     });
     const min=Math.min(...rows.map(x=>x.h));
     const score=rows.reduce((s,x)=>s+x.area,0)+side*440-Math.max(0,185-min)*3000;
     const cells=hero?[{t:images[0],x:20,y:56,w:side-gap,h:534}]:[];
     let y=56+(584-rows.reduce((s,x)=>s+x.h+50,0)-gap*(rows.length-1))/2;
     for(const row of rows){
       let x=20+side+(width-row.span)/2;
       for(const t of row.images){
         const w=cell(t,row.h);
         cells.push({t,x,y,w,h:row.h});
         x+=w+gap;
       }
       y+=row.h+50+gap;
     }
     fits.push({cells,score});
   }
 }
 const best=fits.sort((a,b)=>b.score-a.score)[0];
 if(!best||best.cells.some(c=>c.h<115||c.w<110))throw Error('画面太小，请拆页或更换极端宽高比的图片');
 return best.cells;
}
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

const cream='#F8F5EE',brown='#60452F',charcoal='#292923';
const spread=(name,x,y,w,h,pt)=>layout(name,[['标题',box(x,y,w,h),style(pt,false,charcoal)]],cover);
const templates={
 welcome:spread('往期作品',540,86,700,101,38),together:spread('见面前',43,20,1188,90,32),
 start:spread('拍摄提案',540,84,700,100,40),look:spread('衣服与妆发',52,50,560,104,37),
 meet:spread('集合安排',532,44,695,93,37),story:spread('场景组图',42,15,1180,79,32),
 dark:layout('横幅对照',[['标题',box(44,522,1174,82),style(32,false,cream)]],cover)
};
const digest=layout('摄影师速查',[['标题',box(41,15,1190,66),style(29,true)]]);
// Fit a row or two rows between full-height portraits, without cropping or reordering.
async function portfolioPage(p,refs){
 const gap=9,W=1210,H=593,ratio=xs=>xs.reduce((s,t)=>s+t.ratio,0);
 let best;
 for(const left of [0,1])for(const right of [0,1]){
  const middle=refs.slice(left,refs.length-right);
  for(let split=1;split<=middle.length;split++){
   const rows=[middle.slice(0,split),middle.slice(split)].filter(a=>a.length);
   const side=(left?refs[0].ratio:0)+(right?refs.at(-1).ratio:0);
   const width=h=>Math.min(W-side*h-(left+right)*gap,
     (h-gap*(rows.length-1)+rows.reduce((s,r)=>s+(r.length-1)*gap/ratio(r),0))/rows.reduce((s,r)=>s+1/ratio(r),0));
   const height=w=>rows.reduce((s,r)=>s+(w-gap*(r.length-1))/ratio(r),gap*(rows.length-1));
   let low=0,high=H;
   for(let it=0;it<24;it++){
    const h=(low+high)/2;
    if(height(W-side*h-(left+right)*gap)>h)low=h;else high=h;
   }
   const h=high,w=width(h);
   const cells=[];
   let x=(1280-side*h-w-(left+right)*gap)/2,y=94+(H-h)/2;
   if(left){cells.push([refs[0],x,y,h*refs[0].ratio,h]);x+=h*refs[0].ratio+gap}
   let top=y;
   for(const row of rows){
    let xx=x;
    const ht=(w-gap*(row.length-1))/ratio(row);
    for(const t of row){cells.push([t,xx,top,ht*t.ratio,ht]);xx+=ht*t.ratio+gap}
    top+=ht+gap;
   }
   if(right)cells.push([refs.at(-1),x+w+gap,y,h*refs.at(-1).ratio,h]);
   const min=Math.min(...cells.map(c=>Math.min(c[3],c[4])));
   const score=cells.reduce((s,c)=>s+c[3]*c[4],0)+min*500;
   if(min>=96&&(!best||best.score<score))best={cells,score};
  }
 }
 if(!best)throw Error('作品宽高比差异过大，请重新精选');
 for(const cell of best.cells)await pic(p,...cell);
}
const clientTitle=(name,x=48,w=1184)=>layout(name,[['标题',box(x,24,w,75),style(30,true,charcoal)]],cover);
const clientLayouts={
 right:clientTitle('本人照片与准备',588,650),left:clientTitle('试拍说明',46,644),
 full:clientTitle('拍前沟通'),hero:layout('客人封面',[['标题',box(586,152,659,104),style(32,true,charcoal)]],cover),
 plain:layout('文字封面',[['标题',box(78,152,1124,104),style(39,true,charcoal)]],cover)
};
async function clientPage(a){
 const k=a.kind,img=a.photos[0],left=k==='guidance',first=k==='clientCover';
 const template=first?(img?'hero':'plain'):(!img||k==='portfolio'?'full':left?'left':'right');
 const p=clientLayouts[template](a.title),rows=a.items;
 p.background.fill='#FBF9F5';
 const put=(s,x,y,w,h,size,bold=false,col=charcoal)=>text(p,'说明',s,x,y,w,h,style(size,bold,col));
 if(k==='portfolio'){
  await portfolioPage(p,a.photos);
 }else if(k==='itinerary'){
  put(rows[0][0],50,110,1180,54,21,true,red);
  put(rows[1][0],50,169,1180,60,18);
  const steps=rows.slice(2,-3);
  steps.forEach(([t,s],i)=>{
   put(t,50,246+i*61,152,58,16,true);put(s,210,246+i*61,515,58,15);
  });
  rows.slice(-3,-1).forEach(([t,s],i)=>{
   put(t,755,248+i*184,480,41,18,true,red);put(s,755,291+i*184,480,128,16);
  });
  put(rows.at(-1)[0],50,623,1182,78,16,false,grey);
 }else{
  if(img)await pic(p,img,left?740:0,0,540,720);
  const x=img?(left?46:588):first?78:48,w=img?644:1100;
  if(first){
   put(rows[0][0],x,60,w,74,18,true,red);
   put(rows[1][0],x,295,w,73,20);
   put(rows[2][0],x,433,w,189,19);
  }else{
   const wardrobe=k==='wardrobe',pitch=wardrobe?117:182;
   rows.forEach(([t,s],i)=>{
    const y=(wardrobe?111:125)+i*pitch;
    put(t,x,y,w,37,wardrobe?17:19,true,red);
    put(s,x,y+38,w,wardrobe?76:114,wardrobe?16:17);
   });
  }
 }
 return p;
}
async function spreadPage(a){
 if(['clientCover','guidance','portfolio','wardrobe','preparation','itinerary'].includes(a.kind)&&a.type==='show')return clientPage(a);
 const guest=a.type==='show',k=a.kind,refs=a.photos,rows=a.items;
 const dark=k==='story'&&refs.reduce((sum,t)=>sum+t.ratio,0)>3.25;
 const p=guest?templates[dark?'dark':k](a.title):digest(a.title);
 if(guest)p.background.fill=dark?'#232321':cream;
 const put=(value,x,y,w,h,pt,b=false,col=guest?charcoal:ink)=>text(p,'说明',value,x,y,w,h,style(pt,b,col));
 const photo=(i,...args)=>pic(p,refs[i],...args);
 const row=async(pics,x,y,w,h,gap=10)=>{
   if(!pics.length)return;
   const ratios=pics.reduce((n,t)=>n+t.ratio,0),spaces=gap*(pics.length-1);
   const ht=Math.min(h,(w-spaces)/ratios);
   let left=x+(w-spaces-ratios*ht)/2;
   for(const t of pics){await pic(p,t,left,y,ht*t.ratio,h);left+=ht*t.ratio+gap}
 };
 const sectionLine=([t,l],x,y,w)=>{
   put(t,x,y,w,42,18,true,red);put(l,x,y+45,w,89,16)
 };
 const v=rows.map(r=>r[0]);
 if(k==='welcome'){
   await photo(0,0,0,506,720);
   put(v[0],544,28,690,48,17,false,brown);
   put(v[1],544,198,673,140,23);
   if(refs.length>1){
     await photo(1,544,365,414,321);
     put(v[2],980,368,257,308,16,false,brown);
   }else put(v[2],544,368,670,182,18,false,brown);
 }else if(k==='together'){
   if(refs.length)await photo(0,27,120,323,544);
   const x=refs.length?378:49,w=(1242-x)/2-17;
   for(let i=0;i<3;i++){
     put(['衣服和鞋','妆发','随身带'][i],x,117+182*i,w,43,18,true,brown);
     put(v[i],x,162+182*i,w,128,16);
   }
   for(let i=0;i<5;i++)put(v[3+i],x+w+34,108+i*116,w,112,16,i===0||i===4);
 }else if(k==='start'){
   await photo(0,0,0,503,720);
   put(v[0],544,27,690,48,17,false,brown);
   put(v[1],544,191,690,46,21,true);
   put(v[2],544,244,690,61,16);
   put(v[3],544,308,690,73,16);
   await photo(1,544,392,436,302);
   put(v[4],1004,394,239,292,16,false,brown);
 }else if(k==='story'){
   await row(refs,15,dark?12:100,1250,dark?501:498);
   put(v[0],44,612,1186,87,19,false,dark?cream:brown);
 }else if(k==='look'){
   if(refs.length===1||refs.every(t=>t.ratio<0.92))await row(refs,621,20,633,680);
   else for(let i=0;i<2;i++)await photo(i,655,6+358*i,605,350);
   for(const [i,t] of ['衣服和鞋','妆发','随身带'].entries()){
     const y=166+i*170;
     put(t,55,y,558,44,21,true,brown);put(v[i],55,y+46,548,111,17)
   }
 }else if(k==='meet'){
   await photo(0,0,0,493,720);
   for(const [i,s] of v.entries())put(s,537,145+i*111,685,102,i?17:21,i===0||i===4,i===4?brown:charcoal)
 }else if(k==='visit'){
   put(v[0],42,86,1195,49,16);
   const w=1196/refs.length;
   for(const [j,lines] of rows.slice(1,-1).entries()){
     const x=42+w*j;
     await photo(j,x,148,w-12,206);
     put(lines[0],x,364,w-10,56,15.5,true,red);
     for(const [i,s] of lines.slice(1).entries())put(s,x,421+47*i,w-12,46,14)
   }
   put(v.at(-1),42,617,1141,73,16,true)
 }else if(k==='style'){
   const n=Math.ceil(refs.length/2);
   if(refs.length<3)await row(refs,34,98,594,562);
   else {await row(refs.slice(0,n),34,98,594,271);await row(refs.slice(n),34,380,594,271)}
   rows.forEach((r,i)=>sectionLine(r,658,91+i*144,577))
 }else if(k==='weather'){
   put(v[0],42,85,1194,64,16);
   for(const [i,r] of rows.slice(1,-1).entries()){
     const y=157+144*i;
     put(r[0],42,y,441,49,17,true,red);put(r[1],42,y+51,439,83,15);
     put(r[2],503,y,732,72,16);put(r[3],503,y+74,732,65,15,true,grey)
   }
   put(v.at(-1),42,598,1131,92,16,true)
 }else if(k==='check'){
   const n=Math.ceil(rows.length/2);
   rows.forEach((r,i)=>sectionLine(r,43+606*Math.floor(i/n),93+i%n*144,572));
 }
 return p;
}

const links=d.sources.map(x=>x.join('  '));
if(!/^[a-zA-Z0-9_-]+$/.test(process.argv[2]||'1'))throw Error('Invalid revision');
await Promise.all(['tmp','out'].map(dir=>fs.mkdir(dir,{recursive:true})));
for(const a of d.pages){
 const t=a.photos[0],refs=a.photos;
 const sources=refs.map((x,j)=>(j+1)+'  '+source(x)).concat(a.links||[]);
 const memo=[...(a.notes||[])].filter(Boolean);
 let p;
 if(a.type==='digest'||a.type==='show'){
   p=await spreadPage(a);
 }else if(a.type==='front'){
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
   p=(a.kind==='music'?musicIntro:intro)(a.title); if(t)await pic(p,t,800,0,480,648);
   for(const [j,[label,line]] of a.items.entries()){
     const y=139+j*132;
     text(p,label,label,52,y,t?697:1150,40,style(18,true,red));
     text(p,label+'说明',line,52,y+44,t?695:1150,83,style(17,false,ink,'left','top'));
   }
 }else if(a.type==='prep'){
   p=prep(a.title);
   for(const [j,[heading,lines]] of a.groups.entries()){
     const x=46+614*(j%2), y=101+288*Math.floor(j/2);
     text(p,'阶段',heading,x,y,565,42,style(21,true,red));
     for(const [i,line] of lines.entries())
       text(p,'核对项',line,x,y+53+i*47,570,44,style(16));
   }
 }else if(a.type==='board'){
   p=board(a.title,a.label,a.how,a.tip);
   const here=refs.at(-1);
   const images=[{...here,caption:here.caption.length<=10?here.caption:a.title.split('　')[0].slice(0,9)},...refs.slice(0,-1)];
   sources.unshift(sources.pop().replace(/^\d+  /,'实景  '));
   memo.push(here.caption);
   for(const [j,{t,x,y,w,h}] of arrange(images).entries()){
     await pic(p,t,x,y,w,h);
     text(p,'机位',j?j+'  '+t.angle:a.ground_label,x,y+h,w,23,style(12.5,true,j?grey:red,'center'));
     text(p,'口令',t.caption,x,y+h+23,w,27,style(13,true,ink,'center'));
   }
 }else if(a.type==='site'){
   const l=d.loc[a.index],s=d.sections[a.index];
   p=opener(s.name,(l.label||'实景')+'　'+s.time,l.elements+'　　'+s.heading,l.camera,a.gap?'缺口 · '+a.gap:l.fallback);
   const photoHeight=a.music_line?388:435;
   if(a.music_line)text(p,'选曲与引导',a.music_line,51,532,1170,42,style(16,true,red));
   const total=refs.reduce((sum,x)=>sum+x.ratio,0),h=Math.min(photoHeight,(1170-24*(refs.length-1))/total);
   let x=(1280-h*total-24*(refs.length-1))/2;
   for(const v of refs){await pic(p,v,x,138,v.ratio*h,photoHeight);x+=v.ratio*h+24}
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
