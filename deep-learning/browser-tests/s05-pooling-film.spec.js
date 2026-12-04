import {test,expect} from '@playwright/test';

test('pooling reports an unavailable long video rather than showing the short one',async({page})=>{
 await page.route('**/animations/approved-s05-films.json',route=>route.fulfill({status:503,body:''}));
 await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=48');
 await expect(page.getByRole('status').filter({hasText:'ویدیو در دسترس نیست'})).toBeVisible();
 await expect(page.locator('[data-source-interactive="pooling-s05p48"]')).toHaveCount(0);
});
