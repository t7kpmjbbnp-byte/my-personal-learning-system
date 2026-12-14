const {test,expect}=require('@playwright/test');
for(const width of [390,1366]){
 test('Choose a study topic and keep Tutor drafts at '+width,async({page})=>{
  await page.setViewportSize({width,height:800});
  if(width===390)await page.emulateMedia({reducedMotion:'reduce'});
  await page.goto('/03_KNOWLEDGE_GRAPH/command-center.html#learning');
  const box=page.locator('#study-browser'), field=page.locator('#tutor-topic');
  await expect(box.locator('details:visible')).toHaveCount(8);
  await expect(box.locator('output')).toHaveText('8 chuyên đề · 144 câu');
  await box.getByRole('button',{name:'Có hình hoặc sơ đồ'}).click();
  await expect(box.locator('details:visible')).toHaveCount(2);
  await expect(box.locator('output')).toHaveText('2 chuyên đề · 43 câu');
  const card=box.locator('details').filter({hasText:'Ho ra máu'});
  await card.locator('summary').press('Enter');
  await expect(card.locator('.study-files a')).toHaveCount(3);
  await expect(card.locator('.study-files a').first()).toHaveAttribute('href',/#hoc-lieu-ho-ra-mau-atlas$/);
  if(width===390)await expect(card.locator('.study-body')).toHaveCSS('animation-name','none');
  await card.getByText('Ôn với Tutor').click();
  await expect(field).toBeFocused();
  await expect(field).toHaveValue('Ho ra máu');
  await field.fill('Bản nháp');
  await card.getByText('Ôn với Tutor').click();
  await card.getByText('Giữ bản nháp').click();
  await expect(field).toHaveValue('Bản nháp');
  await card.getByText('Ôn với Tutor').click();
  await card.getByText('Thêm chủ đề').click();
  await expect(field).toHaveValue('Bản nháp\nHo ra máu');
  await card.getByText('Ôn với Tutor').click();
  await expect(field).toHaveValue('Bản nháp\nHo ra máu');
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 });
}