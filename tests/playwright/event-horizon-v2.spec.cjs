const { test, expect } = require('@playwright/test');

for (const mode of ['normal', 'reduce', 'eco']) {
  test('Event Horizon navigation and tutor draft · ' + mode, async ({ page }) => {
    await page.setViewportSize({ width: mode === 'reduce' ? 390 : 1366, height: 768 });
    await page.emulateMedia({ reducedMotion: mode === 'reduce' ? 'reduce' : 'no-preference' });
    await page.goto('/03_KNOWLEDGE_GRAPH/index.html');
    await page.locator('.workspace-return').click();
    await expect(page).toHaveURL(/command-center\.html#learning$/);
    await expect(page.locator('#learning a[target="_blank"]')).toHaveCount(0);
    if (mode === 'eco') {
      const eco = page.locator('#eco');
      if (await eco.getAttribute('aria-pressed') !== 'true') await eco.click();
    }
    await page.locator('#learning [data-jump="learning"]').click();
    const topic = page.locator('#tutor-topic');
    await expect(topic).toBeFocused();
    await topic.fill('Ho ra máu');
    const universe = page.locator('.navlink[data-section="universe"]');
    if (await page.locator('#menu').isVisible()) await page.locator('#menu').click();
    await universe.click();
    await expect(page.locator('#universe')).toBeVisible();
    if (mode !== 'normal') await expect(page.locator('#universe')).toHaveCSS('animation-name', 'none');
    await page.goBack();
    await expect(topic).toBeVisible();
    await expect(topic).toHaveValue('Ho ra máu');
    await page.goForward();
    await expect(page.locator('#universe')).toBeVisible();
  });
}
