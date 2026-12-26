import { test, expect } from '@playwright/test';

const deck = '/structural-bioinformatics/assets/research-teaser.fa.html';
const SLIDES = 38;
const SLIDE_COUNT_FA = SLIDES.toLocaleString('fa-IR');
const REFERENCES = 20;

test('the classroom deck fits, keeps citations with their text and prints every slide', async ({ page }) => {
  test.setTimeout(120000);
  await page.goto(deck);
  await expect(page.locator('main article')).toHaveCount(SLIDES);
  await page.evaluate(async () => {
    await document.fonts.ready;
    await Promise.all(Array.from(document.images, image => image.decode()));
  });
  expect(await page.evaluate(() => Array.from(document.fonts).some(font =>
    font.family === 'Vazirmatn' && font.status === 'loaded'))).toBe(true);

  for (const [width, height] of [[1366, 768], [1920, 1080], [390, 844]]) {
    await page.setViewportSize({ width, height });
    await page.keyboard.press('Home');
    for (let i = 1; i <= SLIDES; ++i) {
      if (i > 1) await page.keyboard.press('ArrowLeft');
      const slide = page.locator('article.active');
      await expect(slide).toHaveAttribute('id', 's' + i);
      if (i === 1) await expect(slide.locator('footer')).toHaveCount(0);
      else await expect(slide.locator('.deck-number')).toHaveText(i.toLocaleString('fa-IR') + ' / ' + SLIDE_COUNT_FA);
      const issues = await slide.evaluate(s => {
        const issues = [];
        const main = s.closest('main');
        const rect = el => el.getBoundingClientRect();
        if (main.scrollWidth > main.clientWidth + 1 || document.documentElement.scrollWidth > innerWidth + 1)
          issues.push('horizontal overflow');
        if (innerWidth > 740 && (rect(s).top < -1 || rect(s).bottom > rect(document.querySelector('nav')).top + 1))
          issues.push('presentation exceeds viewport');
        const body = s.querySelector('.body');
        if (body) {
          for (const child of body.querySelectorAll('p,table,figure,li,.plan,.trail,.stats,.status')) {
            if (rect(child).bottom > rect(body).bottom + 2 || rect(child).top < rect(body).top - 2)
              issues.push('outside body: ' + child.tagName);
          }
        }
        for (const cite of s.querySelectorAll('sup')) {
          if (getComputedStyle(cite.parentElement).whiteSpace !== 'nowrap')
            issues.push('citation can wrap alone');
        }
        if (innerWidth > 740) {
          const foot = s.querySelector('footer');
          if (foot && rect(foot).bottom > rect(s).bottom + 1) issues.push('footer clipped');
          for (const image of s.querySelectorAll('img')) {
            if (!image.complete || image.naturalWidth < 50) issues.push('image not loaded');
          }
        }
        return issues;
      });
      expect(issues, 'slide ' + i + ' at width ' + width).toEqual([]);
    }
  }
  await page.setViewportSize({ width: 1280, height: 768 });
  await page.emulateMedia({ media: 'print' });
  await expect(page.locator('article:visible')).toHaveCount(SLIDES);
  await expect(page.locator('nav')).toBeHidden();
});

test('each source opens the correct reference and returns to the original slide', async ({ page }) => {
  await page.goto(deck);
  for (let i = 1; i <= REFERENCES; i++) {
    const cite = page.locator('sup a[href="#ref-' + i + '"]').first();
    const slide = await cite.evaluate(a => a.closest('article').id.slice(1));
    await page.goto(deck + '#slide=' + slide);
    await cite.click();
    await expect(page.locator('#ref-' + i)).toBeFocused();
    await expect(page.locator('#ref-' + i + ' a')).toHaveAttribute('href', /^https:\/\//);
    await page.locator('#refs').click();
    await expect(cite).toBeFocused();
    await expect(page.locator('article.active')).toHaveAttribute('id', 's' + slide);
  }
});
