// Run against a local course build. Outcomes are technical, not translation approvals.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {parseArgs} = require('node:util');
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');

function options() {
  const {values:v}=parseArgs({options:Object.fromEntries(
    ['url','inventory','out','width','height','from','to','channel','only','save'].map(k=>[k,{type:'string'}]))});
  if(!v.inventory||!v.out||!v.url)throw Error('Required: --url http://127.0.0.1:8000 --inventory pages.jsonl --out fresh-directory');
  const url=new URL(v.url);
  if(!['localhost','127.0.0.1','[::1]'].includes(url.hostname))throw Error('Use a local build');
  const catalog=fs.readFileSync(v.inventory,'utf8').trim().split('\n').map(s=>JSON.parse(s));
  let previous;
  const rows=catalog.map((r,i)=>{
    if(!/^s\d\d$/.test(r.session)||!Number.isInteger(r.page)||r.term!=='spring-2026'||
      r.page!==(previous?.session===r.session?previous.page+1:1)||
      (previous&&previous.session>r.session))throw Error('Invalid order at '+(i+1));
    previous=r;
    return {id:i+1,lesson:r.session,page:r.page,source:r.source_pdf_sha256,
      text:r.source_page_text_sha256,pdf:r.artifact_page_pdf_sha256,policy:r.page_pdf_policy};
  });
  if(rows.length!==1303||new Set(rows.map(r=>r.lesson)).size!==21)throw Error('Incomplete inventory');
  const only=v.only?.split(',').map(Number);
  const selected=rows.filter(r=>r.id>=Number(v.from||1)&&r.id<=Number(v.to||rows.length)&&(!only||only.includes(r.id)));
  if(!selected.length||only?.some(id=>!selected.some(r=>r.id===id)))throw Error('Invalid selection');
  return {rows:selected,base:url.origin,out:path.resolve(v.out),channel:v.channel,save:v.save||'failed',
    viewport:{width:Number(v.width||1920),height:Number(v.height||1080)}};
}

// Use a second document opened from the whole, hash-checked PDF. This catches
// a corrupt page split even if both visible panes used the same corrupt page.
async function setupReference(sha) {
  const config=JSON.parse(document.querySelector('#source-reader-config').textContent);
  if(config.sourceSha256!==sha||config.pageFiles===false)throw Error('Wrong reader or full-only build');
  const data=await (await fetch(config.pdfUrl,{cache:'no-store'})).arrayBuffer();
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),v=>v.toString(16).padStart(2,'0')).join('');
  if(sha!==digest)throw Error('Wrong reference PDF');
  const base='/deep-learning/assets/vendor/pdfjs/';
  const {getDocument,GlobalWorkerOptions}=await import(base+'pdf.min.mjs');
  GlobalWorkerOptions.workerSrc=base+'pdf.worker.min.mjs';
  window.qaSource=await getDocument({data,disableFontFace:true,cMapUrl:base+'cmaps/',cMapPacked:true,
    wasmUrl:base+'wasm/',standardFontDataUrl:base+'standard_fonts/',isEvalSupported:false,enableXfa:false}).promise;
}

