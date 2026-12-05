import {test, expect} from '@playwright/test';

for(const width of [1024,1280,1920]) test(`convolution notes fit beside their figures at ${width}px`, async ({page}) => {
  await page.setViewportSize({width,height:1080});
  for(const [number,text] of [[26,'توجه: از نظر فنی'],[45,'چگونه تعداد متفاوت']]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    await page.locator('[data-view-translation]').click();
    const slide=page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout','source-canvas');
    const note=slide.locator('.reader-slide-stage > .reader-slide-text').filter({hasText:text});
    await expect(note).toBeVisible();
    expect(await note.evaluate(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2)).toBeTruthy();
    expect(await note.evaluate(n=>parseFloat(n.style.fontSize))).toBeGreaterThanOrEqual(20);
    if(number===26)await expect(note.locator('bdi[dir=ltr]').filter({hasText:'Cross Correlation'})).toHaveCSS('white-space','nowrap');
  }
});

for(const width of [1024,1280,1920]) test(`visual hierarchy labels stay inside source figure frames at ${width}px`, async ({page}) => {
  await page.setViewportSize({width,height:1080});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=9');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===9);
  await page.locator('[data-view-translation]').click();
  const slide=page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout','source-canvas-figure-companion');
  const labels=slide.locator('.reader-image-translation');
  for(const [text,left] of [['سلول های فوق پیچیده',.301],['سلول های پیچیده',.302],['سلول های ساده',.302]]){
    const label=labels.filter({hasText:text});
    await expect(label).toHaveCount(1);
    expect(await label.evaluate((node,expected)=>Math.abs(parseFloat(node.style.left)/960-expected),left)).toBeLessThan(.001);
    expect(await label.evaluate(node=>node.scrollWidth<=node.clientWidth+2&&node.scrollHeight<=node.clientHeight+2)).toBeTruthy();
  }
});

test('slide 9 summary retains source emphasis color', async ({page}) => {
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=9');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage===9);
  const summary=page.locator('#persian-page .reader-slide-text[data-source-lines="8,9"]');
  const accent=summary.locator('span').filter({hasText:'جمع‌بندی'});
  await expect(accent).toHaveCSS('color','rgb(255, 192, 0)');
});

for(const width of [1024,1280,1920]) test(`slide 5 captions clear source addresses at ${width}px`, async ({page}) => {
  await page.setViewportSize({width,height:1080});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=5');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===5);
  await page.locator('[data-view-translation]').click();
  const slide=page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout','source-canvas-figure-companion');
  for(const [lines,sourceBottom] of [['10,11',.89298935],['13',.91671343]]){
    const caption=slide.locator(`.reader-slide-text[data-source-lines="${lines}"]`);
    await expect(caption).toBeVisible();
    expect(await caption.evaluate((n,bottom)=>parseFloat(n.style.top)/parseFloat(n.parentElement.style.height)-bottom,sourceBottom)).toBeGreaterThan(0);
    expect(await caption.evaluate(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2)).toBeTruthy();
    expect(await caption.evaluate(n=>parseFloat(n.style.fontSize))).toBeGreaterThanOrEqual(18);
  }
});

for(const width of [1024,1280,1920]) test(`review and input example retain readable layouts at ${width}px`, async ({page}) => {
  await page.setViewportSize({width,height:1080});
  for(const number of [2,10]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    await page.locator('[data-view-translation]').click();
    const slide=page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout','source-canvas');
    expect(await slide.locator('.reader-slide-stage > .reader-slide-text').evaluateAll(nodes=>nodes.every(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2))).toBeTruthy();
    if(number===10){
      for(const [source,minSize] of [['12',14],['13',16],['15,16',19]]){
        const label=slide.locator(`.reader-slide-stage > .reader-slide-text[data-source-lines="${source}"]`);
        await expect(label.first()).toBeVisible();
        expect(await label.first().evaluate(n=>parseFloat(n.style.fontSize))).toBeGreaterThanOrEqual(minSize);
      }
    }
  }
});

