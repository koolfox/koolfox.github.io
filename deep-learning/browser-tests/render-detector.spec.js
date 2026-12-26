import {test,expect} from '@playwright/test';
import audit from './audit-render.cjs';

test.use({launchOptions:{args:['--disable-accelerated-2d-canvas']}});
test.setTimeout(60000);

test('the render checker distinguishes damaged PDF, obscured figure, overflow and blank pane', async ({page})=>{
  await page.setViewportSize({width:1920,height:1080});
  await page.goto('/deep-learning/terms/spring-2026/s01/slides/#page=1');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===1);
  const config=await page.evaluate(()=>JSON.parse(document.querySelector('#source-reader-config').textContent));
  await page.evaluate(audit.setupReference,config.sourceSha256);
  const record=await page.evaluate(async url=>(await (await fetch(url)).json()).pages[0], config.translationUrl);
  const inspect=()=>page.evaluate(audit.inspect,{row:{page:1},record});
  const scan=await inspect();
  expect(scan.errors).toEqual([]);
  const readPixels=async()=>{
    const image=(await page.screenshot({clip:scan.clip})).toString('base64');
    return page.evaluate(audit.pixels,{scan,image});
  };
  const good=await readPixels();
  expect(good.blank).toBe(false);
  await page.evaluate(()=>{
    const node=document.createElement('div');
    node.style.cssText='position:absolute;left:1%;top:1%;height:15%;width:18%;background:red';
    document.querySelector('.reader-slide-stage').append(node);
  });
  expect((await readPixels()).diff).toBeGreaterThan(good.diff+500);
  await page.evaluate(()=>{
    const stage=document.querySelector('.reader-slide-stage');
    stage.style.opacity='0';
  });
  expect((await readPixels()).blank).toBe(true);
  await page.evaluate(()=>{
    const stage=document.querySelector('.reader-slide-stage');
    stage.style.opacity='1';
    const title=stage.querySelector('.reader-slide-text');
    stage.append(title.cloneNode(true));
    stage.querySelectorAll('.reader-slide-text')[1].style.left='110%';
    document.querySelector('#source-canvas').getContext('2d').clearRect(10,10,60,60);
    const bad=document.createElement('img');bad.src='data:image/png;base64,AAAA';stage.append(bad);
  });
  const detected=(await inspect()).errors.map(e=>e[0]);
  expect(detected).toEqual(expect.arrayContaining(['bounds','overlap','asset']));
  await page.evaluate(()=>{
    const ctx=document.querySelector('#source-canvas').getContext('2d');
    ctx.fillStyle='#ff0000';ctx.fillRect(10,10,60,60);
  });
  expect((await inspect()).errors.map(e=>e[0])).toContain('reference');
});
