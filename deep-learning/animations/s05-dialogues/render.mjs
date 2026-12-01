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
const require=createRequire(new URL('../../browser-tests/package.json',import.meta.url));
const {chromium}=require('playwright');
const [timelinePath,slidesDir,output,site]=process.argv.slice(2);
if(!site||!output)throw Error('Provide timeline, slides directory, output and site URL');
const timeline=JSON.parse(await readFile(timelinePath,'utf8'));
if(!(timeline.duration_seconds>90)||timeline.turns.length<10)throw Error('Incomplete measured narration');
const provenance=JSON.parse(await readFile(path.join(slidesDir,'manifest.json'),'utf8'));
if(provenance.source_sha256!==timeline.source.pdf_sha256)throw Error('Source slide identity mismatch');
await mkdir(output,{recursive:true});
const escape=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const browser=await chromium.launch({headless:true});
try{
 const page=await browser.newPage({viewport:{width:1280,height:720},deviceScaleFactor:1.5});
 await page.goto(site,{waitUntil:'domcontentloaded'});
 const segments=[];
 for(const turn of timeline.turns){
  const sourceImage=await readFile(path.join(slidesDir,String(turn.source_page).padStart(3,'0')+'.png'));
  const imageHash=createHash('sha256').update(sourceImage).digest('hex');
  if(provenance.page_image_sha256[String(turn.source_page)]!==imageHash)throw Error(`Unverified slide image ${turn.source_page}`);
  const number=turn.number;
  await page.setContent(`<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8"><style>
@font-face{font-family:VazirmatnSlide;src:url('${site}/deep-learning/assets/vazirmatn-slide.woff2')}*{box-sizing:border-box}body{margin:0;background:#fff;color:#172134;font-family:VazirmatnSlide,Arial,sans-serif}header{height:76px;display:flex;align-items:center;gap:16px;padding:12px 36px;border-bottom:1px solid #dce2eb}header img{width:48px;height:48px;object-fit:contain}h1{font-size:26px;font-weight:600;margin:0}header p{margin-right:auto;font-size:17px;color:#526075}main{padding:25px 36px;display:grid;grid-template-columns:1.6fr 1fr;gap:28px;direction:ltr}.slide{width:100%;height:365px;object-fit:contain;background:#f6f8fb}.side{direction:rtl;border-right:3px solid #245bdf;padding:4px 20px}.role{font-size:20px;color:#245bdf;margin:0 0 18px}.action{font-size:24px;line-height:1.75;margin:0}.position{font-size:15px;color:#526075;margin-top:22px}.progress{height:4px;background:#e7edf6;margin:8px 36px}.progress span{display:block;background:#245bdf;height:100%;width:${number/timeline.turns.length*100}%}.caption{font-size:23px;line-height:1.7;margin:22px 45px 0;max-height:140px;overflow:hidden}footer{position:absolute;bottom:14px;left:36px;right:36px;display:flex;justify-content:space-between;border-top:1px solid #dce2eb;padding-top:10px;font-size:14px;color:#526075}
</style><header><img src="${site}/deep-learning/assets/university-logo.png" alt=""><h1>${escape(timeline.title_fa)}</h1><p>استاد: دکتر نگار مجمع</p></header><main><img class="slide" src="data:image/png;base64,${sourceImage.toString('base64')}" alt=""><section class="side"><p class="role">${escape(turn.speaker)}</p><p class="action">${escape(turn.visual_action_fa)}</p><p class="position">درس ۵ · صفحه ${turn.source_page}</p></section></main><div class="progress"><span></span></div><p class="caption">${escape(turn.text_fa)}</p><footer><span>ارایه دهنده: حسام شینی</span><span dir="ltr">Danna Gurari · Spring 2026 · CC BY-NC-SA</span></footer></html>`);
  await page.evaluate(()=>document.fonts.ready);
  const overflow=await page.locator('.caption').evaluate(n=>n.scrollHeight>n.clientHeight+1);
  if(overflow)throw Error(`Narration turn ${number} does not fit; split into visual beats before rendering`);
  const image=path.resolve(output,`${String(number).padStart(3,'0')}.png`);
  await page.screenshot({path:image});
  const segment=path.resolve(output,`${String(number).padStart(3,'0')}.mp4`);
  execFileSync('ffmpeg',['-y','-hide_banner','-loglevel','error','-loop','1','-i',image,'-i',turn.audio_path,'-c:v','libx264','-preset','fast','-tune','stillimage','-r','12','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-shortest',segment]);
  segments.push(segment);
 }
 const concat=path.resolve(output,'concat.txt');
 await writeFile(concat,segments.map(p=>`file '${p.replaceAll("'","'\\''")}'`).join('\n'));
 const video=path.resolve(output,timeline.id+'.mp4');
 execFileSync('ffmpeg',['-y','-hide_banner','-loglevel','error','-f','concat','-safe','0','-i',concat,'-c','copy','-movflags','+faststart',video]);
 console.log(JSON.stringify({video,measuredNarrationSeconds:timeline.duration_seconds,status:'rendered_draft_needs_visual_and_audio_review'}));
}finally{await browser.close()}