for(const width of [1024,1280,1920]) test(`CNN architecture slides keep their labels readable at ${width}px`, async ({page}) => {
  await page.setViewportSize({width,height:1080});
  for(const number of [13,14,15]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    await page.locator('[data-view-translation]').click();
    const slide=page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
    expect(await slide.locator('.reader-slide-stage > .reader-slide-text').evaluateAll(nodes=>nodes.every(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2))).toBeTruthy();
    if(number===15){
      const caption=slide.locator('.reader-slide-text[data-source-lines="5,6,7"]');
      await expect(caption).toBeVisible();
      expect(await caption.evaluate(n=>parseFloat(n.style.fontSize))).toBeGreaterThanOrEqual(16);
    }
  }
});

test('CNN topic text keeps the English abbreviation isolated', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const number of [3,4,11,58,64,74,75]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const text=page.locator('#persian-page .reader-slide-text[data-source-lines="3"]');
    await expect(text).toContainText('شبکه های CNN');
    await expect(text.locator('bdi[dir="ltr"]').filter({hasText:'CNN'})).toHaveCount(1);
    expect(await text.evaluate(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2)).toBeTruthy();
  }
});

test('CNN illustration captions stay below the figure', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const number of [21,22]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const caption=page.locator('#persian-page .reader-slide-text[data-source-lines="2,3"]');
    await expect(caption).toBeVisible();
    expect(await caption.evaluate(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2)).toBeTruthy();
    expect(await caption.evaluate(n=>parseFloat(n.style.top))).toBeGreaterThanOrEqual(.80*540);
  }
});

test('convolution comparison title keeps Fully Connected together', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=42');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===42);
  const title=page.locator('#persian-page .reader-slide-text[data-source-lines="0"]');
  const term=title.locator('bdi[dir="ltr"]').filter({hasText:'Fully Connected'});
  await expect(term).toHaveCSS('white-space','nowrap');
  expect(await title.evaluate(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2)).toBeTruthy();
});

test('pooling title stays separate from its goal', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=48');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===48);
  const slide=page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
  const title=slide.locator('.reader-slide-text[data-source-lines="0"]');
  const goal=slide.locator('.reader-slide-text[data-source-lines="1"]');
  const [a,b]=await Promise.all([title.boundingBox(),goal.boundingBox()]);
  expect(a.y+a.height).toBeLessThan(b.y);
  expect(await title.evaluate(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2)).toBeTruthy();
});

test('LeCun heading and date remain separated', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=59');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===59);
  const slide=page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
  const title=slide.locator('.reader-slide-text[data-source-lines="0"]');
  await expect(title.locator('bdi[dir="ltr"]').filter({hasText:'Supervised Learning'})).toHaveCSS('white-space','nowrap');
  const name=slide.locator('.reader-slide-text[data-source-lines="2"]');
  const date=slide.locator('.reader-slide-text[data-source-lines="3"]');
  await expect(date).toContainText('۱۹۶۰ تا اکنون');
  const [a,b]=await Promise.all([name.boundingBox(),date.boundingBox()]);
  expect(a.y+a.height).toBeLessThanOrEqual(b.y+1);
});

test('CNN illustration questions stay legible and clear of diagrams', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const number of [19,20]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const slide=page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
    for(const lines of ['2,3','4']){
      const text=slide.locator(`.reader-slide-text[data-source-lines="${lines}"]`);
      await expect(text).toBeVisible();
      expect(await text.evaluate(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2)).toBeTruthy();
      expect(await text.evaluate(n=>parseFloat(n.style.left)+parseFloat(n.style.width))).toBeLessThanOrEqual((number===19?.53:.70)*960+1);
    }
  }
});

test('visual cortex finding highlights only the source emphasis', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const number of [6,7]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const finding=page.locator('#persian-page .reader-slide-text[data-source-lines^="13"]');
    await expect(finding).toHaveCSS('color','rgb(255, 255, 255)');
    await expect(finding.locator('.reader-emphasis')).toHaveCSS('color','rgb(255, 192, 0)');
    expect(await finding.evaluate(n=>n.scrollHeight<=n.clientHeight+2&&n.scrollWidth<=n.clientWidth+2)).toBeTruthy();
  }
});

