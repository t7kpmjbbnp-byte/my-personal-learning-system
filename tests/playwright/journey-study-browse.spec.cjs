const {test,expect}=require('@playwright/test');
const respiratory=['Ho và khạc đàm','Ho ra máu','Khó thở và kiểu thở','Đau ngực và tím','Khám thực thể','Màng phổi và đông đặc','Đỉnh phổi và trung thất','Kiến thức bổ trợ'];
const route='/03_KNOWLEDGE_GRAPH/journey.html';
for(const width of [320,1366])test('Sảnh opens all respiratory groups with a single local import '+width,async({page})=>{
 const errors=[],writes=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',r=>{
  if(!['GET','HEAD'].includes(r.request().method())){writes.push(r.request().method());return r.abort()}
  return r.request().url().startsWith('http://127.0.0.1:4173/')?r.continue():r.abort();
 });
 await page.setViewportSize({width,height:820});
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.goto(route);
 const hub=page.locator('#studyBrowse');
 await expect(hub.locator('button[data-find]')).toHaveCount(8);
 const rows=Array.from({length:144},(_,i)=>({id:'HH-'+String(i+1).padStart(3,'0'),topic:respiratory[i%8],stem:'Synthetic fixture '+(i+1),options:{A:'A',B:'B',C:'C',D:'D'}}));
 await hub.locator('#load').setInputFiles({name:'ho-hap-de.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(rows))});
 await expect(hub).toContainText('144 câu đã nạp');
 await expect(hub.locator('#load')).toHaveCount(0);
 for(let i=0;i<respiratory.length;i++){
  if(i){
   await page.locator('button[data-do=sat]').click();
   await page.locator('button[data-topic="'+i+'"]').click();
   await page.getByRole('button',{name:'Mở bài học'}).click();
  }else await hub.getByRole('button',{name:respiratory[i],exact:false}).click();
  await expect(page.locator('h1')).toHaveText(respiratory[i]);
  await expect(page.locator('#load')).toHaveCount(0);
  await page.getByRole('button',{name:'Làm 18 câu →'}).click();
  await expect(page.locator('.itemQ')).toHaveCount(18);
  await expect(page.locator('.itemQ').first()).toHaveAttribute('id',rows[i].id);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await page.locator('#back').click();
 }
 expect(errors).toEqual([]);
 expect(writes).toEqual([]);
});
test('CLS Tiêu hóa remains a separate catalog with private materials identified',async({page})=>{
 await page.goto(route);
 await page.locator('#studyCls summary').click();
 await expect(page.locator('#studyCls button[data-find]')).toHaveCount(11);
 await page.locator('#studyCls').getByRole('button',{name:'Dịch báng và SAAG',exact:true}).click();
 await expect(page.locator('h1')).toHaveText('Dịch báng và SAAG');
 await expect(page.locator('main')).toContainText('Học liệu riêng có trong gói ngoại tuyến');
});
