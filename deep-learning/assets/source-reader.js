import {setupFullscreen} from './reader-fullscreen.js';
import {getDocument,GlobalWorkerOptions,OPS} from './vendor/pdfjs/pdf.min.mjs';
import {readPdf,readPdfManifest} from './slide-offline-cache.js';
const {addText, math, renderBlocks, renderTable, configureReferences, referenceTarget, adaptiveSourcePlan, expandSourceLayout, createSourceLayout, fitSourceLayout} = await import(new URL('./slide-content.js' + new URL(import.meta.url).search, import.meta.url));

const $=s=>document.querySelector(s),config=JSON.parse($('#source-reader-config').textContent);
const canvas=$('#source-canvas'),links=$('#source-links'),persian=$('#persian-page'),status=$('[data-reader-status]');
const picker=$('[data-page-select]'),progress=$('[data-pdf-progress]');
GlobalWorkerOptions.workerSrc=new URL('./vendor/pdfjs/pdf.worker.min.mjs',import.meta.url).href;
let pdf=null,canonicalPdf=null,payload=null,page=1,renderedPage=0,zoom=1,serial=0,task=null,closed=false,lastWidth=720,references=false;
const compactQuery='(max-width:760px), (max-width:950px) and (max-height:500px)';
const compact=()=>matchMedia(compactQuery).matches;
let presenting=false,view=compact()?'source':'both',readingView=view;
let playing=false,playSequence=null,playTimer=null,layoutTask=null,customTool=false,translationFallback=[];
let translationSequence=0,translationController=null,loadTranslationPage=null;
const fa=n=>new Intl.NumberFormat('fa-IR',{useGrouping:false}).format(n);
const clamp=n=>Math.max(1,Math.min(config.pageCount,n));
function fromHash(){const match=location.hash.match(/^#page=(\d+)$/);return match?clamp(Number(match[1])):1;}
page=fromHash();
function element(tag,className,text){const e=document.createElement(tag);if(className)e.className=className;if(text!==undefined)e.textContent=text;return e;}
function message(text,error=false){status.textContent=text;status.dataset.error=String(error);}
function setLoading(active){
 document.body.dataset.loading=String(active);
 for(const panel of [$('#original-panel'),$('#translation-panel')])panel.setAttribute('aria-busy',String(active));
}
function stopPlayback(){playing=false;clearTimeout(playTimer);playTimer=null;controls();}
function schedulePlayback(){
 clearTimeout(playTimer);if(!playing)return;
 const next=playSequence?.[playSequence.indexOf(page)+1];
 if(!next){stopPlayback();return;}
 playTimer=setTimeout(()=>go(next,true,true),2400);
}
function visibleEnglish(record){
 const lines=[];
 for(const block of record.blocks){
  if(block.kind==='not_visible')continue;
  lines.push(block.visible_en??block.source_lines.map(i=>record.lines[i]).join('\n'));
 }
 for(const item of record.image_text||[])if(item.en)lines.push(item.en);
 return lines.join('\n');
}
function renderTranslation(){
 if(!payload)return;
 const record=payload.pages[page-1],fragment=document.createDocumentFragment();
 renderBlocks(fragment,record.blocks,record.tables);
 if(record.image_text?.length){
  const section=element('section','reader-image-labels');section.setAttribute('aria-label','ترجمهٔ نوشته‌ها و برچسب‌های تصویر');
  const imageTables=(record.tables||[]).filter(table=>table.image_text_indices?.length);
  const tableAt=new Map(imageTables.map(table=>[table.image_text_indices[0],table]));
  const tableLabels=new Set(imageTables.flatMap(table=>table.image_text_indices));
  for(const [index,item] of record.image_text.entries()){
   if(tableAt.has(index)){renderTable(section,tableAt.get(index));continue;}
   if(tableLabels.has(index))continue;
   if(item.latex){math(section,item);continue;}
   const p=element('p','reader-image-text');addText(p,item.fa);section.append(p);
  }
  fragment.append(section);
 }
 for(const correction of record.editorial_notes||[]){
  const aside=element('aside','reader-limits reader-editorial');
  aside.append(element('h3','','اصلاح'));
  const text=element('p');addText(text,correction.fa);aside.append(text);
  for(const reference of correction.references||[]){const url=safeExternal(reference.url);if(!url)continue;const a=element('a','reader-reference',reference.label_fa);a.href=url;a.target='_blank';a.rel='noopener noreferrer';const p=element('p');p.append(a);aside.append(p);}
  fragment.append(aside);
 }
 persian.replaceChildren(fragment);translationFallback=[...persian.childNodes];persian.dataset.page=String(page);$('[data-source-text]').textContent=visibleEnglish(record);
 document.querySelector('.reader-translation').scrollTop=0;
}
// Use source typography only when native text and a solid background are measurable.
function styleTranslationFallback(record){
 const layout=record.source_layout;if(!layout||!canvas.width||!canvas.height)return;
 const context=canvas.getContext('2d'), pixels=context.getImageData(0,0,canvas.width,canvas.height).data;
 const sourceWidth=document.querySelector('.reader-original').clientWidth
  ? parseFloat(canvas.style.width) : Math.max(250,document.querySelector('.reader-translation').clientWidth-24)*zoom;
 const byIndex=new Map(layout.lines.map(line=>[line.index,line]));
 const luminance=rgb=>rgb.map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);
 const backgrounds=lines=>{
  const samples=[];
  for(const line of lines){const [l,t,r,b]=line.rect;
   for(let y=0;y<7;y++)for(let x=0;x<15;x++){
    const px=Math.min(canvas.width-1,Math.max(0,Math.floor((l+(r-l)*(x+.5)/15)*canvas.width)));
    const py=Math.min(canvas.height-1,Math.max(0,Math.floor((t+(b-t)*(y+.5)/7)*canvas.height)));
    const offset=(py*canvas.width+px)*4;samples.push([pixels[offset],pixels[offset+1],pixels[offset+2]]);
   }
  }
  const bins=new Map();for(const rgb of samples){const key=rgb.map(v=>v>>4).join(',');const entry=bins.get(key)||[];entry.push(rgb);bins.set(key,entry);}
  const dominant=[...bins.values()].sort((a,b)=>b.length-a.length)[0];
  if(!dominant||dominant.length/samples.length<.72)return null;
  const rgb=[0,1,2].map(channel=>dominant.map(value=>value[channel]).sort((a,b)=>a-b)[Math.floor(dominant.length/2)]);
  return rgb;
 };
 for(const root of translationFallback){if(root.nodeType!==1)continue;
  const nodes=[...(root.matches('[data-source-lines]')?[root]:[]),...root.querySelectorAll('[data-source-lines]')];
  for(const node of nodes){
   delete node.dataset.sourceFallback;node.style.removeProperty('--source-fallback-color');node.style.removeProperty('--source-fallback-background');node.style.removeProperty('--source-fallback-size');
   const indices=node.dataset.sourceLines.split(',').filter(Boolean).map(Number),lines=indices.map(index=>byIndex.get(index));
   if(!lines.length||lines.some(line=>!line||!/^#[0-9a-f]{6}$/i.test(line.color||'')||(line.accents||[]).length))continue;
   const first=lines[0];if(lines.some(line=>line.color!==first.color||Math.abs(line.font_size-first.font_size)>.2))continue;
   const measuredSize=first.font_size/layout.width*sourceWidth;if(measuredSize<12)continue;
   const background=backgrounds(lines);if(!background)continue;
   const foreground=first.color.slice(1).match(/../g).map(value=>parseInt(value,16));
   const lum=[luminance(foreground),luminance(background)].sort((a,b)=>a-b);
   if((lum[1]+.05)/(lum[0]+.05)<4.5)continue;
   node.style.setProperty('--source-fallback-color',first.color);
   node.style.setProperty('--source-fallback-background',`rgb(${background.join(' ')})`);
   node.style.setProperty('--source-fallback-size',`${measuredSize}px`);
   node.dataset.sourceFallback='measured';
  }
 }
}
// Use the rendered page to distinguish empty caption space from broad PDF drawing bounds.
function fitDiagram(stage,plan,pixels){
 const nodes=[...stage.querySelectorAll('.reader-slide-text')];
 const {width,height,data}=pixels;
 const labels=[];
 for(const [i,region] of plan.regions.entries()){
  const node=nodes[i],text=region.block.fa.trim();
  if(/^(?:گام|سر)\s*[۰-۹0-9]+$/.test(text)){
   Object.assign(node.style,{lineHeight:'1',textAlign:'center',whiteSpace:'nowrap'});
  }
  const match=text.match(/^(کلید|مقدار|پرس‌?وجوی?)\s*([۰-۹0-9]+)(?:\s*\([^()]*\))?$/);
  if(match){
   const prefix=match[1]==='کلید'?'K':match[1]==='مقدار'?'V':'Q';
   const symbol=prefix+match[2].replace(/[۰-۹]/g,d=>String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)));
   labels.push([symbol,text]);
   node.textContent=symbol;node.title=text;node.dir='ltr';
   Object.assign(node.style,{direction:'ltr',fontFamily:'Arial,sans-serif',lineHeight:'1',textAlign:'center'});
   continue;
  }
  if(region.rotate||region.clearRect||region.scrollable||region.block.kind==='math'||node.scrollHeight<=node.clientHeight+2)continue;
  const [l,t,r,b]=region.slot;
  const x0=Math.floor(l*width),x1=Math.ceil(r*width),top=Math.floor(t*height);
  if(x0<0||x1>width||top<2||b>1)continue;
  const base=4*((top-1)*width+x0);
  if(data[base+3]!==255)continue;
  const limit=Math.max(.02,t-.35,...plan.regions.filter(other=>other!==region&&other.slot[0]<r&&other.slot[2]>l&&other.slot[1]<t).map(other=>other.slot[3]+.005),
   ...(plan.imageTranslations||[]).filter(item=>item.rect[0]<r&&item.rect[2]>l&&item.rect[1]<t).map(item=>item.rect[3]+.005));
  let y=top;
  rows:while(y>Math.ceil(limit*height)){
   for(let x=x0;x<x1;x++){
    const k=4*((y-1)*width+x);
    for(let c=0;c<4;c++)if(data[k+c]!==data[base+c])break rows;
   }
   y--;
  }
  const extra=Math.min(node.scrollHeight-node.clientHeight+2,Math.floor((top-y-2)*stage.offsetHeight/height));
  if(extra>0){node.style.top=(parseFloat(node.style.top)-extra)+'px';node.style.height=(parseFloat(node.style.height)+extra)+'px';}
 }
 if(!fitSourceLayout(stage)){
  if(!labels.length)return false;
  for(const node of nodes){
   if(node.scrollHeight<=node.clientHeight+2&&node.scrollWidth<=node.clientWidth+2)continue;
   if(node.dir==='ltr'||node.querySelector('code,.katex'))continue;
   node.style.lineHeight='1.15';
  }
  if(!fitSourceLayout(stage))return false;
 }
 if(labels.length){
  const legend=element('div','reader-diagram-legend');legend.dir='rtl';
  Object.assign(legend.style,{display:'flex',flexWrap:'wrap',gap:'4px 18px',justifyContent:'center',padding:'8px',fontSize:'16px'});
  labels.sort(([a],[b])=>Number(a.slice(1))-Number(b.slice(1))||'QKV'.indexOf(a[0])-'QKV'.indexOf(b[0]));
  for(const [symbol,text] of labels){
   const item=element('span'),key=element('bdi','',symbol);key.dir='ltr';
   item.append(key,'  ',text);legend.append(item);
  }
  stage.parentElement.after(legend);
 }
 return true;
}

// Search uniform source pixels for captions that cannot be mapped line by line.
// A failed placement is atomic: the original text stays readable below the figure.
function placeCaptions(holder,blocks,record){
 const stage=holder.querySelector('.reader-slide-stage');
 if(!stage||!blocks.length||record.tables?.length||blocks.some(block=>block.kind==='reference'))return false;
 const width=stage.offsetWidth,height=stage.offsetHeight;
 if(!width||!height||!canvas.width||!canvas.height)return false;
 const raster=element('canvas');raster.width=width;raster.height=height;
 const ctx=raster.getContext('2d');ctx.drawImage(canvas,0,0,width,height);
 const pixels=new Uint32Array(ctx.getImageData(0,0,width,height).data.buffer);
 const color=pixels[0];
 if((color>>>24)!==255)return false;
 const cell=8,cols=Math.floor(width/cell),rows=Math.floor(height/cell);
 const free=new Uint8Array(cols*rows).fill(1);
 for(let y=0;y<rows*cell;y++)for(let x=0;x<cols*cell;x++){
  if(pixels[y*width+x]!==color)free[Math.floor(y/cell)*cols+Math.floor(x/cell)]=0;
 }
 const reserve=(x,y,w,h)=>{
  for(let j=Math.max(0,Math.floor(y/cell)-1);j<Math.min(rows,Math.ceil((y+h)/cell)+1);j++){
   free.fill(0,j*cols+Math.max(0,Math.floor(x/cell)-1),j*cols+Math.min(cols,Math.ceil((x+w)/cell)+1));
  }
 };
 for(const node of stage.querySelectorAll('.reader-slide-text'))reserve(node.offsetLeft,node.offsetTop,node.offsetWidth,node.offsetHeight);
 const placed=[];
 let previousBox=null;
 const ink=ctx.getImageData(0,0,1,1).data;
 const dark=.2126*ink[0]+.7152*ink[1]+.0722*ink[2]<140;
 for(const block of blocks){
  if(block.kind==='not_visible')continue;
  const lines=record.source_layout.lines.filter(line=>block.source_lines.includes(line.index));
  const anchor=lines[0]?.rect||[0,0,1,1];
  const node=element('div','reader-slide-text reader-auto-caption');
  node.dir='rtl';
  Object.assign(node.style,{position:'absolute',height:'auto',visibility:'hidden',lineHeight:'1.3',whiteSpace:'pre-line',
   fontSize:Math.max(20,Math.min(32,(lines[0]?.font_size||20)*width/record.source_layout.width))+'px',
   color:dark?'#fff':'#111',textAlign:'right'});
  if(block.latex)math(node,block);else addText(node,block.fa,block.presentation||{});
  stage.append(node);
  const heights=new Int32Array(cols+1),candidates=[];
  for(let row=1;row<rows-1;row++){
   const stack=[0];
   for(let x=1;x<cols;x++){
    heights[x]=x<cols-1&&free[row*cols+x]?heights[x]+1:0;
    while(heights[stack.at(-1)]>heights[x]){
     const h=heights[stack.pop()],left=stack.at(-1)+1,w=x-left;
     if(w<12||h<4)continue;
     const y=(row-h+1)*cell;
     const distance=previousBox?Math.abs(previousBox.bottom-y)+Math.abs(previousBox.right-x*cell):
      Math.abs(anchor[1]*height-y)+Math.abs(anchor[0]*width-left*cell);
     candidates.push({x:left*cell,y,w:w*cell,h:h*cell,score:distance-w});
    }
    stack.push(x);
   }
  }
  const sizes=new Map();let found=false;
  for(const box of candidates.sort((a,b)=>a.score-b.score)){
   if(!sizes.has(box.w)){
    node.style.width=box.w+'px';
    sizes.set(box.w,[node.scrollWidth,node.scrollHeight]);
   }
   const [w,h]=sizes.get(box.w);
   if(w>box.w||h>box.h)continue;
   Object.assign(node.style,{left:box.x+'px',top:box.y+'px',width:box.w+'px',height:h+'px'});
   reserve(box.x,box.y,box.w,h);previousBox={right:box.x+box.w,bottom:box.y+h};placed.push(node);found=true;break;
  }
  if(!found){
   node.remove();placed.forEach(item=>item.remove());
   // Preserve the whole diagram at its source aspect ratio and extend only the text area.
   const caption=element('div','reader-slide-text reader-flow-caption');
   caption.dir='rtl';
   Object.assign(caption.style,{top:height+'px',left:'0',width:'100%',height:'auto',padding:'12px 32px 20px',
    color:dark?'#fff':'#111',backgroundColor:`rgb(${ink[0]} ${ink[1]} ${ink[2]})`,lineHeight:'1.45',
    fontSize:Math.max(24,Math.min(34,16*width/Math.max(1,holder.clientWidth)))+'px',overflowWrap:'anywhere'});
   for(const item of blocks){
    if(item.kind==='not_visible')continue;
    const row=element('div');
    if(item.latex)math(row,item);else addText(row,item.fa,item.presentation||{});
    caption.append(row);
   }
   stage.append(caption);
   for(const size of [30,28,26,24]){
    if(caption.offsetHeight<=height*.45)break;
    if(size<parseFloat(caption.style.fontSize))caption.style.fontSize=size+'px';
   }
   if(caption.scrollWidth>width+2||caption.offsetHeight>height*.45){caption.remove();return false;}
   stage.querySelector('canvas').style.height=height+'px';
   stage.style.height=(height+caption.offsetHeight)+'px';
   holder.style.height=Math.ceil((height+caption.offsetHeight)*parseFloat(holder.style.width)/width)+'px';
   holder.dataset.captionMode='extended';
   return true;
  }
 }
 placed.forEach(node=>node.style.visibility='visible');
 return placed.length>0;
}

function preserveFigure(record){
 if(!record.source_layout||!canvas.width||!canvas.height||persian.querySelector('[data-source-crop],.reader-slide-holder,.reader-preserved-figure'))return;
 const boxes=[...(record.source_layout.images||[]),...(record.source_layout.graphics||[])].map(item=>item.rect).filter(r=>r?.length===4&&r.every(Number.isFinite));
 if(!boxes.length){
  // Keep vector-only pages available even when there is no extracted image box.
  if(!record.source_layout.lines?.length)return;
  boxes.push([0,0,1,1]);
 }
 // Include every line and drawing that crosses a crop boundary.
 const bounds=[1,1,0,0];
 const include=([x,y,right,bottom])=>{
  bounds[0]=Math.min(bounds[0],x);bounds[1]=Math.min(bounds[1],y);
  bounds[2]=Math.max(bounds[2],right);bounds[3]=Math.max(bounds[3],bottom);
 };
 boxes.forEach(include);
 const lines=record.source_layout.lines.flatMap(line=>line.parts?.length?line.parts:[line]);
 for(let pass=0;pass<=lines.length;pass++){
  const before=bounds.join();
  for(const {rect} of lines){
   if(rect&&rect[0]<bounds[2]+.015&&rect[2]>bounds[0]-.015&&rect[1]<bounds[3]+.015&&rect[3]>bounds[1]-.015)include(rect);
  }
  if(before===bounds.join())break;
 }
 const l=Math.max(0,bounds[0]-.015),t=Math.max(0,bounds[1]-.015);
 const r=Math.min(1,bounds[2]+.015),b=Math.min(1,bounds[3]+.015);
 if(r<=l||b<=t)return;
 const figure=element('canvas','reader-preserved-figure');
 figure.dataset.sourceCrop=JSON.stringify([l,t,r,b]);
 Object.assign(figure.style,{display:'block',maxWidth:'100%',height:'auto',margin:'12px auto'});
 const heading=persian.querySelector('h3');
 if(heading)heading.after(figure);else persian.prepend(figure);
 paintSourceCrops();
}
async function paintPersianLayout(source,canonicalSource,id,selected){
 const record=payload.pages[selected-1];let plan=adaptiveSourcePlan(record,config);
 persian.dataset.layout=plan.reason||'pending';
 if(plan.reason){
  persian.replaceChildren(...translationFallback);paintSourceCrops();
  if(!record.source_layout||record.tables?.length)return;
  const candidate=createSourceLayout(record,{layout:record.source_layout,regions:[],figureLabels:record.image_text||[],tables:[],nativeMath:[]});
  const width=Math.max(280,document.querySelector('.reader-translation').clientWidth-32)*zoom;
  const scale=width/candidate.width;
  candidate.holder.style.width=width+'px';candidate.holder.style.height=candidate.height*scale+'px';
  candidate.stage.style.transform=`scale(${scale})`;
  candidate.background.width=canvas.width;candidate.background.height=canvas.height;
  candidate.background.getContext('2d').drawImage(canvas,0,0);
  persian.prepend(candidate.holder);
  if(placeCaptions(candidate.holder,record.blocks,record)){
   persian.replaceChildren(candidate.holder,...(candidate.companion?[candidate.companion]:[]),...translationFallback.filter(node=>node.matches?.('.reader-editorial')));
   persian.dataset.layout='source-captioned';
  }else candidate.holder.remove();
  return;
 }
 const fallback=translationFallback;let slide=createSourceLayout(record,plan);
 const tableState=[...persian.querySelectorAll('.reader-table-viewport')].map(node=>({left:node.scrollLeft,top:node.scrollTop,focused:document.activeElement===node}));
 const previousCompanion=persian.querySelector('.reader-figure-labels');
 const previousTranscript=persian.querySelector('.reader-mobile-transcript');
 let transcript=null;
 if(config.term==='spring-2026'&&['s04','s05'].includes(config.session)&&fallback.some(node=>node.nodeType===1)){
  transcript=element('details','reader-mobile-transcript');
  if(config.session==='s05'&&[15,16,17,26,38,57].includes(selected))transcript.classList.add('reader-desktop-transcript');
  const summary=element('summary','','متن درشت');transcript.append(summary);
  const content=element('div','reader-mobile-transcript-content');
  for(const node of fallback){if(node.nodeType===1&&node.matches('.reader-editorial'))continue;content.append(node.cloneNode(true));}
  if((selected===36&&record.source_text_sha256==='1fc9bb5b31167061761a0f704cd78f000ff7871b715987edad1bb71d55bc17dc')||(selected===37&&record.source_text_sha256==='eb0be28e9cdc0b33ef5dabd8734de68430d4533216833b659a21f535570a8864')){
   const fa='0.419748؛ 0.194682؛ 0.162429؛ 0.223141',en='0.419748; 0.194682; 0.162429; 0.223141';
   const item=record.image_text?.find(label=>label.fa===fa&&label.en===en);
   const line=[...content.querySelectorAll('.reader-image-text')].find(node=>node.textContent===fa);
   if(item&&line){line.textContent=en;line.dir='ltr';line.style.textAlign='left';}
  }
  transcript.append(content);transcript.open=!!previousTranscript?.open;
 }
 if(previousCompanion&&slide.companion)slide.companion.open=previousCompanion.open;
 function install(...nodes){
  if(plan.deferred?.length&&nodes[0]===slide.holder){
   const remaining=element('section','reader-deferred-text');
   remaining.dir='rtl';
   renderBlocks(remaining,plan.deferred.filter(block=>!plan.tables.some(table=>
    table.source_lines?.some(line=>block.source_lines.includes(line)))));
   if(remaining.childNodes.length)nodes.splice(1,0,remaining);
  }
  if(transcript&&nodes[0]?.classList?.contains('reader-slide-holder')){
   if(config.session==='s04'&&((selected>=6&&selected<=9)||[26,27,36,37].includes(selected)))nodes.splice(1,0,transcript);
   else nodes.push(transcript);
  }
  persian.replaceChildren(...nodes);
  persian.querySelectorAll('.reader-table-viewport').forEach((node,index)=>{const state=tableState[index];if(!state)return;if(state.focused)node.focus({preventScroll:true});node.scrollLeft=state.left;node.scrollTop=state.top;});
 }
 install(slide.holder,...(slide.companion?[slide.companion]:[]),...fallback.filter(node=>node.nodeType===1&&node.matches('.reader-editorial')));
 let available=Math.max(280,document.querySelector('.reader-translation').clientWidth-32)*zoom;
 // Fit the Persian canvas vertically in desktop presentation mode.
 if(presenting && view==='translation' && !compact() && zoom===1){
  const pane=document.querySelector('.reader-translation'),style=getComputedStyle(pane);
  const contentWidth=pane.clientWidth-parseFloat(style.paddingLeft)-parseFloat(style.paddingRight);
  const top=Math.max(0,slide.holder.getBoundingClientRect().top);
  const footer=document.querySelector('.reader-presenter');
  const bottom=footer?.getClientRects().length ? Math.min(window.innerHeight,footer.getBoundingClientRect().top) : window.innerHeight;
  const height=Math.max(100,bottom-top-8);
  available=Math.min(available,contentWidth,height*slide.width/slide.height);
 }
 const scale=available/slide.width;
 slide.holder.style.width=available+'px';slide.holder.style.height=slide.height*scale+'px';
 slide.stage.style.transform=`scale(${scale})`;
 await document.fonts.ready;
 if(id!==serial||page!==selected)return;
 let fitted=fitSourceLayout(slide.stage);
 if(!fitted){
  const expanded=expandSourceLayout(plan);
  if(expanded){
   plan=expanded;slide=createSourceLayout(record,plan);
   if(previousCompanion&&slide.companion)slide.companion.open=previousCompanion.open;
   slide.holder.style.width=available+'px';slide.holder.style.height=slide.height*scale+'px';
   slide.stage.style.transform=`scale(${scale})`;
   install(slide.holder,...(slide.companion?[slide.companion]:[]),...fallback.filter(node=>node.nodeType===1&&node.matches('.reader-editorial')));
  }
  fitted=!!expanded&&fitSourceLayout(slide.stage);
 }
 const measured=document.createElement('canvas'),measureViewport=source.getViewport({scale:slide.width/source.getViewport({scale:1}).width});
 measured.width=Math.ceil(measureViewport.width);measured.height=Math.ceil(measureViewport.height);
 const measurement=source.render({canvasContext:measured.getContext('2d'),viewport:measureViewport,recordOperations:true});layoutTask=measurement;
 try{await measurement.promise;}finally{if(layoutTask===measurement)layoutTask=null;}
 if(id!==serial||page!==selected)return;
 if(!fitted&&!fitDiagram(slide.stage,plan,measured.getContext('2d').getImageData(0,0,measured.width,measured.height))){
  const nodes=[...slide.stage.querySelectorAll('.reader-slide-text')];
  const blocked=new Set();
  const overflows=node=>node.scrollHeight>node.clientHeight+2||node.scrollWidth>node.clientWidth+2;
  for(const [i,region] of plan.regions.entries()){
   if(!region.scrollable&&overflows(nodes[i]))for(const n of region.block.source_lines)blocked.add(n);
  }
  // A PDF line can span multiple labels. Retain or replace the whole connected group.
  let previous;
  do{
   previous=blocked.size;
   for(const block of (plan.adaptiveBlocks||record.blocks))if(block.source_lines.some(n=>blocked.has(n))){
    for(const n of block.source_lines)blocked.add(n);
   }
  }while(blocked.size!==previous);
  const retained=plan.regions.filter(region=>!region.block.source_lines.some(n=>blocked.has(n)));
  if(!retained.length||!blocked.size||plan.tables.length||plan.imageTranslations?.length||plan.regions.some(r=>r.clearRect||r.maskSourceLines)){
   install(...fallback);paintSourceCrops();persian.dataset.layout='text-overflow';return;
  }
  plan={...plan,regions:retained,deferred:(plan.adaptiveBlocks||record.blocks).filter(block=>plan.deferred?.includes(block)||block.source_lines.some(n=>blocked.has(n)))};
  slide=createSourceLayout(record,plan);
  slide.holder.style.width=available+'px';slide.holder.style.height=slide.height*scale+'px';
  slide.stage.style.transform=`scale(${scale})`;
  install(slide.holder,...(slide.companion?[slide.companion]:[]),...fallback.filter(node=>node.nodeType===1&&node.matches('.reader-editorial')));
  if(!fitSourceLayout(slide.stage)&&!fitDiagram(slide.stage,plan,measured.getContext('2d').getImageData(0,0,measured.width,measured.height))){
   install(...fallback);paintSourceCrops();persian.dataset.layout='text-overflow';return;
  }
 }
 const list=await source.getOperatorList(),boxes=source.recordedBBoxes;
 if(id!==serial||page!==selected)return;
 const textOps=new Set([OPS.showText,OPS.showSpacedText,OPS.nextLineShowText,OPS.nextLineSetSpacingShowText]);
 const targets=plan.regions.flatMap(region=>region.lines.filter(line=>!region.maskSourceLines?.includes(line.index)).map(line=>({line,block:region.block}))),selectedOps=new Set(),covered=new Set();
 for(let index=0;index<list.fnArray.length;index++){
  if(!textOps.has(list.fnArray[index])||!boxes||boxes.isEmpty(index))continue;
  const [x0,y0,x1,y1]=[boxes.minX(index),boxes.minY(index),boxes.maxX(index),boxes.maxY(index)];
  targets.forEach((target,number)=>{const [l,t,r,b]=target.line.rect;if(x0>=l-.004&&x1<=r+.004&&y0>=t-.004&&y1<=b+.004){selectedOps.add(index);covered.add(number);}});
 }
 // Missing browser-font ink bounds can still be proved by a unique complete glyph sequence.
 const key=value=>value.normalize('NFKC').replace(/\ufffe/g,'-').replace(/[\s\u0000]/g,'');
 const glyphs=value=>Array.isArray(value)?value.map(glyphs).join(''):(value&&typeof value==='object'&&typeof value.unicode==='string'?value.unicode:'');
 let stream='';const runs=[];
 for(let index=0;index<list.fnArray.length;index++)if(textOps.has(list.fnArray[index])){
  const text=key(glyphs(list.argsArray[index]));if(!text)continue;
  runs.push({index,start:stream.length,end:stream.length+text.length});stream+=text;
 }
 function prove(text,numbers){
  const needle=key(text),start=stream.indexOf(needle);if(needle.length<4||start<0||stream.indexOf(needle,start+1)>=0)return;
  const end=start+needle.length,complete=runs.filter(run=>run.start>=start&&run.end<=end);
  if(!complete.length||complete[0].start!==start||complete.at(-1).end!==end)return;
  complete.forEach(run=>selectedOps.add(run.index));numbers.forEach(number=>covered.add(number));
 }
 targets.forEach((target,number)=>prove(target.line.text??record.lines[target.line.index],[number]));
 const byLine=new Map();targets.forEach((target,number)=>{const index=target.line.index;if(!byLine.has(index))byLine.set(index,[]);byLine.get(index).push(number);});
 for(const [index,numbers]of byLine){
  const text=record.lines[index],parts=numbers.map(number=>targets[number].line).sort((a,b)=>a.rect[0]-b.rect[0]);
  if(parts.every(part=>part.text)&&key(parts.map(part=>part.text).join(''))===key(text))prove(text,numbers);
 }
 for(const region of plan.regions){
  const numbers=targets.map((target,index)=>target.block===region.block?index:-1).filter(index=>index>=0);
  if(numbers.length===region.lines.length)prove(region.lines.map(line=>line.text??record.lines[line.index]).join(''),numbers);
 }
 targets.forEach((target,number)=>{
  if(covered.has(number))return;
  const expected=key(target.line.text??record.lines[target.line.index]),[l,t,r,b]=target.line.rect;
  for(const run of runs){
   if(stream.slice(run.start,run.end)!==expected||!boxes||boxes.isEmpty(run.index))continue;
   const x=(boxes.minX(run.index)+boxes.maxX(run.index))/2,y=(boxes.minY(run.index)+boxes.maxY(run.index))/2;
   if(x>=l-.004&&x<=r+.004&&y>=t-.004&&y<=b+.004){selectedOps.add(run.index);covered.add(number);}
  }
 });
 // Match repeated text only when a single complete operator sequence sits in its source box.
 if(config.term==='spring-2026' && config.session==='s04' && selected===9
   && config.sourceSha256==='4dcd6bb4b6322d6b7e5d30b5f636d2f23678991dfc353b9ca1cbcec41fb41ff5'
   && record.source_text_sha256==='410c138d3bae03bbf04cea0268a0aad126b7765878a047dd5b13214742fdeae4'
   && record.source_layout?.translation_sha256==='df4ec58ba8dc796caefe7a9721857e9837a6c03eff4be4cab1b4997f4b2f6ba1') targets.forEach((target,number)=>{
  if(covered.has(number))return;
  const needle=key(target.line.text??record.lines[target.line.index]);if(!needle||!boxes)return;
  const [l,t,r,b]=target.line.rect,candidates=[];
  for(let start=stream.indexOf(needle);start>=0;start=stream.indexOf(needle,start+1)){
   const end=start+needle.length,parts=runs.filter(run=>run.start>=start&&run.end<=end);
   if(!parts.length||parts[0].start!==start||parts.at(-1).end!==end)continue;
   if(parts.every(run=>{if(boxes.isEmpty(run.index))return false;const x=(boxes.minX(run.index)+boxes.maxX(run.index))/2,y=(boxes.minY(run.index)+boxes.maxY(run.index))/2;return x>=l-.004&&x<=r+.004&&y>=t-.004&&y<=b+.004;}))candidates.push(parts);
  }
  if(candidates.length===1){candidates[0].forEach(run=>selectedOps.add(run.index));covered.add(number);}
 });
 if(covered.size!==targets.length){install(...fallback);paintSourceCrops();persian.dataset.layout='unmatched-operators';return;}
 const viewport=source.getViewport({scale:slide.width/source.getViewport({scale:1}).width});
 const target=slide.background,ratio=Math.max(1,Math.min(2,(devicePixelRatio||1)*scale));target.width=Math.ceil(viewport.width*ratio);target.height=Math.ceil(viewport.height*ratio);
 const context=target.getContext('2d'),drawing=new Set(['fillText','strokeText','fill','stroke','drawImage']);let suppress=false;
 // Execute text operators to preserve their advances; suppress only their paint calls.
 const proxy=new Proxy(context,{get(object,key){const value=Reflect.get(object,key,object);if(typeof value!=='function')return value;if(drawing.has(key))return(...args)=>{if(!suppress)return value.apply(object,args);};return value.bind(object);},set(object,key,value){return Reflect.set(object,key,value,object);}});
 paintSourceCrops();
 const canonicalOps=await canonicalSource.getOperatorList();
 if(id!==serial||page!==selected)return;
 if(canonicalOps.fnArray.length!==list.fnArray.length||!list.fnArray.every((value,index)=>value===canonicalOps.fnArray[index])){install(...fallback);persian.dataset.layout='operator-mismatch';return;}
 const current=canonicalSource.render({canvas:null,canvasContext:proxy,viewport,transform:ratio===1?null:[ratio,0,0,ratio,0,0],background:'#ffffff',operationsFilter:index=>{suppress=selectedOps.has(index);return true;}});layoutTask=current;
 try{await current.promise;if(id===serial&&page===selected){
   persian.dataset.layout=(plan.figureLabels?.length||plan.tables?.length)?'source-canvas-figure-companion':'source-canvas';
   if(plan.deferred?.length&&placeCaptions(slide.holder,plan.deferred,record)){
    persian.querySelector('.reader-deferred-text')?.remove();
    persian.dataset.layout='source-captioned';
   }
  }}catch(error){if(id===serial&&page===selected){install(...fallback);persian.dataset.layout='render-fallback';}if(error?.name!=='RenderingCancelledException')console.warn('Slide layout render failed',error);}finally{if(layoutTask===current)layoutTask=null;}
}
function paintSourceCrops(){
 for(const target of persian.querySelectorAll('[data-source-crop]')){
  const [x0,y0,x1,y1]=JSON.parse(target.dataset.sourceCrop),width=(x1-x0)*canvas.width,height=(y1-y0)*canvas.height;
  const scale=Math.min(1,1024/Math.max(width,height));target.width=Math.max(1,Math.round(width*scale));target.height=Math.max(1,Math.round(height*scale));
  target.getContext('2d').drawImage(canvas,x0*canvas.width,y0*canvas.height,width,height,0,0,target.width,target.height);
  target.dataset.cropReady='true';
 }
}
function controls(){
 picker.value=references?'sources':String(page);$('[data-prev-page]').disabled=!references&&page===1;$('[data-next-page]').disabled=references;
 $('[data-focus-prev]').disabled=!references&&page===1;$('[data-focus-next]').disabled=references;
 $('[data-focus-position]').textContent=fa(Number(config.session.slice(1)))+' · '+(references?'منابع':fa(page)+' / '+fa(config.pageCount));
 document.querySelector('.reader-focus-languages').hidden=references;
 $('[data-next-page]').textContent=!references&&page===config.pageCount?'منابع':'بعدی';
 $('[data-page-total]').hidden=references;$('[data-page-count]').textContent=fa(config.pageCount);$('[data-zoom-out]').disabled=references||zoom<=1;$('[data-zoom-in]').disabled=references||zoom>=3;
 if($('[data-focus-zoom-out]'))$('[data-focus-zoom-out]').disabled=references||zoom<=1;
 if($('[data-focus-zoom-in]'))$('[data-focus-zoom-in]').disabled=references||zoom>=3;
 if($('[data-focus-zoom-fit]'))$('[data-focus-zoom-fit]').disabled=references||zoom<=1;
 $('[data-source-only-toggle]').disabled=references;document.querySelector('.reader-view-controls').hidden=references;
 status.hidden=references;progress.hidden=references||Boolean(pdf&&payload);
 canvas.setAttribute('aria-label',`صفحهٔ ${fa(page)} از ${fa(config.pageCount)}، اسلاید`);
 $('[data-print]').disabled=!references&&renderedPage!==page;
 $('[data-page-experiment]').hidden=references||!config.interactivePages?.includes(page);
 $('[data-focus-experiment]').hidden=references||!config.interactivePages?.includes(page);
 for(const section of ['lab','questions']){
  const control=document.querySelector(`.reader-sections [data-reader-section="${section}"]`);if(!control)continue;
  const pages=section==='lab'?config.interactivePages:config.questionPages;
  const disabled=Array.isArray(pages)&&!pages.includes(page)&&!(customTool&&section==='lab'&&['lab','explore'].includes(document.body.dataset.readerSection));
  control.setAttribute('aria-disabled',String(disabled));control.tabIndex=disabled?-1:0;
  if(disabled)control.removeAttribute('href');
  else{
   const activeTool=customTool&&section==='lab'&&['lab','explore'].includes(document.body.dataset.readerSection);
   const url=new URL(activeTool?$('[data-reader-tools-frame]').src:config.practiceUrl,location.href);
   if(!activeTool){url.searchParams.set('source-page',String(page));url.hash=section==='questions'?'questions':'code';}
   control.setAttribute('href',url.pathname+url.search+url.hash);
  }
 }
 const playable=config.slideSequences?.some(sequence=>sequence.includes(page));
 $('[data-play-slides]').hidden=references||!playable||document.body.dataset.readerSection!=='slides';
 $('[data-play-slides]').textContent=playing?'توقف پخش':'پخش مراحل';$('[data-play-slides]').setAttribute('aria-pressed',String(playing));
}
function safeExternal(raw){try{const url=new URL(raw,new URL(config.pdfUrl,location.href));return ['http:','https:'].includes(url.protocol)?url.href:null;}catch{return null;}}
async function destination(dest){
 const value=typeof dest==='string'?await pdf.getDestination(dest):dest;if(!Array.isArray(value))return;
 const first=value[0];const index=typeof first==='number'?first:await pdf.getPageIndex(first);go(index+1);
}
function readerSize(){const original=$('#original-panel').getBoundingClientRect(),translated=$('#translation-panel').getBoundingClientRect();return Math.round(original.width)+':'+Math.round(translated.width)+':'+(document.body.dataset.sourceOnly==='true'?Math.round(original.height):'');}
let coverFallback=null;
async function showCoverFallback(id,selected){
 if(config.term!=='spring-2026'||config.session!=='s01'||selected!==1||config.sourceSha256!=='33f07553c15df2d9f37960fd45d54e5df3ab795eacea91a82af3cc1ffea9c593')return false;
 const image=element('img','source-cover-fallback');
 image.alt='صفحه ۱ اسلاید';
 const loaded=new Promise(resolve=>{image.onload=()=>resolve(true);image.onerror=()=>resolve(false);});
 image.src=new URL('./s01-first-page-689c5542412903e7.jpg',import.meta.url).href;
 if(!await loaded||closed||id!==serial||page!==selected)return false;
 const width=(document.querySelector('.reader-original').clientWidth?Math.max(250,document.querySelector('.reader-original').clientWidth-32):lastWidth)*zoom;
 const holder=canvas.parentElement;holder.style.width=width+'px';holder.style.height=(width*image.naturalHeight/image.naturalWidth)+'px';
 Object.assign(image.style,{display:'block',width:'100%',height:'auto'});
 canvas.style.display='none';holder.insertBefore(image,links);coverFallback=image;
 return true;
}
async function renderOriginal(retry=0){
 if(!pdf||!payload||!payload.pages[page-1]||closed||references)return;
 const id=++serial,selected=page;lastObservedSize=readerSize();clearTimeout(resizeTimer);
 if(layoutTask){layoutTask.cancel();try{await layoutTask.promise;}catch{}layoutTask=null;}
 if(task){task.cancel();try{await task.promise;}catch{}task=null;}
 if(id!==serial||closed)return;
 coverFallback?.remove();coverFallback=null;canvas.style.display='';
 renderedPage=0;controls();links.replaceChildren();
 message(`در حال نمایش صفحهٔ ${fa(selected)} از ${fa(config.pageCount)}…`);
 try{
  const context=canvas.getContext('2d');if(!context)throw Error('Canvas unavailable');
  context.clearRect(0,0,canvas.width,canvas.height);
  let layoutSource;
  try{layoutSource=await pdf.getPage(selected);}
  catch(error){if(id!==serial||closed)return;console.warn('Layout PDF unavailable',error);}
  if(id!==serial||closed)return;
  const source=await canonicalPdf.getPage(selected);if(id!==serial||closed)return;
  layoutSource??=source;
  const pane=document.querySelector('.reader-original'),base=source.getViewport({scale:1});
  let available=pane.clientWidth?Math.max(250,pane.clientWidth-32):lastWidth;
  if(document.body.dataset.sourceOnly==='true'){
   const style=getComputedStyle(pane),padding=parseFloat(style.paddingTop)+parseFloat(style.paddingBottom);
   available=Math.min(available,Math.max(100,pane.clientHeight-padding)*base.width/base.height);
  }
  lastWidth=available;
  const width=available*zoom,viewport=source.getViewport({scale:width/base.width});
  // The table crops need source detail even when the slide preview is narrow or hidden.
  const ratio=Math.max(Math.min(devicePixelRatio||1,2),persian.querySelector('[data-source-crop]')?2048/viewport.width:1);
  canvas.width=Math.ceil(viewport.width*ratio);canvas.height=Math.ceil(viewport.height*ratio);
  canvas.style.width=viewport.width+'px';canvas.style.height=viewport.height+'px';
  const holder=canvas.parentElement;holder.style.width=viewport.width+'px';holder.style.height=viewport.height+'px';
  const current=source.render({canvasContext:canvas.getContext('2d'),viewport,transform:ratio===1?null:[ratio,0,0,ratio,0,0],background:'#ffffff'});task=current;
  await current.promise;if(id!==serial||closed)return;
  let annotations=[],linksUnavailable=false,layoutUnavailable=false;
  try{annotations=await source.getAnnotations({intent:'display'});}
  catch(error){linksUnavailable=true;console.warn('Slide links unavailable',error);}
  if(id!==serial||closed)return;
  for(const annotation of annotations){
   const url=annotation.url?referenceTarget(safeExternal(annotation.url)):null;if(!url&&!annotation.dest)continue;
   if(!Array.isArray(annotation.rect)||annotation.rect.length!==4||!annotation.rect.every(Number.isFinite)){linksUnavailable=true;console.warn('Invalid slide link geometry');continue;}
   const [x1,y1]=viewport.convertToViewportPoint(annotation.rect[0],annotation.rect[1]),[x2,y2]=viewport.convertToViewportPoint(annotation.rect[2],annotation.rect[3]);
   const rect=[x1,y1,x2,y2],a=element('a','source-link-overlay');
   a.style.left=Math.min(rect[0],rect[2])+'px';a.style.top=Math.min(rect[1],rect[3])+'px';a.style.width=Math.abs(rect[2]-rect[0])+'px';a.style.height=Math.abs(rect[3]-rect[1])+'px';
   a.setAttribute('aria-label',url?'پیوند: '+url:'رفتن به صفحهٔ ارجاع‌شده');
   if(url){a.href=url;a.target='_blank';a.rel='noopener noreferrer';}else{a.href='#';a.addEventListener('click',event=>{event.preventDefault();destination(annotation.dest).catch(()=>message('این ارجاع داخلی در PDF قابل نمایش نیست؛ اصل فایل در دسترس است.',true));});}
   links.append(a);
  }
  try{paintSourceCrops();styleTranslationFallback(payload.pages[selected-1]);await paintPersianLayout(layoutSource,source,id,selected);}
  catch(error){if(error?.name==='RenderingCancelledException'||closed||id!==serial)return;layoutUnavailable=true;console.warn('Persian slide layout unavailable',error);persian.replaceChildren(...translationFallback);persian.dataset.layout='layout-error-fallback';}
  if(id!==serial||closed)return;
  if(!persian.dataset.layout?.startsWith('source-canvas')){
   try{preserveFigure(payload.pages[selected-1]);}catch(error){console.warn('Figure preview unavailable',error);}
  }
  renderedPage=selected;task=null;document.documentElement.dataset.readerReady='true';$('[data-retry-load]').hidden=true;setLoading(false);controls();
  const record=payload.pages[page-1],reviewed=record.text_reviewed&&record.image_text_reviewed;
  message(`صفحهٔ ${fa(page)} از ${fa(config.pageCount)}${reviewed?'':' · ترجمه در بازبینی'}${usesFullPdf(page)?' · این صفحه از فایل کامل جلسه بارگیری می‌شود':''}${linksUnavailable?' · پیوندهای اسلاید در دسترس نیستند':''}${layoutUnavailable?' · نمایش ساده ترجمه':''}`);
  schedulePlayback();
 }catch(error){if(error?.name==='RenderingCancelledException'||closed||id!==serial)return;console.warn('Slide render failed',error);task=null;stopPlayback();
  if(translationFallback.length){
   persian.replaceChildren(...translationFallback);persian.dataset.layout='translation-only';
   setLoading(false);
   if(retry===0){
    setTimeout(()=>{if(id===serial&&!closed&&page===selected)renderOriginal(1);},450);
    return;
   }
  }
  const shown=await showCoverFallback(id,selected);if(id!==serial||closed)return;
  setLoading(false);
  if(shown){renderedPage=selected;document.documentElement.dataset.readerReady='true';controls();message('صفحه ۱ · نمایش تصویری');}
  else message('نمایش این صفحه کامل نشد؛ دوباره تلاش کن.',true);
  $('[data-retry-load]').hidden=false;
 }
}
function leaveReferences(){references=false;document.querySelector('.reader-layout').hidden=false;$('#reader-references').hidden=true;}
function showReferences(update=true){
 selectSection('slides');references=true;serial++;translationSequence++;translationController?.abort();task?.cancel();task=null;
 setLoading(false);
 document.querySelector('.reader-layout').hidden=true;$('#reader-references').hidden=false;
 controls();message('منابع');if(update)history.replaceState(null,'','#sources');
}
function nextPage(){if(references)return;if(page===config.pageCount)showReferences();else go(page+1);}
function previousPage(){go(references?config.pageCount:page-1);}
async function go(number,update=true,fromPlayback=false){
 if(!fromPlayback)stopPlayback();
 if(!Number.isInteger(number))return;leaveReferences();
 const previousSection=document.body.dataset.readerSection,changed=clamp(number)!==page;
 const closeTool=changed&&(customTool||previousSection==='explore');
 page=clamp(number);
 if(closeTool)selectSection('slides');
 else if(changed&&['lab','questions'].includes(previousSection)){
  const available=previousSection==='lab'?config.interactivePages:config.questionPages;
  selectSection(!Array.isArray(available)||available.includes(page)?previousSection:'slides');
 }
 renderedPage=0;controls();
 const selected=page,sequence=++translationSequence;translationController?.abort();translationController=new AbortController();
 setLoading(true);
 serial++;task?.cancel();layoutTask?.cancel();persian.replaceChildren();translationFallback=[];persian.dataset.page=String(selected);delete persian.dataset.layout;
 canvas.getContext('2d')?.clearRect(0,0,canvas.width,canvas.height);links.replaceChildren();document.documentElement.dataset.readerReady='false';message(`در حال بارگیری صفحه ${fa(selected)}…`);
 try{localStorage.setItem('danna-slide-position:v1',JSON.stringify({term:config.term,session:config.session,page}));}catch{}
 if(update)history.replaceState(null,'',`#page=${page}`);window.dispatchEvent(new CustomEvent('danna:source-page',{detail:{term:config.term,session:config.session,page}}));
 try{await loadTranslationPage(selected,translationController.signal);if(closed||references||sequence!==translationSequence||page!==selected)return;
  const record=payload.pages[selected-1],option=[...picker.options].find(item=>item.value===String(selected));
  const heading=record.navigation_title||record.blocks.find(b=>b.kind==='heading')?.fa||record.blocks.find(b=>b.kind!=='not_visible'&&b.fa)?.fa?.split('\n').find(line=>!/^https?:/.test(line))||'';
  if(option)option.textContent=fa(selected)+(heading?' · '+heading.slice(0,100):'');
  renderTranslation();renderOriginal();}
 catch(error){if(closed||sequence!==translationSequence||error?.name==='AbortError')return;setLoading(false);console.warn('Translation unavailable',error);message('بارگیری ترجمه انجام نشد؛ دوباره تلاش کن.',true);$('[data-retry-load]').hidden=false;}
}
function syncPanels(){
 const slides=document.body.dataset.readerSection==='slides',translated=view==='translation';
 document.body.dataset.readerView=view;document.body.dataset.mobileView=view;
 document.body.dataset.sourceOnly=String(presenting&&slides&&view==='source');
 document.body.dataset.presenting=String(presenting);
 $('#original-panel').hidden=slides?translated:translated;
 $('#translation-panel').hidden=slides?view==='source':!translated;
 document.querySelector('.reader-tools-panel').hidden=slides;
 $('[data-return-slide]').hidden=slides;
 for(const [selector,value] of [['[data-view-source]','source'],['[data-view-translation]','translation'],['[data-view-both]','both']])$(selector).setAttribute('aria-pressed',String(view===value));
 document.querySelectorAll('[data-focus-view]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.focusView===view)));
 $('[data-source-only-toggle]').setAttribute('aria-pressed',String(presenting));
}
function setView(value){clearTimeout(resizeTimer);view=value;if(compact()&&document.body.dataset.readerSection!=='slides')selectSection('slides');syncPanels();renderOriginal();}
function selectSection(section,toolUrl=null){
 if(!toolUrl&&((['lab','explore'].includes(section)&&Array.isArray(config.interactivePages)&&!config.interactivePages.includes(page))||(section==='questions'&&Array.isArray(config.questionPages)&&!config.questionPages.includes(page))))return;
 const releaseTool=customTool&&section==='slides';customTool=Boolean(toolUrl);
 if(releaseTool)$('[data-reader-tools-frame]').src='about:blank';
 stopPlayback();
 leaveReferences();
 const slides=section==='slides',translation=$('#translation-panel'),tools=document.querySelector('.reader-tools-panel'),frame=$('[data-reader-tools-frame]');
 document.body.dataset.readerSection=section;syncPanels();
 document.querySelectorAll('[data-reader-section]').forEach(item=>{if(item!==document.body)item.setAttribute('aria-pressed',String(item.dataset.readerSection===(section==='explore'?'lab':section)));});
 if(!slides){const next=toolUrl||(section==='knowledge'?config.knowledgeUrl:config.practiceUrl+((section==='questions'||config.interactivePages?.includes(page))?'?source-page='+page:'')+(section==='questions'?'#questions':'#code'));if(frame.getAttribute('src')!==next)frame.src=next;}
 renderOriginal();
}
document.querySelectorAll('.reader-sections [data-reader-section]').forEach(button=>button.addEventListener('click',event=>{event.preventDefault();selectSection(button.dataset.readerSection);}));
document.querySelectorAll('.reader-sections a[role=button]').forEach(button=>button.addEventListener('keydown',event=>{if(event.key===' '){event.preventDefault();button.click();}}));
$('[data-return-slide]').addEventListener('click',()=>selectSection('slides'));
$('[data-page-experiment]').addEventListener('click',()=>selectSection('explore'));
$('[data-play-slides]').addEventListener('click',()=>{
 if(playing){stopPlayback();return;}
 playSequence=config.slideSequences?.find(sequence=>sequence.includes(page));if(!playSequence)return;
 playing=true;controls();
 if(page===playSequence.at(-1))go(playSequence[0],true,true);else if(renderedPage===page)schedulePlayback();else renderOriginal();
});
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopPlayback();});
$('[data-source-only-toggle]').addEventListener('click',()=>{presenting=!presenting;if(presenting){readingView=view;view='source';zoom=1;}else view=readingView;syncPanels();renderOriginal();});
window.addEventListener('message',event=>{if(event.origin!==location.origin||event.source!==$('[data-reader-tools-frame]').contentWindow||event.data?.type!=='danna-source-page'||!Number.isInteger(event.data.page))return;go(event.data.page);if(event.data.showSlides===true||compact())selectSection('slides');});
$('[data-prev-page]').addEventListener('click',previousPage);$('[data-next-page]').addEventListener('click',nextPage);picker.addEventListener('change',()=>picker.value==='sources'?showReferences():go(Number(picker.value)));
$('[data-retry-load]').addEventListener('click',()=>location.reload());
$('[data-zoom-in]').addEventListener('click',()=>{zoom=Math.min(3,zoom+.25);controls();renderOriginal();});$('[data-zoom-out]').addEventListener('click',()=>{zoom=Math.max(1,zoom-.25);controls();renderOriginal();});
$('[data-view-source]').addEventListener('click',()=>setView('source'));$('[data-view-translation]').addEventListener('click',()=>setView('translation'));
$('[data-view-both]').addEventListener('click',()=>setView('both'));
$('[data-focus-prev]').addEventListener('click',previousPage);$('[data-focus-next]').addEventListener('click',nextPage);
$('[data-focus-exit]').addEventListener('click',()=>$('[data-fullscreen]').click());
$('[data-focus-experiment]').addEventListener('click',()=>selectSection('explore'));
$('[data-focus-zoom-in]')?.addEventListener('click',()=>$('[data-zoom-in]').click());
$('[data-focus-zoom-out]')?.addEventListener('click',()=>$('[data-zoom-out]').click());
$('[data-focus-zoom-fit]')?.addEventListener('click',()=>{zoom=1;controls();renderOriginal();});
document.querySelectorAll('[data-focus-view]').forEach(button=>button.addEventListener('click',()=>setView(button.dataset.focusView)));
setupFullscreen($('[data-fullscreen]'));
new MutationObserver(()=>{
 if(!compact()||document.body.dataset.readerSection!=='slides')return;
 const target=document.body.dataset.immersive==='true'?$('[data-focus-exit]'):$('[data-fullscreen]');
 target.focus({preventScroll:true});
}).observe(document.body,{attributes:true,attributeFilter:['data-immersive']});
$('[data-print]').addEventListener('click',async()=>{if(!references&&renderedPage!==page)return;await document.fonts.ready;window.print();});
document.addEventListener('keydown',event=>{if(event.defaultPrevented||event.shiftKey||event.altKey||event.ctrlKey||event.metaKey||event.target.closest('.reader-table-viewport')||/INPUT|TEXTAREA|SELECT|BUTTON|A/.test(event.target.tagName))return;const action={ArrowLeft:nextPage,PageDown:nextPage,ArrowRight:previousPage,PageUp:previousPage,Home:()=>go(1),End:()=>go(config.pageCount)}[event.key];if(action){event.preventDefault();action();}});
window.addEventListener('hashchange',()=>location.hash==='#sources'?showReferences(false):go(fromHash(),false));
let resizeTimer,lastObservedSize=readerSize();
const resizeObserver=new ResizeObserver(()=>{
 const size=readerSize();if(size===lastObservedSize)return;lastObservedSize=size;
 clearTimeout(resizeTimer);resizeTimer=setTimeout(()=>renderOriginal(),150);
});
resizeObserver.observe(document.querySelector('.reader-original'));
resizeObserver.observe(document.querySelector('.reader-translation'));