test('CNN architecture explanation retains the source emphasis colors', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const [number,caption] of [[13,'4'],[14,'5'],[15,'8'],[16,'14'],[17,'12']]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const slide=page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
    await expect(slide.locator('.reader-slide-text[data-source-lines="2,3"] .reader-emphasis').filter({hasText:'سوگیری استقرایی'})).toHaveCSS('color','rgb(255, 192, 0)');
    const note=slide.locator(`.reader-slide-text[data-source-lines="${caption}"]`);
    await expect(note.locator('.reader-emphasis').filter({hasText:'ساده'})).toHaveCSS('color','rgb(255, 64, 255)');
    await expect(note.locator('.reader-emphasis').filter({hasText:'پیچیده'})).toHaveCSS('color','rgb(0, 176, 80)');
  }
});

test('Fukushima quote retains highlighted ideas', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=12');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===12);
  const quote=page.locator('#persian-page .reader-slide-text[data-source-lines="5,6,7"]');
  await expect(quote.locator('.reader-emphasis')).toHaveCount(2);
  expect(await quote.evaluate(n=>n.scrollHeight<=n.clientHeight+2&&n.scrollWidth<=n.clientWidth+2)).toBeTruthy();
});

test('illustrative neuron labels preserve simple and complex colors', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const [number,lines,term,color] of [[18,'6,7','ساده','rgb(255, 64, 255)'],[19,'2,3','نورون‌های ساده','rgb(255, 64, 255)'],[20,'2,3','نورون‌های پیچیده','rgb(0, 176, 80)'],[21,'2,3','نورون‌های ساده','rgb(255, 64, 255)'],[22,'2,3','پیچیده','rgb(0, 176, 80)']]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const text=page.locator(`#persian-page .reader-slide-text[data-source-lines="${lines}"]`);
    await expect(text.locator('.reader-emphasis').filter({hasText:term})).toHaveCSS('color',color);
    expect(await text.evaluate(n=>n.scrollHeight<=n.clientHeight+2&&n.scrollWidth<=n.clientWidth+2)).toBeTruthy();
  }
});

test('convolution example preserves goal and approach emphasis', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(let number=23;number<=38;number++){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const slide=page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
    await expect(slide.locator('.reader-slide-text[data-source-lines^="1"] .reader-emphasis').filter({hasText:'هدف'})).toHaveCSS('color','rgb(255, 192, 0)');
    if(number!==23)await expect(slide.locator('.reader-slide-text[data-source-lines^="2"] .reader-emphasis').filter({hasText:'رویکرد'})).toHaveCSS('color','rgb(255, 192, 0)');
  }
});

test('convolution summary retains source emphasis', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=38');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===38);
  const slide=page.locator('#persian-page');
  for(const [lines,term] of [['3','همسایگی‌های محلی'],['4','فیلتر'],['5','هدف آموزش'],['6,7','عمل هم‌وردا']]){
    const text=slide.locator(`.reader-slide-text[data-source-lines="${lines}"]`);
    await expect(text.locator('.reader-emphasis').filter({hasText:term})).toHaveCSS('color','rgb(255, 192, 0)');
    expect(await text.evaluate(n=>n.scrollHeight<=n.clientHeight+2&&n.scrollWidth<=n.clientWidth+2)).toBeTruthy();
  }
});

test('pooling examples retain source emphasis', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const number of [48,49]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const slide=page.locator('#persian-page');
    for(const [lines,term] of [['1','هدف'],[number===48?'2,3':'2','رویکرد']]){
      await expect(slide.locator(`.reader-slide-text[data-source-lines="${lines}"] .reader-emphasis`).filter({hasText:term})).toHaveCSS('color','rgb(255, 192, 0)');
    }
    if(number===49)await expect(slide.locator('.reader-slide-text[data-source-lines="3"] .reader-emphasis').filter({hasText:'ناوردایی نسبت به انتقال'})).toHaveCSS('color','rgb(255, 192, 0)');
  }
});

test('input channel captions retain source emphasis', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=46');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===46);
  const captions=page.locator('#persian-page .reader-slide-text[data-source-lines="3"]');
  await expect(captions).toHaveCount(2);
  for(const term of ['ورودی تک کاناله','ورودی سه کاناله'])await expect(captions.locator('.reader-emphasis').filter({hasText:term})).toHaveCSS('color','rgb(255, 192, 0)');
});

