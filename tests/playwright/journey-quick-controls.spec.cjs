const {test,expect}=require('@playwright/test');
const route='/03_KNOWLEDGE_GRAPH/journey.html';
for(const width of [320,390,1366])test('Public journey search and browser fullscreen '+width,async({page})=>{
 const errors=[],writes=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',r=>{
  if(!['GET','HEAD'].includes(r.request().method())){writes.push(r.request().method());return r.abort()}
  return r.request().url().startsWith('http://127.0.0.1:4173/')?r.continue():r.abort();
 });
 await page.setViewportSize({width,height:820});await page.emulateMedia({reducedMotion:'reduce'});
 await page.goto(route);
 const full=page.locator('#fullscreen'),quick=page.locator('#quickfind'),dialog=page.locator('#quickbox');
 await expect(full).toBeVisible({timeout:3000});
 await full.click();
 await expect.poll(()=>page.evaluate(()=>document.fullscreenElement===document.documentElement)).toBe(true);
 await expect(full).toHaveAttribute('aria-pressed','true');
 await quick.click();
 await expect(dialog).toBeVisible();
 await page.keyboard.press('ArrowDown');
 await expect(dialog.locator('[aria-selected=true]')).toHaveCount(1);
 await page.keyboard.press('Escape');
 await expect(quick).toBeFocused();
 await page.keyboard.press('Control+k');
 await expect(dialog).toBeVisible();
 await page.locator('#quickQuery').fill('ho ra mau');
 await expect(page.locator('#quickResults mark').first()).toHaveText('Ho ra máu');
 await page.keyboard.press('Enter');
 await expect(page.locator('h1')).toHaveText('Ho ra máu');
 await expect(page.locator('#load')).toBeVisible();
 expect(await page.evaluate(()=>document.fullscreenElement===document.documentElement)).toBe(true);
 await full.click();
 await expect(full).toHaveAttribute('aria-pressed','false');
 await quick.click();
 await page.locator('#quickQuery').fill('kho hoc lieu');
 await page.keyboard.press('Enter');
 await expect(page.locator('#libPanel')).toHaveAttribute('open','');
 await expect(page.locator('#libQuery')).toBeFocused();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 expect(errors).toEqual([]);
 expect(writes).toEqual([]);
});
test('Public journey explains unavailable fullscreen without faking it', async({page})=>{
 await page.addInitScript(()=>Object.defineProperty(document,'fullscreenEnabled',{value:false}));
 await page.goto(route);
 await page.locator('#fullscreen').click();
 await expect(page.locator('#quickFeedback')).toContainText('F11');
 expect(await page.evaluate(()=>!!document.fullscreenElement)).toBe(false);
});
