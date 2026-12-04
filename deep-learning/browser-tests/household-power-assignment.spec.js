import { test, expect } from '@playwright/test';

test('course links to the household power exercise and its notebook', async ({ page, request }) => {
  await page.goto('/deep-learning/terms/spring-2026/');
  const link = page.getByRole('link', { name: 'تمرین پیش بینی برق' });
  await expect(link).toBeVisible();
  await link.click();
  await expect(page.getByRole('heading', { name: 'تکلیف: پیش بینی توان برق خانه' })).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  const notebook = await request.get('/deep-learning/assignments/household-power/household-power.ipynb');
  expect(notebook.ok()).toBeTruthy();
  const content = await notebook.json();
  expect(content.nbformat).toBe(4);
  expect(content.cells.some(cell => cell.cell_type === 'code')).toBeTruthy();
  const kaggle = await request.get('/deep-learning/assignments/household-power/household-power-kaggle.ipynb');
  expect(kaggle.ok()).toBeTruthy();
  expect((await kaggle.json()).nbformat).toBe(4);
  await expect(page.getByRole('link', { name: 'نوتبوک شخصی Kaggle (خصوصی)' })).toHaveAttribute('href', 'https://www.kaggle.com/code/lakookoo/household-power-forecasting-lstm-and-gru');
});