for(const width of [1024,1280,1920]) test(`RGB caption keeps colored letters in LTR order at ${width}px`, async ({page}) => {
  await page.setViewportSize({width,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=46');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===46);
  const slide=page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout','source-canvas-figure-companion');
  const caption=slide.locator('.reader-slide-text[data-source-lines="3"]').filter({hasText:'RGB'});
  const rgb=caption.locator('bdi[dir="ltr"]');
  await expect(rgb).toHaveText('RGB');
  const letters=rgb.locator('span');
  await expect(letters).toHaveCount(3);
  for(const [i,color] of ['rgb(255, 48, 48)','rgb(55, 186, 55)','rgb(61, 121, 255)'].entries())
    await expect(letters.nth(i)).toHaveCSS('color',color);
  expect(await rgb.evaluate(node=>[...node.children].every((child,i,all)=>i===0||all[i-1].getBoundingClientRect().right<=child.getBoundingClientRect().left+1))).toBeTruthy();
  expect(await caption.evaluate(node=>node.scrollWidth<=node.clientWidth+2&&node.scrollHeight<=node.clientHeight+2)).toBeTruthy();
});

test('design examples preserve source emphasis', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const [number,lines,term] of [[54,'1','ایده'],[54,'3','ملاحظه اصلی'],[55,'1,2','RGB'],[56,'1','ایده'],[56,'3','ملاحظه اصلی'],[57,'1,2,3','می‌توان'],[57,'5,6,7','سوگیری‌های استقرایی']]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    await expect(page.locator(`#persian-page .reader-slide-text[data-source-lines="${lines}"] .reader-emphasis`).filter({hasText:term})).toHaveCSS('color','rgb(255, 192, 0)');
  }
});

test('subsampling and application slides retain source emphasis', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const [number,lines,term] of [[63,'1,2','رویکرد'],[63,'3,4','تجمیع بیشینه'],[65,'0','کاربرد دنیای واقعی'],[66,'0','کاربرد دنیای واقعی'],[66,'1,2','ماهانه میلیون‌ها چک']]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const text=page.locator(`#persian-page .reader-slide-text[data-source-lines="${lines}"]`);
    await expect(text.locator('.reader-emphasis').filter({hasText:term})).toHaveCSS('color','rgb(255, 192, 0)');
    expect(await text.evaluate(n=>n.scrollHeight<=n.clientHeight+2&&n.scrollWidth<=n.clientWidth+2)).toBeTruthy();
  }
});

test('shared-weight explanation retains yellow emphasis and LTR term', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const number of [60,62]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const text=page.locator('#persian-page .reader-slide-text[data-source-lines="3,4,5,6"]');
    const highlight=text.locator('.reader-emphasis').filter({hasText:'Weight Sharing'});
    await expect(highlight).toHaveCSS('color','rgb(255, 192, 0)');
    await expect(highlight.locator('bdi[dir="ltr"]')).toHaveText('Weight Sharing');
    await expect(highlight.locator('bdi[dir="ltr"]')).toHaveCSS('white-space','nowrap');
    expect(await text.evaluate(n=>n.scrollHeight<=n.clientHeight+2&&n.scrollWidth<=n.clientWidth+2)).toBeTruthy();
  }
});

test('CNN translation invariance explanation stays outside the diagram', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=16');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===16);
  const slide=page.locator('#persian-page');
  const description=slide.locator('.reader-slide-text[data-source-lines="5,6,7,8"]');
  const caption=slide.locator('.reader-slide-text[data-source-lines="14"]');
  for(const item of [description,caption]){
    await expect(item).toBeVisible();
    expect(await item.evaluate(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2)).toBeTruthy();
  }
  expect(await description.evaluate(n=>parseFloat(n.style.top))).toBeGreaterThan(.8816*540);
  expect(await caption.evaluate(n=>parseFloat(n.style.left))).toBeGreaterThan(.7547*960);
});

