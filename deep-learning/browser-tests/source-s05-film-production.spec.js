import {test,expect} from '@playwright/test';

const films=[['translation',6],['local-features',13],['convolution',27],['channels',45],['pooling',48],['training',60],['lenet',70]];

test('seven approved lesson films play and return to their originating slides',async({page})=>{
 test.setTimeout(120000);
 for(const [name,slide] of films){
  const id=`s05-${name}-dialogue`;
  await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${slide}`);
  await page.waitForFunction(()=>window.sourceSlideReader?.ready);
  await page.locator(`[data-source-interactive="${id}"]`).click();
  const frame=page.frameLocator('[data-reader-tools-frame]');
  const video=frame.locator('video');await expect(video).toBeVisible();
  await expect(frame.locator('track[kind="captions"]')).toHaveAttribute('srclang','fa');
  await expect.poll(()=>video.evaluate(element=>element.duration)).toBeGreaterThan(90);
  await video.evaluate(element=>element.play());
  await expect.poll(()=>video.evaluate(element=>element.currentTime),{timeout:15000}).toBeGreaterThan(.1);
  await page.locator('[data-return-slide]').click();
  await expect.poll(()=>page.evaluate(()=>window.sourceSlideReader.page)).toBe(slide);
 }
});