async function inspect({row,record}) {
  const panel=document.querySelector('#persian-page'),stage=panel.querySelector('.reader-slide-stage');
  if(!stage||!panel.dataset.layout?.startsWith('source-canvas'))throw Error('Fallback '+panel.dataset.layout);
  const errors=[],review=[],nodes=[...stage.querySelectorAll('.reader-slide-text')];
  const ref=document.querySelector('#source-canvas'),canvas=stage.querySelector('.reader-slide-background');
  if(!ref.width||!canvas.width||!nodes.length)throw Error('Empty canvas or text');
  await document.fonts.ready;
  for(const image of panel.querySelectorAll('img')){
    try{await image.decode();}catch{errors.push(['asset',image.getAttribute('src')]);continue;}
    if(!image.naturalWidth||!image.naturalHeight)errors.push(['asset',image.getAttribute('src')]);
  }
  const box=stage.getBoundingClientRect(),original=ref.getBoundingClientRect();
  if(!document.fonts.check('20px VazirmatnSlide','فارسی')||![...document.fonts].some(f=>f.family.includes('VazirmatnSlide')&&f.status==='loaded'))errors.push('font');
  if(!box.width||!original.width||Math.abs(box.width/box.height-original.width/original.height)>.01)errors.push('aspect');
  if(stage.dataset.figureError||panel.querySelector('.reader-deferred-text'))errors.push('deferred');
  const rect=b=>[b.left,b.top,b.right,b.bottom].map(Math.round);
  const text=nodes.map((node,index)=>{
    const r=node.getBoundingClientRect(),css=getComputedStyle(node);
    const range=document.createRange();range.selectNodeContents(node);
    const ink=[...range.getClientRects()].filter(x=>x.width>2&&x.height>2).map(rect);
    if(!node.checkVisibility({opacityProperty:true,visibilityProperty:true})||!r.width||!r.height||
       node.scrollHeight>node.clientHeight+2||node.scrollWidth>node.clientWidth+2||
       r.left<box.left-1||r.right>box.right+1||r.top<box.top-1||r.bottom>box.bottom+1)
      errors.push(['bounds',index,rect(r)]);
    const size=Math.round(parseFloat(css.fontSize)*100)/100;
    if(/[آ-ی]/.test(node.innerText)&&!css.fontFamily.includes('VazirmatnSlide'))review.push(['family',index]);
    if(css.direction!=='rtl'&&/^[آ-ی]/.test(node.innerText))review.push(['direction',index]);
    return {rect:rect(r),ink,lines:node.dataset.sourceLines,anchor:node.dataset.figureAnchor,
      label:node.matches('.reader-image-translation'),size,color:css.color,body:node.textContent};
  });
  for(const [i,t] of text.entries())for(let j=0;j<i;j++){
    if(t.ink.some(a=>text[j].ink.some(b=>Math.min(a[2],b[2])-Math.max(a[0],b[0])>4&&
       Math.min(a[3],b[3])-Math.max(a[1],b[1])>4)))errors.push(['overlap',i,j,t.rect,text[j].rect]);
  }
  const page=await window.qaSource.getPage(row.page);
  const viewport=page.getViewport({scale:original.width/page.getViewport({scale:1}).width});
  const buffer=document.createElement('canvas');buffer.width=ref.width;buffer.height=ref.height;
  const ctx=buffer.getContext('2d');
  const ratio=ref.width/original.width;
  await page.render({canvasContext:ctx,viewport,transform:ratio===1?null:[ratio,0,0,ratio,0,0],background:'#fff'}).promise;
  const pixels=()=>ctx.getImageData(0,0,buffer.width,buffer.height).data;
  const full=pixels(),split=ref.getContext('2d').getImageData(0,0,ref.width,ref.height).data;
  let changed=0,loc=null;
  for(let n=0;n<full.length;n+=4)if(Math.max(Math.abs(full[n]-split[n]),Math.abs(full[n+1]-split[n+1]),Math.abs(full[n+2]-split[n+2]))>8){
    changed++;loc??=[(n/4)%ref.width,Math.floor(n/4/ref.width)];
  }
  if(changed)errors.push(['reference',changed,loc]);
  page.cleanup();
  const letters=record.image_text.filter(i=>/[آ-ی]/.test(i.fa));
  const skips=JSON.parse(stage.dataset.figureSkips||'{}');
  const labels=text.filter(n=>n.label);
  const anchors=labels.filter(t=>t.anchor).map(t=>t.anchor);
  const words=value=>value.normalize('NFKC').replace(/[\u064b-\u065f\u200c\u200d]/gu,'')
    .replace(/[أإ]/gu,'ا').replace(/ؤ/gu,'و').replace(/ئ/gu,'ی').replace(/ة/gu,'ه')
    .replace(/[^آ-ی]+/gu,' ').trim().split(' ').filter(word=>word.length>=3);
  const rendered=words(text.map(t=>t.body).join(' ')).join('');
  const absent=items=>[...new Set(items.flatMap(item=>words(item.fa)).filter(w=>!rendered.includes(w)))];
  const body=absent(record.blocks.filter(t=>!['not_visible','literal','reference','math'].includes(t.kind)));
  const image=absent(letters);
  if(body.length)review.push(['word',body.slice(0,12)]);
  if(labels.length&&image.length)review.push(['image-word',image.slice(0,12)]);
  if(letters.length&&!labels.length&&!stage.querySelector('img'))review.push(['picture',letters.length]);
  if(Object.keys(skips).length)review.push(['skipped',skips]);
  const clip={x:Math.floor(Math.min(box.left,original.left)),y:Math.floor(Math.min(box.top,original.top)),
    width:0,height:0};
  clip.width=Math.ceil(Math.max(box.right,original.right))-clip.x;
  clip.height=Math.ceil(Math.max(box.bottom,original.bottom))-clip.y;
  const sourceRects=record.source_layout.lines.map(line=>line.rect);
  for(const t of text){
    if(!t.label&&t.size<10)review.push(['small',t.rect]);
  }
  const replacement=[...stage.querySelectorAll('img,canvas[data-source-crop]')].map(el=>rect(el.getBoundingClientRect()));
  const painted=[...nodes].flatMap(n=>[n,...n.querySelectorAll('.reader-emphasis')]).map(n=>getComputedStyle(n).color);
  const colors=new Set(record.source_layout.lines.flatMap(l=>[l.color,...(l.accents||[]).map(a=>a.color)]).filter(Boolean));
  const accents=[...colors].map(c=>c.slice(1).match(/../g).map(v=>parseInt(v,16)))
    .filter(a=>Math.max(...a)-Math.min(...a)>30&&!painted.includes('rgb('+a.join(', ')+')'));
  return {errors,review,text,clip,sourceRects,replacement,accents,fa:rect(box),en:rect(original),
    mode:panel.dataset.layout,labels:labels.length,anchors,skips,figureItems:letters.length};
}

