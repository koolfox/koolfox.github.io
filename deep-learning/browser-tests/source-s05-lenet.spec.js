import {test, expect} from '@playwright/test';

for(const width of [1024,1280,1920]) test(`LeNet explanations fit at ${width}px`, async ({page}) => {
  await page.setViewportSize({width,height:1080});
  for(const [number,text,minSize] of [[67,'تابع فعال سازی',16],[68,'چند فیلتر هست',20],[69,'از چه اندازه همسایگی',22]]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===n,number);
    await page.locator('[data-view-translation]').click();
    const slide=page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout',/source-canvas/);
    const note=slide.locator('.reader-slide-stage > .reader-slide-text').filter({hasText:text});
    await expect(note).toBeVisible();
    expect(await note.evaluate(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2)).toBeTruthy();
    expect(await note.evaluate(n=>parseFloat(n.style.fontSize))).toBeGreaterThanOrEqual(minSize);
  }
});
test('LeNet comparison keeps English terms isolated left to right', async ({page}) => {
  await page.setViewportSize({width:1440,height:900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=73');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready&&window.sourceSlideReader.renderedPage===73);
  const comparison=page.locator('#persian-page .reader-slide-text[data-source-lines="2,3,4,5,6"]');
  for(const term of ['K-NN','Memory Based','Hand-crafted Features','Fully Connected']){
    await expect(comparison.locator('bdi[dir="ltr"]').filter({hasText:term})).toHaveCount(1);
    await expect(comparison.locator('bdi[dir="ltr"]').filter({hasText:term})).toHaveCSS('white-space','nowrap');
  }
  expect(await comparison.evaluate(n=>n.scrollWidth<=n.clientWidth+2&&n.scrollHeight<=n.clientHeight+2)).toBeTruthy();
});

for (const width of [390, 1440]) test(`MNIST data slide fits beside source image at ${width}px`, async ({page}) => {
  await page.setViewportSize({width,height:850});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=70');
  await page.waitForFunction(() => window.sourceSlideReader?.ready && window.sourceSlideReader.page === 70);
  if(width===390) await page.locator('[data-view-translation]').click();
  const slide=page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout', /source-canvas/);
  for(const text of ['۶۰,۰۰۰','۱۰,۰۰۰']) {
    const normalized=await slide.innerText();
    expect(normalized.replace(/60,000/g,'۶۰,۰۰۰').replace(/10,000/g,'۱۰,۰۰۰')).toContain(text);
  }
  for(const term of ['وظیفه','منبع','مجموعه‌داده','معیار ارزیابی']) await expect(slide.locator('.reader-emphasis').filter({hasText:term})).toHaveCSS('color','rgb(255, 192, 0)');
  const nodes=slide.locator('.reader-slide-text');
  expect(await nodes.evaluateAll(items=>items.every(node=>node.scrollHeight<=node.clientHeight+2&&node.scrollWidth<=node.clientWidth+2))).toBeTruthy();
  const boxes=await nodes.evaluateAll(items=>items.filter(node=>['1','2,3,4','5,6,7,8','9'].includes(node.dataset.sourceLines)).map(node=>({right:parseFloat(node.style.left)+parseFloat(node.style.width),top:parseFloat(node.style.top),bottom:parseFloat(node.style.top)+parseFloat(node.style.height)})));
  expect(boxes).toHaveLength(4);
  expect(boxes.every(box=>box.right<=.441*960)).toBeTruthy();
  expect(boxes.every((box,index)=>!index||box.top>=boxes[index-1].bottom)).toBeTruthy();
});
for (const width of [390, 1440]) test(`LeNet slides retain source layouts at ${width}px`, async ({page}, testInfo) => {
  test.setTimeout(120000);
  await page.setViewportSize({width, height: 850});
  for (let number = 61; number <= 76; number++) {
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${number}`);
    await page.waitForFunction(n => window.sourceSlideReader?.ready && window.sourceSlideReader.page === n, number);
    if (width === 390) {
      await page.locator('[data-view-translation]').click();
      await page.waitForFunction(n => window.sourceSlideReader?.ready && window.sourceSlideReader.page === n, number);
    }
    const slide = page.locator('#persian-page');
    await expect(slide).toHaveAttribute('data-layout', /source-canvas/);
    await expect(slide.locator('.reader-slide-background')).toBeVisible();
    expect(await slide.locator('.reader-slide-text').evaluateAll(nodes => nodes.every(node =>
      node.scrollHeight <= node.clientHeight + 2 && node.scrollWidth <= node.clientWidth + 2))).toBeTruthy();
    await page.screenshot({path:testInfo.outputPath(`s05-lenet-${number}-${width}.png`)});
  }
});

for (const [width,height] of [[1280,720],[1920,1080],[1024,768]]) test(`LeNet training graph has Persian labels at ${width}x${height}`, async ({page}) => {
  await page.setViewportSize({width,height});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=71');
  await page.waitForFunction(() => window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage === 71);
  const slide=page.locator('#persian-page');
  await expect(slide).toHaveAttribute('data-layout','source-canvas-figure-companion');
  const labels=slide.locator('.reader-image-translation');
  await expect(slide.locator('.reader-slide-text').filter({hasText:'برای همگرایی آموزش به چند دوره'})).toBeVisible();
  await expect(labels).toHaveCount(4);
  for(const label of ['نرخ خطا','آزمون','آموزش','تکرارهای مجموعه آموزش']) await expect(labels.filter({hasText:label}).first()).toBeVisible();
  expect(await labels.evaluateAll(nodes=>nodes.every(node=>node.scrollHeight<=node.clientHeight+2 && node.scrollWidth<=node.clientWidth+2))).toBeTruthy();
  await expect(slide.locator('.reader-slide-background')).toBeVisible();
});

test('slide 67 offers the original architecture figure in a readable expandable view', async ({page}) => {
  await page.setViewportSize({width: 1440, height: 900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=67');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage===67);
  await page.locator('[data-view-translation]').click();
  const details=page.locator('#persian-page details.reader-figure-labels');
  await details.locator('summary').click();
  const image=details.getByRole('img',{name:'شکل معماری LeNet-5'});
  await expect(image).toBeVisible();
  await expect.poll(()=>image.evaluate(img=>img.complete && img.naturalWidth===2500 && img.naturalHeight===900)).toBe(true);
  expect(await image.evaluate(img=>img.getBoundingClientRect().width<=img.parentElement.getBoundingClientRect().width+1)).toBeTruthy();
});

test('slide 73 offers the original comparison chart in an expandable view', async ({page}) => {
  await page.setViewportSize({width: 1440, height: 900});
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=73');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready && window.sourceSlideReader.renderedPage===73);
  await page.locator('[data-view-translation]').click();
  const details=page.locator('#persian-page details.reader-figure-labels');
  await details.locator('summary').click();
  const image=details.getByRole('img',{name:'نمودار مقایسه مدلهای LeNet'});
  await expect(image).toBeVisible();
  await expect.poll(()=>image.evaluate(img=>img.complete && img.naturalWidth===1790 && img.naturalHeight===1150)).toBe(true);
  expect(await image.evaluate(img=>img.getBoundingClientRect().width<=img.parentElement.getBoundingClientRect().width+1)).toBeTruthy();
});
