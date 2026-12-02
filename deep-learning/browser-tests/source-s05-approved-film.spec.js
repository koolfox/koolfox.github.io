import {test,expect} from '@playwright/test';

test('approved film fixture returns to its slide and advances past its topic', async ({page})=>{
  const id='s05-translation-dialogue';
  const film={id,session:'s05',title:'فیلم آزمایشی',pages:[5,6,7,8,9,10,11,12],
    video:`assets/media/${id}.mp4`,captions:`assets/media/${id}.fa.vtt`};
  await page.route('**/animations/approved-s05-films.json',route=>route.fulfill({json:{films:[film]}}));
  await page.route(`**/assets/media/${id}*`,route=>route.fulfill({status:200,body:''}));
  await page.route(`**/animations/${id}/`,route=>route.fulfill({status:200,contentType:'text/html',body:'<!doctype html><title>fixture</title>'}));
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=6');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready);
  const button=page.locator(`[data-source-interactive="${id}"]`);
  await expect(button).toBeVisible();
  await expect(button).toHaveClass(/source-film-button/);
  await expect(button).toHaveText('ویدیو');
  await expect(button.locator('svg')).toBeVisible();
  expect(await button.evaluate(el=>getComputedStyle(el,'::after').animationName)).toBe('film-ripple');
  await button.click();
  await expect(page.locator('.source-film-navigation')).toBeVisible();
  await expect(page.locator('[data-return-slide]')).toBeVisible();
  await page.locator('[data-return-slide]').click();
  await expect.poll(()=>page.evaluate(()=>window.sourceSlideReader.page)).toBe(6);
  await button.click();
  await page.locator('.source-film-navigation button').click();
  await expect.poll(()=>page.evaluate(()=>window.sourceSlideReader.page)).toBe(13);
});
