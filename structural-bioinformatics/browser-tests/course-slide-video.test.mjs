// Run node --test course-slide-video.test.mjs against a locally served checkout.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { chromium } from 'playwright';

test('all topics draw moving visual examples and downloaded clips play independently', async () => {
  const browser = await chromium.launch({channel:'chrome'});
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
    await page.getByText('فیلم بی‌صدا و دانلود WebM',{exact:true}).click();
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
    await page.goto('about:blank');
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
    await page.getByText('فیلم بی‌صدا و دانلود WebM',{exact:true}).click();
    await record.click();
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
    assert.equal(chapters.size,9);
    assert.ok(figureCount>=5);
    console.log({slideCount,pageCount,figureCount});
  } finally { await browser.close(); }
});
