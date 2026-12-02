import {test,expect} from '@playwright/test';

test('lesson five captions are optional and remain selectable',async({page})=>{
 await page.goto('/deep-learning/animations/s05-translation-dialogue/');
 const video=page.locator('video'),track=video.locator('track');
 await expect(track).not.toHaveAttribute('default');
 await expect(track).toHaveAttribute('srclang','fa');
 await expect.poll(()=>video.evaluate(v=>v.textTracks[0]?.mode)).not.toBe('showing');
 await video.evaluate(v=>{v.textTracks[0].mode='showing'});
 await expect.poll(()=>video.evaluate(v=>v.textTracks[0]?.mode)).toBe('showing');
});

test('lesson four captions still start enabled',async({page})=>{
 await page.goto('/deep-learning/animations/s04-parity-dialogue/');
 const video=page.locator('video'),track=video.locator('track');
 await expect(track).toHaveAttribute('default','');
 await expect.poll(()=>video.evaluate(v=>v.textTracks[0]?.mode)).toBe('showing');
});
