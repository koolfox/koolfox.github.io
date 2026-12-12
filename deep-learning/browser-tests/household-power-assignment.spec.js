import { test, expect } from '@playwright/test';

test('course links to the household power exercise and its notebook', async ({ page, request }) => {
  await page.goto('/deep-learning/terms/spring-2026/');
  const link = page.getByRole('link', { name: 'تمرین پیش بینی برق' });
  await expect(link).toBeVisible();
  await link.click();
  await expect(page.getByRole('heading', { name: 'تکلیف: پیش بینی توان برق خانه' })).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await expect(page.getByRole('heading', { name: 'از مساله تا نتیجه' })).toBeVisible();
  await expect(page.getByText('چطور تمرین را ارایه کنیم')).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'برای ارایه', exact: true })).toHaveCount(0);
  const notebook = await request.get('/deep-learning/assignments/household-power/household-power.ipynb');
  expect(notebook.ok()).toBeTruthy();
  const content = await notebook.json();
  expect(content.nbformat).toBe(4);
  expect(content.cells.some(cell => cell.cell_type === 'code')).toBeTruthy();
  const kaggle = await request.get('/deep-learning/assignments/household-power/household-power-kaggle.ipynb');
  expect(kaggle.ok()).toBeTruthy();
  expect((await kaggle.json()).nbformat).toBe(4);
  await expect(page.getByRole('link', { name: 'نوتبوک شخصی Kaggle' })).toHaveAttribute('href', 'https://www.kaggle.com/code/hesumshani/household-power-forecasting-lstm-and-gru');
});

test('household presentation contains fifteen navigable slides and source results', async ({ page, request }) => {
  await page.goto('/deep-learning/assignments/household-power/slides/');
  await expect(page.locator('.slide')).toHaveCount(15);
  await expect(page.locator('#position')).toHaveText('1 / 15');
  await page.getByRole('button', { name: 'بعدی' }).click();
  await expect(page.getByRole('heading', { name: 'مساله پژوهش چیست؟' })).toBeVisible();
  await page.goto('/deep-learning/assignments/household-power/slides/#slide=10');
  await expect(page.getByRole('heading', { name: 'نتیجه روی مجموعه آزمون' })).toBeVisible();
  await expect(page.locator('.slide:not([hidden])')).toContainText('0.3568');
  const metrics = await (await request.get('/deep-learning/assignments/household-power/figures/metrics.json')).json();
  expect(metrics.selected_on_validation_mae).toBe('GRU');
  expect(metrics.metrics.GRU.mae_kw).toBeCloseTo(0.3567917943, 8);
  const improvement = 100 * (metrics.metrics.Persistence.mae_kw - metrics.metrics.GRU.mae_kw) / metrics.metrics.Persistence.mae_kw;
  expect(improvement).toBeCloseTo(8.2, 1);
  await expect(page.locator('.slide:not([hidden])')).toContainText('۸٫۲ درصد');
  for (const name of ['test_predictions.png', 'validation_loss.png', 'cover.jpg']) {
    expect((await request.get('/deep-learning/assignments/household-power/figures/' + name)).ok()).toBeTruthy();
  }
});

test('presentation uses the available desktop viewport', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.goto('/deep-learning/assignments/household-power/slides/');
  const bounds = await page.locator('.slide:not([hidden])').boundingBox();
  expect(bounds.width).toBeGreaterThanOrEqual(1278);
  expect(bounds.y + bounds.height).toBeGreaterThanOrEqual(718);
});

test('assignment presents the recorded test results and figures', async ({ page }) => {
  await page.goto('/deep-learning/assignments/household-power/');
  const results = page.locator('#results');
  await expect(results.getByRole('row', { name: /GRU/ })).toContainText('0.3568');
  await expect(results.getByRole('row', { name: /LSTM/ })).toContainText('0.5009');
  for (const figure of await results.locator('figure img').all()) {
    await figure.scrollIntoViewIfNeeded();
    await expect(figure).toHaveJSProperty('complete', true);
    await expect.poll(() => figure.evaluate(img => img.naturalWidth)).toBeGreaterThan(0);
  }
});

test('code walkthrough is available in the assignment and alongside slides', async ({ page, request }) => {
  await page.goto('/deep-learning/assignments/household-power/#code-guide');
  await expect(page.locator('#code-guide details')).toHaveCount(8);
  await page.locator('#part-5 summary').click();
  await expect(page.locator('#part-5')).toContainText('window');
  await expect(page.locator('#part-8')).toContainText('metrics.json');
  const notebook = await (await request.get('/deep-learning/assignments/household-power/household-power-kaggle.ipynb')).json();
  expect(notebook.cells.filter(cell => cell.cell_type === 'markdown' && cell.source.join('').includes('توضیح کد:'))).toHaveLength(7);
  await page.goto('/deep-learning/assignments/household-power/slides/');
  await page.getByRole('button', { name: 'توضیح کد' }).click();
  await expect(page.locator('#code-panel')).toBeVisible();
  await expect(page.frameLocator('#code-panel iframe').locator('#code-guide details')).toHaveCount(8);
  await page.getByRole('button', { name: 'بستن' }).click();
  await expect(page.locator('#code-panel')).toBeHidden();
});

test('Persian text and Latin notation keep their reading directions', async ({ page }) => {
  await page.goto('/deep-learning/assignments/household-power/');
  await expect(page.locator('.assignment-page p').first()).toHaveCSS('text-align', 'right');
  await expect(page.locator('.assignment-page pre').first()).toHaveCSS('direction', 'ltr');
  await expect(page.getByText('کد پنجره سازی چطور کار میکند؟')).toBeVisible();
  await expect(page.locator('.assignment-page bdi[dir="ltr"]').first()).toHaveCSS('direction', 'ltr');
  await page.goto('/deep-learning/assignments/household-power/slides/#slide=6');
  const slide = page.locator('.slide:not([hidden])');
  await expect(slide.getByRole('row', { name: /تابع زیان/ })).toContainText('MSE');
  await expect(slide.getByRole('row', { name: /بهینه ساز/ })).toContainText('Adam');
  await page.goto('/deep-learning/assignments/household-power/slides/#slide=4');
  await expect(page.locator('.slide:not([hidden])')).toContainText('مقدار ساعت ناقص گمشده میماند');
});

test('each code stage explains choices and alternatives', async ({ page }) => {
  await page.goto('/deep-learning/assignments/household-power/#code-guide');
  await expect(page.locator('#code-guide .rationale')).toHaveCount(8);
  for (let part = 1; part <= 8; part++) {
    await page.locator(`#part-${part} summary`).click();
    const rationale = page.locator(`#part-${part} .rationale`);
    await expect(rationale.locator('dt').first()).toBeVisible();
    await expect(rationale.locator('dt').first()).toHaveCSS('display', 'inline');
    await expect(rationale.locator('dd').first()).toHaveCSS('display', 'inline');
    await expect(rationale).toContainText('راه دیگر:');
  }
});