test('CNN later-stage explanations fit beneath the diagram', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=17');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===17);
  const slide=page.locator('#persian-page');
  for(const lines of ['6,7,8','9,10,11','12']){
    const item=slide.locator(`.reader-slide-text[data-source-lines="${lines}"]`);
    await expect(item).toBeVisible();
    expect(await item.evaluate(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2)).toBeTruthy();
    if(lines!=='12') expect(await item.evaluate(n=>parseFloat(n.style.top))).toBeGreaterThan(.8816*540);
  }
});

test('CNN summary and training slides keep headings and explanations within their panels', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const number of [57,60,61,62]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const slide=page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
    await expect(slide.locator('.reader-slide-background')).toBeVisible();
    expect(await slide.locator('.reader-slide-text').evaluateAll(nodes=>nodes.every(node=>node.scrollWidth<=node.clientWidth+2&&node.scrollHeight<=node.clientHeight+2))).toBeTruthy();
  }
});

test('CNN activation explanation and stacked-layer title fit', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  for(const [number,lines] of [[43,'5,6,7'],[51,'0']]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const slide=page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
    const text=slide.locator(`.reader-slide-text[data-source-lines="${lines}"]`);
    await expect(text).toBeVisible();
    expect(await text.evaluate(node=>node.scrollWidth<=node.clientWidth+2&&node.scrollHeight<=node.clientHeight+2)).toBeTruthy();
    const geometry=await text.evaluate(node=>({left:parseFloat(node.style.left),top:parseFloat(node.style.top),width:parseFloat(node.style.width),height:parseFloat(node.style.height)}));
    if(number===43){expect(geometry.left).toBeGreaterThanOrEqual(.54*960);expect(geometry.top+geometry.height).toBeLessThanOrEqual(.56*540);const term=text.locator('bdi[dir="ltr"]').filter({hasText:'Activation Function'});await expect(term).toHaveCount(1);await expect(term).toHaveText('(Activation Function)');await expect(term).toHaveCSS('color','rgb(0, 255, 255)');}
    else {expect(geometry.left).toBeGreaterThan(0);expect(geometry.left+geometry.width).toBeLessThan(960);expect(geometry.top+geometry.height).toBeLessThan(.273*540);}
  }
});

test('CNN input counts align under their Persian questions', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=42');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===42);
  const slide=page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
  for(const answer of ['۴','۹']){
    const label=slide.locator('.reader-image-translation').filter({hasText:answer});
    await expect(label).toHaveCount(1);
    expect(await label.evaluate(node=>parseFloat(node.style.left))).toBeGreaterThan(0.5*960);
    expect(await label.evaluate(node=>node.scrollWidth<=node.clientWidth+2&&node.scrollHeight<=node.clientHeight+2)).toBeTruthy();
  }
});

test('CNN summary heading stays separate from the goal', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=38');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===38);
  const slide=page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
  const heading=slide.locator('.reader-slide-text[data-source-lines="0"]');
  const goal=slide.locator('.reader-slide-text[data-source-lines="1"]');
  await expect(heading).toBeVisible();await expect(goal).toBeVisible();
  const a=await heading.boundingBox(),b=await goal.boundingBox();
  expect(a.bottom??a.y+a.height).toBeLessThan(b.y);
  expect(await slide.locator('.reader-slide-text').evaluateAll(nodes=>nodes.every(node=>node.scrollHeight<=node.clientHeight+2&&node.scrollWidth<=node.clientWidth+2))).toBeTruthy();
});

test('CNN goal and approach remain readable above source figures', async ({page}) => {
  test.setTimeout(120000);
  await page.setViewportSize({width:1440,height:900});
  for(const number of [23,24,25,26,28,29,30,31,32,33,34,35,36,37]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    const slide=page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
    const texts=slide.locator('.reader-slide-text');
    const goal=slide.locator('.reader-slide-text[data-source-lines="1"],.reader-slide-text[data-source-lines="1,2"]');
    await expect(goal).toBeVisible();
    expect(await goal.evaluate(node=>parseFloat(getComputedStyle(node).fontSize))).toBeGreaterThanOrEqual(20);
    if(number!==23){
      const approach=texts.filter({hasText:'رویکرد:'});
      await expect(approach).toBeVisible();
      expect(await approach.evaluate(node=>parseFloat(getComputedStyle(node).fontSize))).toBeGreaterThanOrEqual(20);
    }
    expect(await texts.evaluateAll(nodes=>nodes.every(node=>node.scrollHeight<=node.clientHeight+2&&node.scrollWidth<=node.clientWidth+2))).toBeTruthy();
  }
});

