const {test,expect}=require('@playwright/test');
const fs=require('node:fs/promises');
const {createHash}=require('node:crypto');

const journey='/03_KNOWLEDGE_GRAPH/journey.html';
const title='Ho và khạc đàm';
const questions=Array.from({length:144},(_,i)=>({id:'HH-'+String(i+1).padStart(3,'0'),stem:'Fixture '+(i+1),options:{A:'Một',B:'Hai',C:'Ba',D:'Bốn'}}));
const course={id:'noi',name:'Nội cơ sở',field:'Y khoa',system:'Lâm sàng',groups:[{id:'hh',name:'Hệ hô hấp',lessons:[{title,text:'Mẫu kiểm thử, không phải học liệu',questions:questions.slice(0,26)}]}]};
const keys={format:'ST-HH-8',items:questions.map((q,i)=>({...q,topic:title,proposal:'',why:'',issue:false,approved:i===1?'B':''}))};

for(const width of [1366,390]) test('Recovery: four groups, isolated retry and resume · '+width,async({browser,baseURL})=>{
 const errors=[];
 const contexts=[];
 const make=async()=> {
  const c=await browser.newContext({baseURL,viewport:{width,height:840},hasTouch:width<500,reducedMotion:'reduce',acceptDownloads:true});
  contexts.push(c);const p=await c.newPage();p.on('pageerror',err=>errors.push(err.message));return p
 };
 const open=async p=>{
  await p.goto(journey);await expect(p.locator('[data-direct6]')).toBeVisible();
  await expect(p.locator('#status')).not.toContainText('Đang mở nhật ký')
 };
 const act=(p,cmd)=>p.locator('[data-do="'+cmd+'"]').click();
 const upload=(p,id,x)=>p.locator(id).setInputFiles({name:'fixture.json',mimeType:'application/json',buffer:Buffer.isBuffer(x)?x:Buffer.from(JSON.stringify(x))});
 const download=async p=>{
  const d=p.waitForEvent('download');await p.locator('#export9').click();return fs.readFile(await (await d).path())
 };
 const preview=async(p,pkg,message)=>{await upload(p,'#inspect9',pkg);await expect(p.locator('#result9')).toContainText(message)};
 try{
  const a=await make(),b=await make();await open(a);
  await a.locator('[data-shelf=import]').click();
  await upload(a,'#files3',course);await a.locator('#form3 button.go').click();
  await expect(a.locator('#preview3')).toContainText('26 câu');
  await a.locator('#save3').click();await expect(a.locator('h1')).toHaveText('Hành tinh');await open(a);
  await act(a,'review8');await upload(a,'#in8',keys);await expect(a.locator('#msg8')).toContainText('Đã nhận phiếu');await a.locator('#close3').click();
  await a.locator('[data-shelf=note]').click();await a.locator('#nc').selectOption({label:'Nội cơ sở'});await a.locator('#nl').selectOption({label:title});
  await a.locator('#nb').fill('Ghi chú mẫu');await a.locator('#noteForm button.go').click();await a.locator('#confirm3').click();
  await expect(a.locator('#notes3')).toContainText('Ghi chép của tôi');
  await act(a,'study');await expect(a.locator('#status')).toContainText('Đã lưu trên máy');await act(a,'next');
  await a.locator('#HH-002 input[value=B]').check();await a.locator('#HH-002 [data-flag]').check();
  await act(a,'review');await a.locator('#reason').fill('Lập luận cần giữ');await act(a,'summary');await expect(a.locator('h1')).toHaveText('Tổng kết');
  await open(a);await act(a,'recovery9');const raw=await download(a),bundle=JSON.parse(raw);
  expect(Object.keys(bundle.parts)).toEqual(['warehouse','ledger','drafts','approvals']);
  expect(bundle.parts.ledger.data.events).toHaveLength(2);expect(bundle.parts.drafts.data.quizzes).toHaveLength(1);
  await open(b);await act(b,'recovery9');
  const bad=structuredClone(bundle);bad.parts.warehouse.data.notes=[];
  await preview(b,bad,'Mã kiểm tra không khớp');await expect(b.locator('#apply9')).toHaveCount(0);
  const wrong=structuredClone(bundle);wrong.parts.drafts.data.quizzes[0].snapshot.signature='0.0';
  wrong.parts.drafts.sha256=createHash('sha256').update(JSON.stringify(wrong.parts.drafts.data)).digest('hex');
  await preview(b,wrong,'Nháp không khớp');await expect(b.locator('#apply9')).toHaveCount(0);
  await preview(b,raw,'2 sự kiện');
  await b.evaluate(()=>{const original=IDBDatabase.prototype.transaction;
   IDBDatabase.prototype.transaction=function(names,mode){
    if(this.name.startsWith('sach-troi-rc8@')&&mode==='readwrite'){IDBDatabase.prototype.transaction=original;throw Error('Fixture: lỗi ghi nhật ký')}
    return original.call(this,names,mode)
   }
  });
  await b.locator('#apply9').click();await expect(b.locator('#result9')).toContainText('Fixture: lỗi ghi nhật ký');await expect(b.locator('#open9')).toHaveCount(0);
  expect(await b.evaluate(()=>Object.keys(localStorage).filter(k=>k.startsWith('st-recovery-copy-v1@')))).toEqual([]);
  await preview(b,raw,'2 sự kiện');await b.locator('#apply9').click();
  const link=b.locator('#open9');await expect(link).toBeVisible();const href=await link.getAttribute('href');await link.click();
  await expect(b).toHaveURL(/st-profile=/);await act(b,'recovery9');
  expect(JSON.parse(await download(b)).parts).toEqual(bundle.parts);
  await b.locator('#close3').click();await b.locator('#resume > summary').click();await b.locator('[data-resume="0,0,0"]').click();
  await expect(b.locator('h1')).toHaveText('Tổng kết');await expect(b.locator('main')).toContainText('1/1 đúng');
  await act(b,'quiz');await expect(b.locator('#HH-002 input[value=B]')).toBeChecked();await expect(b.locator('#HH-002 [data-flag]')).toBeChecked();
  await open(b);await act(b,'recovery9');expect(JSON.parse(await download(b)).parts.ledger.data.events).toHaveLength(0);
  await preview(b,raw,'Đã nhập bản này');await expect(b.locator('#open9')).toHaveAttribute('href',href);
  expect(JSON.parse(await download(a)).parts).toEqual(bundle.parts);
  expect(errors).toEqual([]);
 }finally{for(const c of contexts)await c.close()}
});
