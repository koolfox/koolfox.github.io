import {test,expect} from '@playwright/test';

test('lesson five and lesson four keep the same default caption behavior',async({page})=>{
 for(const id of ['s05-translation-dialogue','s04-parity-dialogue']){
  await page.goto(`/deep-learning/animations/${id}/`);
  const video=page.locator('video'),track=video.locator('track');
  await expect(track).toHaveAttribute('default','');
  await expect(track).toHaveAttribute('srclang','fa');
  await expect.poll(()=>video.evaluate(v=>v.textTracks[0]?.mode)).toBe('showing');
 }
});