for (const width of [390, 1440]) test(`lesson 5 opening retains the source layout at ${width}px`, async ({page}, testInfo) => {
  await page.setViewportSize({width, height: 850});
  for (let number = 3; number <= 10; number++) {
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n => window.sourceSlideReader?.ready && window.sourceSlideReader.page === n, number);
    if (width === 390) {
      const previous = await page.locator('#persian-page .reader-slide-stage').elementHandle();
      await page.locator('[data-view-translation]').click();
      if (previous) await page.waitForFunction(node => !node.isConnected, previous);
      await page.waitForFunction(n => window.sourceSlideReader?.ready && window.sourceSlideReader.page === n, number);
    }
    const slide = page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout', /source-canvas/);
    await expect(slide.locator('.reader-slide-background')).toBeVisible();
    if (number <= 4) {
      await expect(slide.locator('.reader-slide-text').filter({hasText:'مساله:'})).toBeVisible();
      await expect(slide.locator('.reader-slide-text').filter({hasText:'ناوردایی'})).toBeVisible();
    }
    if (number >= 6 && number <= 8) await expect(slide.locator('.reader-image-translation')).toHaveCount(4);
    if (number === 9) {
      const labels=slide.locator('.reader-image-translation');
      for(const text of ['سلول های فوق پیچیده','سلول های پیچیده','سلول های ساده','سطح بالا','سطح میانی','سطح پایین']) await expect(labels.filter({hasText:text})).toHaveCount(1);
    }
    if (number === 10) {
      await expect(slide.locator('.reader-slide-text').filter({hasText:'دو ورودی کاملا متفاوت'})).toBeVisible();
      await expect(slide.locator('.reader-slide-text').filter({hasText:'افزایش داده آموزش'})).toBeVisible();
    }
    expect(await slide.locator('.reader-slide-text').evaluateAll(nodes => nodes.every(node =>
      node.scrollHeight <= node.clientHeight + 2 && node.scrollWidth <= node.clientWidth + 2))).toBeTruthy();
    await page.screenshot({path:testInfo.outputPath(`s05-page-${number}-${width}.png`)});
  }
});

test('CNN review retains its source canvas after desktop to mobile resize', async ({page}) => {
  await page.setViewportSize({width:1440,height:850});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=2');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===2);
  await expect(page.locator('#persian-page')).toHaveAttribute('data-layout','source-canvas');
  await page.setViewportSize({width:390,height:850});
  await page.locator('[data-view-translation]').click();
  await expect(page.locator('#persian-page')).toHaveAttribute('data-layout','source-canvas');
});

for (const width of [390, 1440]) test(`CNN review retains its source canvas at ${width}px`, async ({page}, testInfo) => {
  await page.setViewportSize({width, height:850});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=2');
  await page.waitForFunction(() => window.sourceSlideReader?.ready && window.sourceSlideReader.page === 2);
  if(width===390) await page.locator('[data-view-translation]').click();
  const slide=page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout','source-canvas');
  await expect(slide.locator('.reader-slide-text')).toHaveCount(10);
  const reading=slide.locator('.reader-mobile-transcript');
  if(width===390){
    await expect(reading).toBeVisible();
    await reading.locator('summary').click();
    await expect(reading.locator('.reader-mobile-transcript-content')).toContainText('مجموعه مساله');
    await expect(reading.locator('.reader-copy').first()).toHaveCSS('font-size', /^(16|19)px$/);
  }else await expect(reading).toBeHidden();
  for(const text of ['مجموعه مساله', 'داده دنباله ای', 'PyTorch']) await expect(slide.locator('.reader-slide-text').filter({hasText:text})).toBeVisible();
  expect(await slide.locator('.reader-slide-text').evaluateAll(nodes=>nodes.every(node=>node.scrollHeight<=node.clientHeight+2))).toBeTruthy();
  await page.screenshot({path:testInfo.outputPath(`s05-review-${width}.png`)});
});

