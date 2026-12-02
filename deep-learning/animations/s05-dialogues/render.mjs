/** Remote renderer. Requires measured turn timeline and source slide PNGs.
 * Usage: node render.mjs timeline.json slides-dir output-dir site-url
 * slides-dir contains source pages 001.png ... 076.png, rendered from pinned PDF.
 * No narration synthesis, stretching, silent padding or source redraw happens here.
 */
import {createRequire} from 'node:module';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {videoEncodingArgs} from './video-encoding.mjs';
import {showDraftBadge} from './review-status.mjs';
const require=createRequire(new URL('../../browser-tests/package.json',import.meta.url));
const {chromium}=require('playwright');
const [timelinePath,slidesDir,output,site]=process.argv.slice(2);
if(!site||!output)throw Error('Provide timeline, slides directory, output and site URL');
const timeline=JSON.parse(await readFile(timelinePath,'utf8'));
const unreviewed=showDraftBadge(timeline);
if(!(timeline.duration_seconds>90)||timeline.turns.length<10)throw Error('Incomplete measured narration');
const provenance=JSON.parse(await readFile(path.join(slidesDir,'manifest.json'),'utf8'));
if(provenance.source_sha256!==timeline.source.pdf_sha256)throw Error('Source slide identity mismatch');
await mkdir(output,{recursive:true});
const escape=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const browser=await chromium.launch({headless:true,...(process.env.S05_CHROMIUM_EXECUTABLE ? {executablePath:process.env.S05_CHROMIUM_EXECUTABLE} : {})});
let browserClosed=false;
try{
 const page=await browser.newPage({viewport:{width:1280,height:720},deviceScaleFactor:1.5});
 await page.goto(site,{waitUntil:'domcontentloaded'});
 const frames=[];
 const sceneScript=(await readFile(new URL('./scenes.mjs',import.meta.url),'utf8')).replaceAll('export ','');
 for(const turn of timeline.turns){
  const sourceImage=await readFile(path.join(slidesDir,String(turn.source_page).padStart(3,'0')+'.png'));
  const imageHash=createHash('sha256').update(sourceImage).digest('hex');
  if(provenance.page_image_sha256[String(turn.source_page)]!==imageHash)throw Error(`Unverified slide image ${turn.source_page}`);
  const number=turn.number;
  await page.setContent(`<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><style>
@font-face{font-family:VazirmatnSlide;src:url('${site}/deep-learning/assets/vazirmatn-slide.woff2')}*{box-sizing:border-box}body{margin:0;background:#fff;color:#172134;font-family:VazirmatnSlide,Arial,sans-serif}header{height:76px;display:flex;align-items:center;gap:16px;padding:12px 36px;border-bottom:1px solid #dce2eb}header img{width:54px;height:54px;object-fit:contain;filter:brightness(0)}h1{font-size:26px;font-weight:600;margin:0}header p{margin-right:auto;font-size:17px;color:#526075}main{padding:25px 36px;display:grid;grid-template-columns:1.6fr 1fr;gap:28px;direction:ltr}.slide{width:100%;height:365px;object-fit:contain;background:#f6f8fb}.side{direction:rtl;border-right:3px solid #245bdf;padding:4px 20px}.role{font-size:20px;color:#245bdf;margin:0 0 18px}.action{font-size:17px;line-height:1.5;margin:0}.side canvas{width:310px;height:310px;max-width:100%;display:block;margin:0 auto}.side .position{margin:0}.position{font-size:15px;color:#526075;margin-top:22px}.progress{height:4px;background:#e7edf6;margin:8px 36px}.progress span{display:block;background:#245bdf;height:100%;width:${number/timeline.turns.length*100}%}.caption{font-size:23px;line-height:1.7;margin:22px 45px 0;max-height:140px;overflow:hidden}footer{position:absolute;bottom:14px;left:36px;right:36px;display:flex;justify-content:space-between;border-top:1px solid #dce2eb;padding-top:10px;font-size:14px;color:#526075}
.draft-badge{position:absolute;top:8px;left:50%;transform:translateX(-50%);padding:5px 9px;background:#9a3324;color:white;font:600 14px Arial;z-index:10}</style>${unreviewed?'<div class="draft-badge" dir="ltr">DRAFT · TIMING NOT REVIEWED</div>':''}<header><img src="${site}/deep-learning/assets/university-logo.png" alt=""><h1>${escape(timeline.title_fa)}</h1><p>استاد: دکتر نگار مجمع</p></header><main><img class="slide" src="data:image/png;base64,${sourceImage.toString('base64')}" alt=""><section class="side"><p class="role">${escape(turn.speaker)}</p><canvas id="teaching-scene" width="780" height="780"></canvas><p class="position">درس ۵ · صفحه ${turn.source_page}</p></section></main><div class="progress"><span></span></div><p class="caption">${escape(turn.text_fa)}</p><footer><span>ارایه دهنده: حسام شینی</span><span dir="ltr">Danna Gurari · Spring 2026 · CC BY-NC-SA</span></footer><script>${sceneScript}</script></html>`);
  await page.evaluate(()=>document.fonts.ready);
  const headerCheck=await page.evaluate(()=>{
   const logo=document.querySelector('header img'),teacher=document.querySelector('header p');
   const badge=document.querySelector('.draft-badge');
   const intersects=(a,b)=>a.left<b.right&&a.right>b.left&&a.top<b.bottom&&a.bottom>b.top;
   return {logoLoaded:logo.complete&&logo.naturalWidth>0,logoFilter:getComputedStyle(logo).filter,
     overlapsTeacher:badge?intersects(badge.getBoundingClientRect(),teacher.getBoundingClientRect()):false};
  });
  if(!headerCheck.logoLoaded||headerCheck.logoFilter==='none'||headerCheck.overlapsTeacher)
   throw Error(`Invalid film header: ${JSON.stringify(headerCheck)}`);
  const overflow=await page.locator('.caption').evaluate(n=>n.scrollHeight>n.clientHeight+1);
  if(overflow)throw Error(`Narration turn ${number} does not fit; split into visual beats before rendering`);
  const seconds=turn.end_seconds-turn.start_seconds;
  if(!(seconds>0))throw Error(`Invalid measured turn ${number}`);
  for(let beat=0;beat<3;beat++){
   const step=turn.animation_steps?.[beat];
   if(!Number.isInteger(step)||step<0||step>11)throw Error(`Unreviewed animation step for turn ${number}`);
   await page.evaluate(({id,step})=>drawScene(document.querySelector('#teaching-scene'),{id,step}),{id:timeline.id,step});
   const image=path.resolve(output,`${String(number).padStart(3,'0')}-${beat}.png`);
   await page.screenshot({path:image});
   frames.push({image,seconds:seconds/3});
  }
 }
 // Close the browser before the synchronous video encoder starts.
 await browser.close();
 browserClosed=true;
 const concat=path.resolve(output,'frames.txt');
 const quote=p=>p.replaceAll("'","'\\''");
 await writeFile(concat,frames.map(f=>`file '${quote(f.image)}'\nduration ${f.seconds.toFixed(6)}`).join('\n')+`\nfile '${quote(frames.at(-1).image)}'\n`);
 let audio=timeline.audio_path;
 if(!audio){
  const audioList=path.resolve(output,'audio.txt');
  await writeFile(audioList,timeline.turns.map(t=>`file '${quote(t.audio_path)}'`).join('\n'));
  audio=path.resolve(output,'narration.wav');
  execFileSync('ffmpeg',['-y','-hide_banner','-loglevel','error','-f','concat','-safe','0','-i',audioList,'-c:a','pcm_s16le',audio]);
 }
 const video=path.resolve(output,timeline.id+'.mp4');
 execFileSync('ffmpeg',videoEncodingArgs(concat,audio,video,timeline.duration_seconds));
 console.log(JSON.stringify({video,measuredNarrationSeconds:timeline.duration_seconds,status:'rendered_draft_needs_visual_and_audio_review'}));
}finally{if(!browserClosed)await browser.close()}