const documentOptions={url:config.pdfUrl+'?sha='+config.sourceSha256,cMapUrl:new URL('./vendor/pdfjs/cmaps/',import.meta.url).href,cMapPacked:true,standardFontDataUrl:new URL('./vendor/pdfjs/standard_fonts/',import.meta.url).href,wasmUrl:new URL('./vendor/pdfjs/wasm/',import.meta.url).href,isEvalSupported:false,enableXfa:false,disableAutoFetch:true,disableStream:true,rangeChunkSize:262144};
let loading,canonicalLoading;
const loadingController=new AbortController();
progress.removeAttribute('value');
let pageLoad=null,usesFullPdf=()=>false;
function releasePage(){
 const old=pageLoad;pageLoad=null;if(!old)return;
 old.controller.abort();
 old.promise.then(value=>Promise.all(value.tasks.map(item=>item.destroy()))).catch(()=>{});
}
async function loadTranslationIndex(){
 let legacyPromise=null;
 const legacy=()=>legacyPromise??=(async()=>{
  const response=await fetch(config.translationUrl,{signal:loadingController.signal});
  if(!response.ok)throw Error('translation unavailable');
  const data=await response.json();
  if(data.source?.sha256!==config.sourceSha256||data.pages?.length!==config.pageCount)throw Error('translation identity mismatch');
  return data;
 })();
 const useLegacy=async()=>{
  const data=await legacy();
  loadTranslationPage=async number=>{payload.pages[number-1]=data.pages[number-1];};
  return data;
 };
 if(config.term!=='spring-2026'||config.pageFiles===false||!globalThis.crypto?.subtle)return useLegacy();
 const root=`/deep-learning/source-pages/${config.term}/${config.session}/`;
 const manifestUrl=root+'manifest.json?sha='+config.sourceSha256;
 let storage=null;
 try{storage=await caches.open('danna-persian-page-data-v1');}catch(error){console.warn('Translation cache unavailable',error);}
 let index;
 try{
  let response;
  try{response=await fetch(manifestUrl,{signal:loadingController.signal,cache:'no-cache'});}
  catch(error){if(error?.name==='AbortError')throw error;response=await storage?.match(manifestUrl);if(!response)throw error;}
  if(!response.ok||response.status!==200)throw Error('translation manifest unavailable');
  index=await response.json();
  if(index.schema_version!==1||index.term_id!==config.term||index.session_id!==config.session||index.source?.sha256!==config.sourceSha256||index.page_count!==config.pageCount||index.pages?.length!==config.pageCount||!index.pages.every((entry,i)=>entry.number===i+1&&/^[a-f0-9]{64}$/.test(entry.sha256)&&entry.file===String(i+1).padStart(3,'0')+'-'+entry.sha256+'.json'&&(entry.title===undefined||(typeof entry.title==='string'&&entry.title.length<=200))))throw Error('translation manifest identity mismatch');
  try{await storage?.put(manifestUrl,new Response(JSON.stringify(index),{headers:{'Content-Type':'application/json'}}));}catch(error){console.warn('Translation index cache write failed',error);}
 }catch(error){if(error?.name==='AbortError')throw error;console.warn('Page translation index unavailable; using session translation',error);return useLegacy();}
 for(const option of picker.options){const n=Number(option.value),title=index.pages[n-1]?.title;if(title)option.textContent=fa(n)+' · '+title;}
 const data={source:index.source,pages:Array(config.pageCount),reference_targets:index.reference_targets||{}};
 loadTranslationPage=async(number,signal)=>{
  if(data.pages[number-1])return;
  try{
   const entry=index.pages[number-1],url=root+entry.file;
   const valid=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),byte=>byte.toString(16).padStart(2,'0')).join('')===entry.sha256;
   let bytes=null;
   try{const cached=await storage?.match(url);if(cached)bytes=await cached.arrayBuffer();}catch(error){console.warn('Translation page cache read failed',error);}
   if(bytes&&!await valid(bytes)){try{await storage?.delete(url);}catch{}bytes=null;}
   if(!bytes){
    const response=await fetch(url,{signal});
    if(!response.ok||response.status!==200)throw Error('translation page unavailable');
    bytes=await response.arrayBuffer();
    if(!await valid(bytes))throw Error('translation page hash mismatch');
    try{await storage?.put(url,new Response(bytes.slice(0),{headers:{'Content-Type':'application/json'}}));}catch(error){console.warn('Translation page cache write failed',error);}
   }
   const record=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
   if(record.schema_version!==1||record.term_id!==config.term||record.session_id!==config.session||record.source_sha256!==config.sourceSha256||record.page?.number!==number||!Array.isArray(record.page.lines)||!Array.isArray(record.page.blocks))throw Error('translation page identity mismatch');
   if(signal.aborted)throw new DOMException('Aborted','AbortError');
   data.pages[number-1]=record.page;
  }catch(error){
   if(error?.name==='AbortError'||signal.aborted)throw error;
   console.warn('Page translation unavailable; using session translation',error);
   const original=await legacy();
   if(signal.aborted)throw new DOMException('Aborted','AbortError');
   data.pages[number-1]=original.pages[number-1];
   configureReferences(original.reference_targets);
  }
 };
 return data;
}
async function loadSources(){
 const paged=config.term==='spring-2026'&&config.pageFiles!==false;
 const pageRoot=`/deep-learning/assets/danna/spring-2026/${config.session}-pages/`;
 const translation=loadTranslationIndex();
 const {url,...options}=documentOptions;
 // The downloaded package already contains every PDF locally. Its reader keeps
 // the original URL/range path and does not duplicate those files in browser storage.
 if(config.pageFiles===false){
  loading=getDocument({...documentOptions,disableFontFace:config.term!=='spring-2026'});
  canonicalLoading=config.term==='spring-2026'?getDocument({...documentOptions,disableFontFace:true}):loading;
  const [document,canonicalDocument,data]=await Promise.all([loading.promise,canonicalLoading.promise,translation]);
  return [document,canonicalDocument,data];
 }
 if(paged){
  const [manifest,data]=await Promise.all([readPdfManifest(pageRoot+'manifest.json?sha='+config.sourceSha256,config.sourceSha256,config.pageCount,loadingController.signal),translation]);
  async function loadPage(number){
   if(!Number.isInteger(number)||number<1||number>config.pageCount)throw Error('invalid page');
   if(!pageLoad||pageLoad.number!==number){
    releasePage();const controller=new AbortController();
    const promise=(async()=>{
     const pageHash=manifest.pages[number-1],fallback=pageHash===null,hash=pageHash||config.sourceSha256,name=String(number).padStart(3,'0')+'.pdf';
     const bytes=await readPdf(fallback?documentOptions.url:pageRoot+name+'?sha='+hash,hash,controller.signal);
     if(controller.signal.aborted||closed)throw Error('page closed');
     const tasks=[getDocument({...options,data:new Uint8Array(bytes.slice(0)),disableFontFace:false}),getDocument({...options,data:new Uint8Array(bytes.slice(0)),disableFontFace:true})];
     try{return {documents:await Promise.all(tasks.map(item=>item.promise)),tasks,pageNumber:fallback?number:1};}
     catch(error){await Promise.all(tasks.map(item=>item.destroy().catch(()=>{})));throw error;}
    })();
    pageLoad={number,controller,promise};
   }
   return pageLoad.promise;
  }
  const document={numPages:config.pageCount,getPage:async number=>{const item=await loadPage(number);return item.documents[0].getPage(item.pageNumber);}};
  const canonicalDocument={getPage:async number=>{const item=await loadPage(number);return item.documents[1].getPage(item.pageNumber);}};
  usesFullPdf=number=>manifest.pages[number-1]===null;
  return [document,canonicalDocument,data];
 }
 const [bytes,data]=await Promise.all([readPdf(documentOptions.url,config.sourceSha256,loadingController.signal),translation]);
 if(closed)throw Error('reader closed');
 loading=getDocument({...options,data:new Uint8Array(bytes.slice(0)),disableFontFace:config.term!=='spring-2026'});
 canonicalLoading=config.term==='spring-2026'?getDocument({...options,data:new Uint8Array(bytes.slice(0)),disableFontFace:true}):loading;
 const [document,canonicalDocument]=await Promise.all([loading.promise,canonicalLoading.promise]);
 return [document,canonicalDocument,data];
}
loadSources().then(([document,canonicalDocument,data])=>{
 if(data.source?.sha256!==config.sourceSha256||document.numPages!==config.pageCount||data.pages?.length!==config.pageCount)throw Error('source/translation identity mismatch');
 pdf=document;canonicalPdf=canonicalDocument;payload=data;configureReferences(data.reference_targets);progress.hidden=true;
 for(const option of picker.options){if(option.value==='sources')continue;const record=data.pages[Number(option.value)-1];if(!record)continue;const heading=record.blocks.find(b=>b.kind==='heading')?.fa||record.blocks.find(b=>b.kind!=='not_visible'&&b.fa)?.fa?.split('\n').find(s=>!/^https?:/.test(s))||'';option.textContent=fa(Number(option.value))+(heading?' · '+heading.slice(0,100):'');}
 if(location.hash==='#sources')showReferences(false);else go(page,false);
}).catch(()=>{progress.hidden=true;setLoading(false);message('بارگیری اسلایدها انجام نشد؛ دوباره تلاش کن.',true);$('[data-retry-load]').hidden=false;});
window.addEventListener('pagehide',event=>{
 stopPlayback();if(event.persisted)return;
 closed=true;loadingController.abort();translationController?.abort();translationSequence++;serial++;clearTimeout(resizeTimer);
 // PDF.js render cancellation settles asynchronously. Destroying its workers
 // first can race the canvas task during rapid navigation or window close.
 const renders=[task,layoutTask].filter(Boolean);
 for(const render of renders)render.cancel();
 Promise.allSettled(renders.map(render=>render.promise)).then(()=>{
  releasePage();
  loading?.destroy().catch(()=>{});
  if(canonicalLoading&&canonicalLoading!==loading)canonicalLoading.destroy().catch(()=>{});
 });
});
window.sourceSlideReader={goToSlide(number){go(number);selectSection('slides');},openTool(raw,section='lab'){const url=new URL(raw,location.href);if(url.origin!==location.origin||!['http:','https:'].includes(url.protocol)||!['lab','explore','questions','knowledge'].includes(section))throw Error('Invalid slide tool');selectSection(section,url.href);},get page(){return page;},get renderedPage(){return renderedPage;},get pageCount(){return config.pageCount;},get sourceSha256(){return config.sourceSha256;},get ready(){return Boolean(pdf&&payload&&(references||renderedPage===page));}};
controls();
syncPanels();
if(location.hash==='#sources')showReferences(false);

