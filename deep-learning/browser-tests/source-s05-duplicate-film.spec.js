import {test,expect} from '@playwright/test';

test('covered slides show long films and no short-film buttons',async({page})=>{
  for(const [slide,id,old] of [[27,'s05-convolution-dialogue',['convolution','convolution-code']],
                                [48,'s05-pooling-dialogue',['pooling-s05p48']]]){
    await page.goto(`/deep-learning/terms/spring-2026/s05/slides/#page=${slide}`);
    await page.waitForFunction(()=>window.sourceSlideReader?.ready);
    await expect(page.locator(`[data-source-interactive="${id}"]`)).toBeVisible();
    for(const name of old)await expect(page.locator(`[data-source-interactive="${name}"]`)).toHaveCount(0);
  }
});

test('uncovered slides never show old short buttons',async({page})=>{
  const id='s05-convolution-dialogue';
  const film={id,session:'s05',title:'فیلم آزمایشی',pages:[27],video:`assets/media/${id}.mp4`,captions:`assets/media/${id}.fa.vtt`};
  await page.route('**/animations/approved-s05-films.json',route=>route.fulfill({json:{films:[film]}}));
  await page.route(`**/assets/media/${id}*`,route=>route.fulfill({status:200,body:''}));
  await page.goto('/deep-learning/terms/spring-2026/s05/slides/#page=28');
  await page.waitForFunction(()=>window.sourceSlideReader?.ready);
  await expect(page.getByRole('status').filter({hasText:'ویدیو در دسترس نیست'})).toBeVisible();
  await expect(page.locator('[data-source-interactive="convolution"]')).toHaveCount(0);
  await expect(page.locator('[data-source-interactive="convolution-code"]')).toHaveCount(0);
  await expect(page.locator(`[data-source-interactive="${id}"]`)).toHaveCount(0);
});

test('lesson four film control is unaffected',async({page})=>{
  const fixture=`<!doctype html><body data-reader-section="slides"><div class="reader-toolbar"></div>
    <button data-return-slide hidden></button><script id="source-reader-config" type="application/json">{"term":"spring-2026","session":"s04"}</script>
    <script>window.sourceSlideReader={page:27,pageCount:61,openTool:()=>{},goToSlide:()=>{}};</script>
    <script type="module" src="/deep-learning/assets/source-interactives.js"></script></body>`;
  await page.route('**/s04-ui-fixture',route=>route.fulfill({status:200,contentType:'text/html',body:fixture}));
  await page.goto('/deep-learning/s04-ui-fixture');
  await expect(page.locator('[data-source-interactive="s04-parity-dialogue"]')).toBeVisible();
});