for (const width of [390, 1440]) test(`CNN opening slide retains readable centered attribution at ${width}px`, async ({page}, testInfo) => {
  await page.setViewportSize({width, height: 850});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=1');
  await page.waitForFunction(() => window.sourceSlideReader?.ready && window.sourceSlideReader.page === 1);
  if (width === 390) await page.locator('[data-view-translation]').click();
  const slide = page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout', 'source-canvas');
  const heading = slide.locator('.reader-slide-text').filter({hasText: 'Convolutional Neural Networks; CNNs'});
  await expect(heading).toBeVisible();
  await expect(heading.locator('bdi').filter({hasText:'Convolutional Neural Networks; CNNs'})).toHaveCSS('white-space', 'nowrap');
  for (const text of ['Danna Gurari', 'University of Colorado Boulder', '2026']) await expect(slide.locator('.reader-slide-text').filter({hasText:text})).toBeVisible();
  expect(await slide.locator('.reader-slide-text').evaluateAll(nodes => nodes.every(node => node.scrollHeight <= node.clientHeight + 2))).toBeTruthy();
  await page.screenshot({path:testInfo.outputPath(`s05-opening-${width}.png`)});
});

for (const [width,height] of [[1280,720],[1920,1080],[1024,768]]) test(`visual-cortex figure labels remain readable at ${width}x${height}`, async ({page}) => {
  await page.setViewportSize({width,height});
  for (const number of [6,7,8]) {
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n => window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage === n, number);
    await page.locator('[data-view-translation]').click();
    const slide=page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout','source-canvas-figure-companion');
    const labels=slide.locator('.reader-image-translation');
    await expect(labels).toHaveCount(4);
    if(number===6||number===7) await expect(slide.locator('.reader-slide-text[data-source-lines="10"]')).toContainText('چیدمان آزمایش:');
    await expect.poll(async () => labels.evaluateAll(nodes => nodes.every(node => {
      const rect=node.getBoundingClientRect();
      const scale=node.offsetWidth ? rect.width/node.offsetWidth : 0;
      return parseFloat(getComputedStyle(node).fontSize)*scale>=11.5 &&
        node.scrollHeight<=node.clientHeight+2 && node.scrollWidth<=node.clientWidth+2;
    }))).toBe(true);
  }
});

for (const [width,height] of [[1280,720],[1920,1080],[1024,768]]) test(`CNN review preserves section grouping at ${width}x${height}`, async ({page}) => {
  await page.setViewportSize({width,height});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=2');
  await page.waitForFunction(() => window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage === 2);
  const slide=page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout','source-canvas');
  const boxes=await slide.locator('.reader-slide-text').evaluateAll(nodes=>Object.fromEntries(nodes.map(node=>{
    const rect=node.getBoundingClientRect();return [node.dataset.sourceLines,{top:rect.top,bottom:rect.bottom,right:rect.right}];
  })));
  expect(boxes['6'].top-boxes['5'].bottom).toBeGreaterThan(10);
  expect(boxes['9'].top-boxes['8'].bottom).toBeGreaterThan(10);
  expect(boxes['1'].right-boxes['2'].right).toBeGreaterThan(5);
  expect(boxes['6'].right-boxes['7'].right).toBeGreaterThan(5);
  expect(await slide.locator('.reader-slide-text').evaluateAll(nodes=>nodes.every(node=>
    node.scrollHeight<=node.clientHeight+2 && node.scrollWidth<=node.clientWidth+2))).toBeTruthy();
});