// The divider changes available space only; each slide keeps its own scale and content.
{
 const layout=document.querySelector('.reader-layout');
 const divider=document.createElement('div');
 divider.className='reader-divider';
 divider.setAttribute('role','separator');
 divider.setAttribute('aria-orientation','vertical');
 divider.setAttribute('aria-label','تنظیم اندازه دو بخش');
 divider.setAttribute('aria-valuemin','25');
 divider.setAttribute('aria-valuemax','75');
 divider.title='برای تنظیم اندازه بکشید یا از کلیدهای جهت استفاده کنید';
 let fraction=.5,dragging=false;
 try{const saved=Number(localStorage.getItem('danna-reader-split'));if(saved>=.25&&saved<=.75)fraction=saved;}catch{}
 const setFraction=value=>{
  fraction=Math.max(.25,Math.min(.75,value));
  layout.style.setProperty('--reader-split',String(fraction));
  divider.setAttribute('aria-valuenow',String(Math.round(fraction*100)));
  divider.setAttribute('aria-valuetext',`${Math.round(fraction*100)} درصد برای بخش چپ`);
 };
 const sync=()=>{
  const panes=[...layout.children].filter(node=>node!==divider&&!node.hidden);
  const active=!compact()&&!layout.hidden&&panes.length===2;
  document.body.dataset.splitActive=String(active);
  divider.hidden=!active;divider.tabIndex=active?0:-1;
  if(active){layout.insertBefore(divider,panes[1]);divider.setAttribute('aria-controls',panes[0].id||'reader');}
 };
 const save=()=>{try{localStorage.setItem('danna-reader-split',String(fraction));}catch{}};
 divider.addEventListener('pointerdown',event=>{
  if(event.button!==0)return;
  dragging=true;divider.setPointerCapture(event.pointerId);document.body.classList.add('reader-resizing');event.preventDefault();
 });
 divider.addEventListener('pointermove',event=>{
  if(!dragging)return;
  const bounds=layout.getBoundingClientRect();setFraction((event.clientX-bounds.left)/bounds.width);
 });
 const endDrag=()=>{if(!dragging)return;dragging=false;document.body.classList.remove('reader-resizing');save();};
 divider.addEventListener('pointerup',endDrag);divider.addEventListener('pointercancel',endDrag);divider.addEventListener('lostpointercapture',endDrag);
 divider.addEventListener('keydown',event=>{
  const next={ArrowLeft:fraction-.02,ArrowRight:fraction+.02,Home:.25,End:.75}[event.key];
  if(next===undefined)return;event.preventDefault();event.stopPropagation();setFraction(next);save();
 });
 layout.append(divider);setFraction(fraction);sync();
 const observer=new MutationObserver(sync);
 for(const node of [layout,...layout.children])if(node!==divider)observer.observe(node,{attributes:true,attributeFilter:['hidden']});
 matchMedia(compactQuery).addEventListener('change',sync);
}
