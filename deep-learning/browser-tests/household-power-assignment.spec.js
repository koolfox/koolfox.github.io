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

test('household presentation contains navigable slides and source results', async ({ page, request }) => {
  await page.goto('/deep-learning/assignments/household-power/slides/');
  await expect(page.locator('.slide')).toHaveCount(50);
  await expect(page.locator('#position')).toHaveText('1 / 42');
  await page.getByRole('button', { name: 'بعدی' }).click();
  await expect(page.getByRole('heading', { name: 'تعریف مساله' })).toBeVisible();
  await page.goto('/deep-learning/assignments/household-power/slides/#slide=28');
  await expect(page.getByRole('heading', { name: 'نتیجه اجرای اول (۴۰ دوره، یک بذر)' })).toBeVisible();
  await expect(page.locator('.slide:not([hidden])')).toContainText('0.3568');
  const metrics = await (await request.get('/deep-learning/assignments/household-power/figures/metrics.json')).json();
  expect(metrics.selected_on_validation_mae).toBe('GRU');
  expect(metrics.metrics.GRU.mae_kw).toBeCloseTo(0.3567917943, 8);
  const improvement = 100 * (metrics.metrics.Persistence.mae_kw - metrics.metrics.GRU.mae_kw) / metrics.metrics.Persistence.mae_kw;
  expect(improvement).toBeCloseTo(8.2, 1);
  await expect(page.locator('.slide:not([hidden])')).toContainText('۸٫۲ درصد');
  const robust = await (await request.get('/deep-learning/assignments/household-power/figures/robustness.json')).json();
  expect(robust.runs).toHaveLength(5);
  const ext6 = await (await request.get('/deep-learning/assignments/household-power/figures/extensions_submeters.json')).json();
  expect(Object.keys(ext6.variants)).toHaveLength(2);
  expect(ext6.variants.I_L24_H1_power_submeters_calendar.window_counts).toEqual(metrics.window_counts);
  expect(robust.window_counts).toEqual(metrics.window_counts);
  await page.goto('/deep-learning/assignments/household-power/slides/#slide=29');
  await expect(page.locator('.slide:not([hidden])')).toContainText(robust.summary.GRU.test_mae_kw.mean.toFixed(4));
  await expect(page.locator('.slide:not([hidden]) .notes')).toBeHidden();
  await page.getByRole('button', { name: 'یادداشت ارایه' }).click();
  await expect(page.locator('.slide:not([hidden]) .notes')).toBeVisible();
  await expect(page.locator('.slide:not([hidden]) .notes .speak')).toBeVisible();
  await expect(page.locator('.slide:not([hidden]) .notes')).not.toContainText('چه بگویم');
  await expect(page.getByRole('button', { name: 'نمای ارایه دهنده' })).toBeVisible();
  await page.getByRole('button', { name: 'یادداشت ارایه' }).click();
  await expect(page.locator('.slide:not([hidden]) .notes')).toBeHidden();
  await page.goto('/deep-learning/assignments/household-power/slides/#slide=49');
  const full = page.locator('.slide:not([hidden]) .full-expl');
  await expect(full).toBeHidden();
  await page.locator('.slide:not([hidden])').getByRole('button', { name: 'توضیح کامل خط به خط این بخش' }).click();
  await expect(full).toBeVisible();
  await expect(full).toContainText('EarlyStopping');
  await expect(full.locator('.rationale dt').first()).toBeVisible();
  await page.goto('/deep-learning/assignments/household-power/slides/#slide=2');
  await page.locator('.slide:not([hidden]) .secnav').getByRole('button', { name: /نتایج/ }).click();
  await expect(page.locator('.slide:not([hidden]) .secnav [aria-current=true]')).toContainText('نتایج');
  await expect(page.locator('.slide:not([hidden]) h2')).toHaveText('نتایج در یک نگاه');
  await expect(page.locator('.slide .cite')).toHaveCount(52);
  await expect(page.locator('.slide .refs1 li')).toHaveCount(19);
  await expect(page.locator('.slide.divider h2')).toHaveCount(1);
  for (const n of [10, 27, 50]) {
    await page.goto('/deep-learning/assignments/household-power/slides/#slide=' + n);
    await expect(page.locator('.slide.divider')).toBeHidden();
  }
  await expect(page.locator('.slide img.figure')).toHaveCount(33);
  for (const name of ['test_predictions.png', 'validation_loss.png', 'cover.jpg', 'eda_daily_profile.png', 'eda_monthly.png', 'eda_autocorrelation.png', 'seed_spread.png', 'test_predictions_robust.png', 'validation_loss_robust.png', 'compare_lstm_gru.png', 'compare_validation_test.png', 'compare_first_rerun.png', 'ext_inputs_window.png', 'ext_horizon.png', 'data_window_example.png', 'data_one_day.png', 'data_distribution.png', 'data_hour_example.png', 'data_missing.png', 'data_split.png', 'data_sliding_windows.png', 'slide_parameters.png', 'slide_first_run_curves.png', 'slide_mae_rmse.png', 'slide_experiment_samples.png', 'slide_ext_mae.png', 'slide_horizon_heatmap.png', 'slide_improvement_ladder.png', 'slide_peak_hours.png', 'slide_season_mix.png', 'sub_energy_share.png', 'sub_by_hour.png', 'sub_by_month.png', 'sub_correlation.png', 'data_split.png']) {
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
  await page.goto('/deep-learning/assignments/household-power/slides/#slide=23');
  const slide = page.locator('.slide:not([hidden])');
  await expect(slide.getByRole('row', { name: /تابع زیان/ })).toContainText('MSE');
  await expect(slide.getByRole('row', { name: /بهینه ساز/ })).toContainText('Adam');
  await page.goto('/deep-learning/assignments/household-power/slides/#slide=13');
  await expect(page.locator('.slide:not([hidden])')).toContainText('تا فاصله زمانی ساعتها حفظ شود');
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

test('speaker notes page lists the spoken text of every main slide', async ({ page }) => {
  await page.goto('/deep-learning/assignments/household-power/notes/');
  await expect(page.locator('section')).toHaveCount(42);
  await expect(page.locator('#s1 p').first()).toContainText('حسام شینی');
});