// Compare pixels from the composited screenshot, including CSS, clipping and overlays.
// Ignore translated text only within measured line and caption boxes.
async function pixels({image,scan,savePair}) {
  const png=await createImageBitmap(await (await fetch('data:image/png;base64,'+image)).blob());
  const w=scan.en[2]-scan.en[0],h=scan.en[3]-scan.en[1],c=document.createElement('canvas');
  c.width=w;c.height=h;
  const ctx=c.getContext('2d',{willReadFrequently:true});
  function read([l,t,r,b]){
    ctx.drawImage(png,l-scan.clip.x,t-scan.clip.y,r-l,b-t,0,0,w,h);
    return ctx.getImageData(0,0,w,h).data;
  }
  const a=read(scan.en),b=read(scan.fa);
  let pair;
  if(savePair){
    const sheet=document.createElement('canvas');sheet.width=png.width;sheet.height=png.height;
    sheet.getContext('2d').drawImage(png,0,0);
    pair=sheet.toDataURL('image/jpeg',.83).split(',')[1];
  }
  png.close();
  const mask=new Uint8Array(w*h);
  function cover(l,t,r,b){
    for(let y=Math.max(0,Math.floor(t)-3);y<Math.min(h,b+3);y++)
      mask.fill(1,y*w+Math.max(0,Math.floor(l)-3),y*w+Math.min(w,Math.ceil(r)+3));
  }
  for(const [l,t,r,b]of scan.sourceRects)cover(l*w,t*h,r*w,b*h);
  const [x0,y0]=scan.fa;
  for(const [l,t,r,b]of [...scan.replacement,...scan.text.flatMap(t=>t.label?[t.rect]:t.ink)])cover(l-x0,t-y0,r-x0,b-y0);
  let checked=0,diff=0,where=null;
  const range=[255,0,255,0];
  const near=(i,j)=>Math.abs(a[i]-b[j])<36&&Math.abs(a[i+1]-b[j+1])<36&&Math.abs(a[i+2]-b[j+2])<36;
  for(let y=2;y<h-2;y++)for(let x=2;x<w-2;x++){
    const p=y*w+x,i=p*4;
    range[0]=Math.min(range[0],a[i]);range[1]=Math.max(range[1],a[i]);
    range[2]=Math.min(range[2],b[i]);range[3]=Math.max(range[3],b[i]);
    if(mask[p])continue;
    checked++;
    if(near(i,i))continue;
    let match=false;
    for(let dy=-2;dy<=2&&!match;dy++)for(let dx=-2;dx<=2;dx++)if(near(i,i+4*(dy*w+dx))){match=true;break;}
    if(!match){diff++;where??=[x,y];}
  }
  const missing=[];
  for(const rgb of scan.accents){
    let en=0,fa=0;
    const matches=(d,i)=>Math.abs(d[i]-rgb[0])<50&&Math.abs(d[i+1]-rgb[1])<50&&Math.abs(d[i+2]-rgb[2])<50;
    for(let i=0;i<a.length;i+=4){if(matches(a,i))en++;if(matches(b,i))fa++;}
    if(en&&!fa)missing.push(rgb);
  }
  return {pair,checked,diff,where,missing,blank:range[1]-range[0]<8||range[3]-range[2]<8};
}

