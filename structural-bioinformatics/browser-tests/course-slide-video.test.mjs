// Run node --test course-slide-video.test.mjs against a locally served checkout.
import { execFileSync } from 'node:child_process';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright';

test('all topics draw moving visual examples and downloaded clips play independently', async () => {
  const browser = await chromium.launch({channel:process.env.PLAYWRIGHT_CHANNEL || undefined});
  try {
    const page = await browser.newPage({acceptDownloads:true});
    const base = process.env.RESEARCH_BASE_URL || 'http://127.0.0.1:8000';
    await page.goto(base + '/structural-bioinformatics/assets/course-slides.html?topic=1');
    await page.locator('#slide-select:enabled').waitFor();
    const pagination = await page.evaluate(async () => {
      const {slidePages} = await import('./course-video-pages.js');
      const source = document.createElement('section');
      const code = source.appendChild(document.createElement('pre'));
      const lines=Array.from({length:35},(_,i)=>i===5 ? '' : '    step_'+i+'()');
      code.textContent=lines.join('\n');
      const pages=slidePages(source,document.createElement('canvas').getContext('2d'),'');
      return [pages.at(-1).rows.at(-1),pages.flatMap(p=>p.rows).join('\n')===code.textContent];
    });
    assert.deepEqual(pagination,['    step_34()',true]);
    const topics = await page.evaluate(async () => {
      const {drawExample} = await import('./course-video-scenes.js');
      const canvas = document.createElement('canvas');
      canvas.width=720; canvas.height=200;
      const c=canvas.getContext('2d');
      return Array.from({length:30},(_,i)=>{
        const frame=p=>{
          c.clearRect(0,0,720,200);
          const {title}=drawExample(c,i+1,p);
          return [title,canvas.toDataURL()];
        };
        const [title,start]=frame(0);
        return [title,start!==frame(.83)[1]];
      });
    });
    assert.equal(new Set(topics.map(([title])=>title)).size,30);
    assert.deepEqual(topics.filter(([,moves])=>!moves),[]);
    await page.getByText('فیلم با گفتار فارسی و دانلود WebM',{exact:true}).click();
    const record=page.getByRole('button',{name:'ساخت فیلم این اسلاید'});
    await record.click();
    await page.locator('#next-slide').click();
    await record.click();
    const save=page.getByRole('link',{name:'دانلود فیلم WebM'});
    await save.waitFor({timeout:90000});
    const pending=page.waitForEvent('download');
    await save.click();
    const file=await pending;
    assert.equal(file.suggestedFilename(),'topic-1-slide-2.webm');
    const bytes=await readFile(await file.path());
    assert.equal(bytes.subarray(0,4).toString('hex'),'1a45dfa3');
    const captions=page.getByRole('link',{name:'دانلود زیرنویس فارسی'});
    const pendingCaptions=page.waitForEvent('download');
    await captions.click();
    const captionFile=await pendingCaptions;
    assert.equal(captionFile.suggestedFilename(),'topic-1-slide-2.fa.vtt');
    const [header,provenance,...cues]=(await readFile(await captionFile.path(),'utf8')).trim().split('\n\n');
    assert.equal(header,'WEBVTT');
    assert.equal(provenance,'NOTE espeak-ng@1.0.2 voice=fa speed=155 topic=1 slide=2');
    const texts=await page.evaluate(async()=>{
      const {slidePages}=await import('./course-video-pages.js');
      const {captionFor}=await import('./course-voice.js');
      const slide=document.querySelector('#lesson-slide > :not([hidden])');
      return slidePages(slide,document.createElement('canvas').getContext('2d'),'').map(captionFor);
    });
    assert.deepEqual(cues.map(cue=>cue.split('\n')[1]),texts);
    const path=await file.path();
    const probe=JSON.parse(execFileSync('ffprobe',['-v','error','-show_streams','-of','json',path]));
    assert.equal(probe.streams.find(stream=>stream.codec_type==='audio')?.codec_name,'opus');
    const pcm=execFileSync('ffmpeg',['-v','error','-i',path,'-map','0:a','-f','s16le','-ac','1','-ar','8000','-'],{maxBuffer:16*1024*1024});
    let energy=0;
    for(let offset=0;offset<pcm.length;offset+=2) energy+=(pcm.readInt16LE(offset)/32768)**2;
    assert.ok(Math.sqrt(energy/(pcm.length/2))>.005);
    let lastEnd=0;
    const seconds=stamp=>stamp.split(':').reduce((sum,value)=>60*sum+Number(value),0);
    for (const cue of cues) {
      const [start,end]=cue.split('\n')[0].split(' --> ').map(seconds);
      assert.ok(start>=lastEnd && end>start && end<=pcm.length/16000+.1);
      const samples=pcm.subarray(Math.round(start*8000)*2,Math.round(end*8000)*2);
      assert.ok(samples.some(byte=>byte!==0));
      lastEnd=end;
    }
    await page.goto('about:blank');
    await page.context().setOffline(true);
    const result=await page.evaluate(async base64=>{
      const video=document.body.appendChild(document.createElement('video'));
      video.muted=true;
      video.src='data:video/webm;base64,'+base64;
      await video.play();
      const c=document.createElement('canvas').getContext('2d');
      const frame=()=>{c.drawImage(video,0,-50,300,210);return c.canvas.toDataURL();};
      const first=frame();
      await new Promise(resolve=>setTimeout(resolve,1500));
      return [video.videoWidth,video.videoHeight,video.currentTime,first!==frame()];
    },bytes.toString('base64'));
    assert.deepEqual(result.slice(0,2),[720,448]);
    assert.ok(result[2]>1 && result[3]);
    await page.context().setOffline(false);
    await page.addInitScript(()=>{
      const draw=CanvasRenderingContext2D.prototype.drawImage;
      CanvasRenderingContext2D.prototype.drawImage=function(image,...args) {
        if(image instanceof HTMLImageElement) this.canvas.dataset.figure=image.src;
        return draw.call(this,image,...args);
      };
    });
    await page.goto(base+'/structural-bioinformatics/assets/course-slides.html?topic=8');
    const figure=page.locator('#lesson-slide img[src$="translation.svg"]').first();
    await figure.waitFor({state:'attached'});
    const index=await figure.evaluate(img=>[...img.closest('#lesson-slide').children].indexOf(img.closest('section')));
    await page.locator('#slide-select').selectOption(String(index));
    await page.getByText('فیلم با گفتار فارسی و دانلود WebM',{exact:true}).click();
    await page.getByRole('button',{name:'ساخت نسخهٔ بی‌صدا'}).click();
    await page.locator('canvas[data-figure$="translation.svg"]').waitFor({timeout:60000});

    const chapters=new Set();
    let slideCount=0, pageCount=0, figureCount=0;
    for (let topic=1; topic<=30; topic++) {
      await page.locator('#lesson-select').selectOption(String(topic));
      await page.waitForFunction(()=>document.querySelector('#lesson-deck').getAttribute('aria-busy')==='false');
      const stats=await page.evaluate(async()=>{
        const {slidePages}=await import('./course-video-pages.js');
        const slides=[...document.querySelector('#lesson-slide').children];
        const context=document.createElement('canvas').getContext('2d');
        const pages=slides.flatMap(source=>{
          const slide=source.cloneNode(true);
          slide.hidden=false;
          return slidePages(slide,context,document.querySelector('#lesson-title').textContent);
        });
        return [document.querySelector('#chapter-title').textContent,slides.length,pages.length,pages.filter(p=>p.image).length];
      });
      chapters.add(stats[0]);
      assert.ok(stats[1]>0 && stats[2]>=stats[1]);
      slideCount+=stats[1]; pageCount+=stats[2]; figureCount+=stats[3];
    }
    assert.equal(slideCount,672);
    assert.equal(chapters.size,9);
    assert.ok(figureCount>=5);
    await page.locator('#lesson-select').selectOption('1');
    await page.waitForFunction(()=>document.querySelector('#lesson-deck').getAttribute('aria-busy')==='false');
    await page.route('**/course-voice-worker.js', route=>route.abort());
    await record.click();
    await page.getByText('ساخت فیلم ناموفق بود.',{exact:false}).waitFor();
    assert.equal(await save.isVisible(),false);
    await page.getByRole('button',{name:'ساخت نسخهٔ بی‌صدا'}).click();
    await save.waitFor({timeout:90000});
    const pendingSilent=page.waitForEvent('download');
    await save.click();
    const silent=await pendingSilent;
    assert.match(silent.suggestedFilename(),/-silent\.webm$/);
    const streams=JSON.parse(execFileSync('ffprobe',['-v','error','-show_streams','-of','json',await silent.path()])).streams;
    assert.deepEqual(streams.map(stream=>stream.codec_type),['video']);
    console.log({slideCount,pageCount,figureCount});
  } finally { await browser.close(); }
});
