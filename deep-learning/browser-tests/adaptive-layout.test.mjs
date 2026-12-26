import {test} from 'node:test';
import assert from 'node:assert/strict';
import {adaptiveSourcePlan} from '../assets/slide-content.js';

const record={
 lines:['Outline','• First','• Second'],
 blocks:[{kind:'text',source_lines:[0,1,2],fa:'مرور\n• اول\n• دوم'}],
 source_layout:{width:960,height:540,images:[],graphics:[],
 lines:[0,1,2].map(index=>({index,font_size:index?24:44,color:'#ffffff',
 rect:[.08,.1+index*.3,.45,.18+index*.3]}))}
};

test('separated rows retain their source anchors and text',()=>{
 const plan=adaptiveSourcePlan(record);
 assert.equal(plan.reason,null);
 assert.deepEqual(plan.regions.map(r=>r.block.fa),record.blocks[0].fa.split('\n'));
 assert.deepEqual(plan.regions.map(r=>r.lines[0].index),[0,1,2]);
});

test('merged translation preserves both source bullets and displays the translation once',()=>{
 const copy=structuredClone(record);
 copy.blocks[0].fa='مرور\n• اول و دوم';
 const plan=adaptiveSourcePlan(copy);
 assert.deepEqual(plan.regions.flatMap(r=>r.block.source_lines),[0]);
 assert.deepEqual(plan.deferred.map(b=>b.fa),['• اول و دوم']);
});

test('reordered geometry does not silently associate translations with wrong source lines',()=>{
 const copy=structuredClone(record);
 copy.source_layout.lines[1].rect=[.08,.72,.45,.78];
 copy.source_layout.lines[2].rect=[.08,.42,.45,.48];
 const plan=adaptiveSourcePlan(copy);
 assert.ok(plan.reason||plan.deferred?.length,
  'ambiguous reading order must not become a complete layout');
});