for (const [width,height] of [[1280,720],[1920,1080],[1024,768]]) test(`CNN figure labels and text regions fit at ${width}x${height}`, async ({page}) => {
  await page.setViewportSize({width,height});
  for (const [number,count] of [[39,4],[46,3],[47,6]]) {
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage===n,number);
    const labels=page.locator('#persian-page .reader-image-translation');
    await expect(labels).toHaveCount(count);
    expect(await labels.evaluateAll(nodes=>nodes.every(node=>node.scrollWidth<=node.clientWidth+2 && node.scrollHeight<=node.clientHeight+2))).toBeTruthy();
  }
  // Page 53 uses a source-matched SVG instead of three text overlays.
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=53');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage===53);
  await page.locator('[data-view-translation]').click();
  const figure=page.locator('#persian-page img[src*="s05-page53-prototype.svg"]');
  await expect(figure).toBeVisible();
  await expect.poll(()=>figure.evaluate(img=>img.complete && img.naturalWidth>0 && img.getBoundingClientRect().width>400)).toBe(true);
  const response=await page.request.get(new URL(await figure.getAttribute('src'),page.url()).href);
  expect(response.ok()).toBeTruthy();
  const svg=await response.text();
  for (const label of ['۶ فیلتر','۱۰ فیلتر','5×5×3','5×5×6']) expect(svg).toContain(label);
  expect((svg.match(/>کانولوشن<\/text>/g)||[])).toHaveLength(3);
  expect((svg.match(/>ReLU<\/text>/g)||[])).toHaveLength(3);
  for (const value of ['>32</text>','>28</text>','>24</text>','>3</text>','>6</text>','>10</text>']) expect(svg).toContain(value);
  const labelFont=Number(svg.match(/font-size="(\d+)" direction="rtl"/)?.[1]);
  expect(labelFont).toBeGreaterThanOrEqual(38);
  for (const [number,a,b] of [[57,'1,2,3','5,6,7'],[62,'7','9,10,11']]) {
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage===n,number);
    const rect=async lines=>page.locator(`#persian-page .reader-slide-text[data-source-lines="${lines}"]`).evaluate(el=>el.getBoundingClientRect().toJSON());
    const first=await rect(a), second=await rect(b);
    expect(first.right<=second.left+2 || second.right<=first.left+2 || first.bottom<=second.top+2 || second.bottom<=first.top+2).toBeTruthy();
  }
});

for (const [width,height] of [[1280,720],[1920,1080],[1024,768]]) test(`CNN example labels remain clear at ${width}x${height}`, async ({page}) => {
  await page.setViewportSize({width,height});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=10');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage===10);
  const slide=page.locator('#persian-page .reader-slide-stage');
  const label=slide.locator('.reader-slide-text[data-source-lines="12"]');
  const outer=await slide.boundingBox(), inner=await label.boundingBox();
  expect((inner.x+inner.width-outer.x)/outer.width).toBeLessThan(.38);
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=27');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage===27);
  const labels=page.locator('#persian-page .reader-image-translation');
  await expect(labels).toHaveCount(2);
  const equation=labels.nth(0);
  await expect(equation).toContainText('Response =');
  const text=await equation.innerText();
  expect(text.match(/\d×\d/g)).toHaveLength(9);
  expect(text.replace(/[\u2066-\u2069]/g,'')).toBe('Response = 1×1 + 1×0 + 1×1 + 0×0 + 1×1 + 1×0 + 0×1 + 0×0 + 1×1');
  await expect(labels.nth(1)).toHaveText('پاسخ');
  expect(await labels.evaluateAll(nodes=>nodes.every(node=>node.scrollHeight<=node.clientHeight+2 && node.scrollWidth<=node.clientWidth+2))).toBeTruthy();
});

for (const width of [1024, 1440]) test(`slide 46 pixel matrix opens without horizontal overflow at ${width}px`, async ({page}) => {
  await page.setViewportSize({width, height: 900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=46');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage===46);
  await page.locator('[data-view-translation]').click();
  const details=page.locator('#persian-page details.reader-figure-labels');
  await details.locator('summary').click();
  const figure=details.getByRole('img',{name:'ماتریس شدت پیکسل های تصویر خاکستری'});
  await expect(figure).toBeVisible();
  await expect.poll(()=>figure.evaluate(img=>img.complete && img.naturalWidth===249 && img.naturalHeight===333)).toBe(true);
  const fits=await figure.evaluate(img=>img.getBoundingClientRect().width<=img.parentElement.getBoundingClientRect().width+1);
  expect(fits).toBeTruthy();
});