async function audit() {
  const opt=options(),{chromium}=require('playwright');
  fs.mkdirSync(opt.out,{recursive:true});
  const log=path.join(opt.out,'pages.jsonl');
  fs.writeFileSync(log,'',{flag:'wx'});
  const browser=await chromium.launch({channel:opt.channel,args:['--disable-accelerated-2d-canvas','--disk-cache-size=1','--disable-gpu-shader-disk-cache']});
  const files=['source-reader.js','slide-content.js','source-reader.css'];
  async function assets(){
    const list={};
    for(const name of files){
      const response=await fetch(opt.base+'/deep-learning/assets/'+name);
      if(!response.ok)throw Error('Missing '+name);
      list[name]=hash(Buffer.from(await response.arrayBuffer()));
    }
    return list;
  }
  const versions=await assets().catch(async e=>{await browser.close();throw e});
  const summary={assets:versions,browser:browser.version(),viewport:opt.viewport,rendered:0,failed:0,review:0,
    matchedPdf:0,labels:0,anchored:0,started:new Date().toISOString(),fullCourse:opt.rows.length===1303};
  let p,current,manifest,seen;
  try{
    for(const row of opt.rows){
      const start=Date.now(),cold=current!==row.lesson;
      let result={...row,errors:[],review:[]};
      try{
        if(current!==row.lesson){
          if(p)await p.close();
          p=await browser.newPage({viewport:opt.viewport,deviceScaleFactor:1});
          seen=new Set();
          p.on('response',r=>{if(r.ok())seen.add(new URL(r.url()).pathname)});
          await p.goto(opt.base+'/deep-learning/terms/spring-2026/'+row.lesson+'/slides/#page='+row.page);
          await p.evaluate(setupReference,row.source);
          const root=opt.base+'/deep-learning/source-pages/spring-2026/'+row.lesson+'/';
          manifest=await (await fetch(root+'manifest.json')).json();
          if(manifest.source.sha256!==row.source)throw Error('Unexpected page manifest');
          current=row.lesson;
        }else await p.evaluate(n=>window.sourceSlideReader.goToSlide(n),row.page);
        const entry=manifest.pages[row.page-1];
        const filename='/deep-learning/source-pages/spring-2026/'+current+'/'+entry.file;
        const bytes=Buffer.from(await (await fetch(opt.base+filename)).arrayBuffer());
        if(hash(bytes)!==entry.sha256)throw Error('Stale page JSON');
        const record=JSON.parse(bytes).page;
        if(record.source_text_sha256!==row.text||record.number!==row.page)throw Error('Page identity');
        await p.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n&&
          document.querySelector('#persian-page')?.dataset.page===String(n),row.page,{timeout:10000,polling:25});
        const loadedMs=Date.now()-start;
        const scan=await p.evaluate(inspect,{row,record});
        if(!seen.has(filename))scan.errors.push('page-data-fallback');
        if(row.policy==='individual_pdf'&&!row.pdf)scan.errors.push('missing-pdf-hash');
        if(row.policy==='individual_pdf'&&!seen.has('/deep-learning/assets/danna/spring-2026/'+current+'-pages/'+String(row.page).padStart(3,'0')+'.pdf'))scan.errors.push('page-pdf-fallback');
        const image=await p.screenshot({clip:scan.clip,type:'png',animations:'disabled',timeout:7000});
        const {pair,...metrics}=await p.evaluate(pixels,{image:image.toString('base64'),scan,savePair:opt.save==='pairs'});
        if(pair)fs.writeFileSync(path.join(opt.out,row.id+'.jpg'),Buffer.from(pair,'base64'));
        if(metrics.blank)scan.errors.push('blank');
        if(metrics.diff>Math.max(30,metrics.checked*.003))scan.review.push(['figure-diff',metrics.where,metrics.diff]);
        if(metrics.missing.length)scan.review.push(['color',metrics.missing]);
        const {text,clip,sourceRects,replacement,accents,...report}=scan;
        const references=text.filter(t=>t.label).map(t=>[t.anchor,t.rect,t.size,t.body]);
        result={...result,...report,metrics,loadedMs,cache:cold?'new-context':'in-session',
          references,preview:pair?hash(Buffer.from(pair,'base64')):null,pageHash:entry.sha256,png:hash(image),textHash:hash(JSON.stringify(text)),nodes:text.length,
          smallest:Math.min(...text.map(t=>t.size))};
        if(opt.save==='all'||(opt.save!=='none'&&scan.errors.length)){
          fs.writeFileSync(path.join(opt.out,row.id+'.png'),image);
          fs.writeFileSync(path.join(opt.out,row.id+'.json'),JSON.stringify(scan,null,2));
        }
        summary.rendered++;
        if(!scan.errors.some(e=>e[0]==='reference'))summary.matchedPdf++;
        summary.labels+=scan.labels;summary.anchored+=Number(scan.anchors.length>0);
      }catch(e){result.errors.push(e.message.slice(0,240));current=null;}
      if(result.errors.length)summary.failed++;
      if(result.review.length)summary.review++;
      fs.appendFileSync(log,JSON.stringify(result)+'\n');
      if(result.errors.length||row.id%25===0||row.page===1)console.log(row.id,row.lesson,row.page,result.errors,Date.now()-start);
    }
  }finally{
    if(p&&!p.isClosed())await p.close();
    await browser.close();
  }
  if(JSON.stringify(await assets())!==JSON.stringify(versions))throw Error('Assets changed during scan');
  summary.finished=new Date().toISOString();
  summary.status=summary.failed?'failed':summary.review?'review':summary.fullCourse?'technical-pass':'subset-pass';
  fs.writeFileSync(path.join(opt.out,'summary.json'),JSON.stringify(summary,null,2)+'\n');
  console.log(summary);
  process.exitCode=summary.failed?1:summary.review?2:0;
}
module.exports={audit,pixels,inspect,setupReference};
if(require.main===module)audit().catch(e=>{console.error(e);process.exitCode=1});