import {execFileSync} from 'node:child_process';
import {readFileSync,existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

test('spring 2026 plans use the current checkout and retain every Persian block',()=>{
 const root=fileURLToPath(new URL('../../',import.meta.url));
 const git=(...args)=>execFileSync('git',args,{cwd:root,encoding:'utf8',maxBuffer:8000000});
 const files=git('ls-tree','--name-only','HEAD:deep-learning/content/source-layout/spring-2026').trim().split('\n').filter(f=>f.endsWith('.json'));
 const totals={direct:0,partial:0,unresolved:0};
 const missing=[];
 for(const file of files){
  const [layout,translated,source]=['source-layout','translations','source-slides'].map(folder=>{
   const name='deep-learning/content/'+folder+'/spring-2026/'+file;
   return JSON.parse(existsSync(root+name)?readFileSync(root+name,'utf8'):git('show','HEAD:'+name));
  });
  assert.equal(layout.source_sha256,source.source.sha256);
  assert.equal(translated.source_sha256,layout.source_sha256);
  assert.equal(translated.pages.length,layout.pages.length);
  for(const [i,page] of translated.pages.entries()){
   const location=file+'#'+page.number;
   const geometry=layout.pages[i];
   assert.equal(page.source_text_sha256,geometry.source_text_sha256,location);
   assert.equal(page.source_text_sha256,source.pages[i].source_text_sha256,location);
   const plan=adaptiveSourcePlan({...page,source_layout:geometry,lines:source.pages[i].lines},
    {term:'spring-2026',session:file.slice(0,-5),sourceSha256:layout.source_sha256});
   if(plan.reason){totals.unresolved++;missing.push(location);continue;}
   if(plan.deferred?.length)totals.partial++;else totals.direct++;
   assert.equal(page.number,i+1,location);
   if(!plan.regions.length&&page.image_text?.some(label=>/[آ-ی]/.test(label.fa))){
    assert.ok(plan.replacementFigure||plan.imageTranslations?.some(label=>/[آ-ی]/.test(label.text)),location+' no Persian on stage');
    for(const {rect:[l,t,r,b],text} of plan.imageTranslations||[]){
     assert.ok(l>=0&&l<r&&r<=1&&t>=0&&t<b&&b<=1,location+' invalid image caption');
     assert.ok(text.trim(),location+' empty image caption');
    }
   }
   if(page.number===translated.pages.length && page.image_text?.[0]?.en==='The End'){
    assert.equal(plan.imageTranslations.length,1,location);
    assert.equal(plan.imageTranslations[0].text,'پایان',location);
   }
   if(file==='s18.json'&&[34,36,38].includes(page.number)){
    assert.equal(plan.regions.filter(r=>r.block.fa==='+').length,2,location);
    const active=plan.regions.find(r=>r.block.fa===['فرایند مارکوف','فرایند پاداش مارکوف','عمل‌ها'][[34,36,38].indexOf(page.number)]);
    const [left,top,right,bottom]=geometry.graphics[0].rect;
    assert.ok(active.slot[0]>=left&&active.slot[1]>=top&&active.slot[2]<=right&&active.slot[3]<=bottom,location);
   }
   if(location==='s13.json#20'){
    const output=plan.regions.find(r=>r.block.fa.startsWith('خروجی:'));
    assert.ok(output,location);
    assert.ok(output.rect[2]<.4,location+' must remain to the left of the output vectors');
    assert.ok(!plan.regions.some(r=>r.block.fa.includes('مجموع وزن‌دار')),location+' text behind a figure');
    assert.deepEqual(plan.imageTranslations.map(item=>item.text),['ورودی ۱','ورودی ۲','ورودی ۳']);
   }
   if(file==='s31.json'&&[8,9].includes(page.number)){
    const instruction=plan.regions.find(r=>r.block.fa.startsWith('برای مثال، تنظیم با دستور'));
    assert.ok(instruction.slot[3]>.73&&instruction.slot[3]<.75,location);
   }
   if(file==='s14.json'&&page.image_text?.[0]?.en.startsWith('Pincer Grasp;')){
    const image=geometry.images.find(i=>i.width===492&&i.height===180);
    assert.equal(plan.imageTranslations.length,5,location);
    for(const {rect:[x,y,r,b]} of plan.imageTranslations){
     assert.ok(x>=image.rect[0]&&y>=image.rect[1]&&r<=image.rect[2]&&b<=image.rect[3],location);
    }
   }
   if(location==='s26.json#28'){
    const labels=plan.regions.filter(r=>r.block.fa.includes('بردگی'));
    assert.equal(labels.length,1);
    assert.deepEqual(labels[0].block.source_lines,[2,3,10,11]);
    assert.equal(labels[0].color,'#ffffff');
   }
   for(const region of plan.regions){
    const overlap=(a,b)=>Math.max(0,Math.min(a[2],b[2])-Math.max(a[0],b[0]))*
     Math.max(0,Math.min(a[3],b[3])-Math.max(a[1],b[1]));
    for(const {rect} of geometry.images){
     if(overlap(region.rect,rect)===0)assert.ok(overlap(region.slot,rect)<.00001,location+' caption crossed into image');
    }
    assert.ok(region.slot.every(Number.isFinite),location);
    assert.ok(region.slot[2]>region.slot[0]&&region.slot[3]>region.slot[1],location);
   }
   for(const block of plan.adaptiveBlocks||page.blocks){
    if(block.kind==='not_visible'||!/[آ-ی]/.test(block.fa)||plan.deferred?.includes(block))continue;
    assert.ok(plan.regions.some(r=>r.block.source_lines.some(n=>block.source_lines.includes(n)))||
     plan.tables.some(t=>t.source_lines?.some(n=>block.source_lines.includes(n)))||
     plan.nativeMath.includes(block),location+' missing '+block.source_lines);
   }
  }
 }
 assert.deepEqual(totals,{direct:1303,partial:0,unresolved:0},missing.join(', '));
 console.log(totals,missing);
});
