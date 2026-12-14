const {test,expect}=require('@playwright/test');
for (const width of [390,1366]) test('RC3 catalog, recall and draft isolation '+width,async({page})=>{
 const errors=[];page.on('pageerror',err=>errors.push(err.message));
 await page.setViewportSize({width,height:800});
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 const act=cmd=>page.locator('[data-do="'+cmd+'"]').click();
 for(const mode of ['cinema','eco','balanced'])await page.selectOption('#quality',mode);
 await act('next');await act('next');
 await expect(page.locator('[data-course]')).toHaveCount(3);
 await page.locator('#lookup').fill('saag');await page.locator('#lookup').press('Enter');
 await expect(page.locator('h1')).toHaveText('Dịch báng và SAAG');
 await page.locator('#memo').fill('CLS');
 await act('jump');await expect(page.locator('#memo')).toHaveValue('');
 await act('undoJump');await expect(page.locator('#memo')).toHaveValue('CLS');
 await page.locator('#to-map').click();
 await page.locator('[data-course="2"]').click();await act('next');
 await expect(page.locator('h1')).toHaveText('Tiền lâm sàng 2');
 await page.locator('[data-group="1"]').click();await act('next');
 await page.locator('[data-topic="1"]').click();await act('next');
 await expect(page.locator('#memo')).toHaveValue('');
 await page.locator('#memo').fill('OSCE');await act('next');
 await page.locator('#recall').fill('Fixture');await act('recall');
 await page.locator('#reason').fill('Corrections');await act('summary');await act('finish');
 await expect(page.locator('[data-topic="1"]')).toHaveAttribute('aria-pressed','true');
 await act('universe');await page.locator('#lookup').fill('saag');await page.locator('#lookup').press('Enter');
 await expect(page.locator('#memo')).toHaveValue('CLS');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 expect(errors).toEqual([]);
});
for (const width of [390,1366]) test('RC4.2 galaxy, system, planet and return '+width,async({page})=>{
 const errors=[];
 page.on('pageerror',err=>errors.push(err.message));
 page.on('console',msg=>{if(/Shader Error|VALIDATE_STATUS|shader is not compiled/i.test(msg.text()))errors.push(msg.text())});
 await page.setViewportSize({width,height:800});
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 const click=selector=>page.locator(selector).click();
 await click('[data-do="next"]');await click('[data-do="next"]');
 await click('[data-depth="2"]');
 await expect(page.locator('[data-branch]')).toHaveCount(1);
 await expect(page.locator('[data-branch]')).toContainText('Y khoa');
 await click('[data-branch="0"]');
 await expect(page.locator('[data-branch]')).toHaveCount(3);
 await click('[data-branch="1"]');
 await expect(page.locator('[data-course]')).toHaveCount(1);
 await expect(page.locator('[data-course]')).toContainText('CLS Tiêu hóa');
 await click('[data-do="next"]');
 await expect(page.locator('h1')).toHaveText('CLS Tiêu hóa');
 await click('#back');await click('#back');
 await expect(page.locator('[data-branch]')).toHaveCount(3);
 await click('#back');
 await expect(page.locator('[data-branch]')).toHaveCount(1);
 await click('#back');
 await expect(page.locator('[data-course]')).toHaveCount(3);
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 expect(errors).toEqual([]);
});

test('RC5 isolated evidence, reload, review and legacy preservation',async({page})=>{
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 const click=selector=>page.locator(selector).click();
 const act=cmd=>click('[data-do="'+cmd+'"]');
 const lesson=async()=>{await act('next');await act('next');await click('[data-course="2"]');await act('next');await act('next');await act('next')};
 await page.evaluate(()=>localStorage.setItem('sach_troi_universe_v1','fixture'));
 await lesson();await act('study');await act('next');
 await page.locator('#recall').fill('isolated fixture response');await act('recall');await act('summary');
 await expect(page.locator('.meter .lit')).toHaveCount(0);
 await click('summary:has-text("Ghi kết quả đánh giá")');
 await page.locator('#method').fill('oral');await page.locator('#judge').fill('test fixture today');
 await page.locator('#proof').fill('independent evidence for fixture');
 await act('pass');await expect(page.locator('.meter .lit')).toHaveCount(0);
 await page.locator('#verify').check();await act('pass');
 await expect(page.locator('.meter .lit')).toHaveCount(1);
 await act('finish');await expect(page.locator('.meter .lit')).toHaveCount(1);
 await page.reload();await lesson();await expect(page.locator('.meter .lit')).toHaveCount(1);
 page.on('dialog',dialog=>dialog.accept());
 for(let i=0;i<4;i++){await click('summary:has-text("Ôn nhớ và điều chỉnh lịch")');await act('forget')}
 await expect(page.locator('aside.light')).toContainText('Cần học lại');
 expect(await page.evaluate(()=>localStorage.getItem('sach_troi_universe_v1'))).toBe('fixture');
});

for(const width of [390,1366])test('RC5.2 quiz resume and feedback, keyboard and jump '+width,async({page})=>{
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.setViewportSize({width,height:800});
 await page.emulateMedia({reducedMotion:width===390?'reduce':'no-preference'});
 const fixture={tests:{cls:Array.from({length:6},(_,i)=>({id:'Q'+i,stem:'Câu kiểm thử '+i,options:{A:'A1',B:'B2',C:'C3',D:'D4'}}))}};
 await page.route('**/journey.html',async route=>{
  const response=await route.fetch();
  await route.fulfill({response,body:(await response.text()).replace('/*PRIVATE*/null',JSON.stringify(fixture))});
 });
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 const act=cmd=>page.locator('[data-do="'+cmd+'"]').click();
 await act('next');await act('next');await page.locator('[data-course="1"]').click();
 await act('next');await act('next');await act('next');await act('next');
 const a=page.locator('#Q0 input[value="A"]'),b=page.locator('#Q0 input[value="B"]');
 await a.check();await expect(a).toBeChecked();await a.press('ArrowDown');await expect(b).toBeChecked();
 await expect(page.locator('#count')).toHaveText('1 / 6 đã chọn');
 await expect(page.locator('#Q0 input[type=radio]:checked')).toHaveCount(1);
 await page.locator('#Q0 input[type=checkbox]').check();await expect(page.locator('[data-do=flagged]')).toContainText('1');
 await act('blank');await expect(page.locator('#Q1')).toBeFocused();
 await act('flagged');await expect(page.locator('#Q0')).toBeFocused();
 if(width===390)expect(await page.locator('.answer').first().evaluate(el=>getComputedStyle(el).transitionDuration)).toBe('0s');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 await act('grid');await page.locator('[data-mode-q="flag"]').click();
 await expect(page.locator('#tiles button')).toHaveCount(1);
 await page.locator('[data-mode-q="all"]').click();await page.locator('#findQ').fill('kiem thu 4');
 await expect(page.locator('#tiles button')).toHaveCount(1);
 await page.locator('#findQ').press('Enter');await expect(page.locator('#Q4')).toBeFocused();
 await page.reload();await page.locator('[id=resume] summary').click();await page.locator('[data-resume]').click();
 await expect(b).toBeChecked();await expect(page.locator('#Q0 input[type=checkbox]')).toBeChecked();
 await expect(page.locator('#Q4')).toBeFocused();
 await act('review');await expect(page.locator('h1')).toHaveText('Socratic Tutor');
 await page.locator('#reason').fill('Tutor draft');await page.reload();
 await page.locator('#resume summary').click();await page.locator('[data-resume]').click();
 await expect(page.locator('#reason')).toHaveValue('Tutor draft');
 expect(await page.evaluate(()=>localStorage.getItem('sach_troi_rc5_events_v1'))).toBeNull();
 await expect(page.locator('input[value="B"]')).toBeChecked();
 await page.locator('#back').click();await expect(b).toBeChecked();
 expect(errors).toEqual([]);
});

for(const width of [390,1366])test('RC5.3 review week and filtered question return '+width,async({page})=>{
 const errors=[];page.on('pageerror',err=>errors.push(err.message));
 await page.setViewportSize({width,height:800});
 await page.emulateMedia({reducedMotion:'reduce'});
 const fixture={tests:{cls:['Q1','Q2','Q3'].map(id=>({id,stem:'Fixture '+id,options:{A:'one',B:'two',C:'three',D:'four'}}))},keys:{cls:{Q1:'B',Q2:'C',Q3:'A'}}};
 await page.route('**/journey.html',async route=>{
  const response=await route.fetch();
  await route.fulfill({response,body:(await response.text()).replace('/*PRIVATE*/null',JSON.stringify(fixture))});
 });
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 const click=selector=>page.locator(selector).click();
 const act=cmd=>click('[data-do="'+cmd+'"]');
 await act('next');await act('next');await click('[data-course="1"]');
 await act('next');await act('next');await act('next');await act('study');await act('next');
 await page.locator('#Q1 input[value="A"]').check();await page.locator('#Q1 input[type=checkbox]').check();
 await page.locator('#Q2 input[value="C"]').check();
 await act('review');await act('summary');await act('finish');await act('universe');
 await click('#queue summary');await expect(page.locator('[data-day]')).toHaveCount(9);
 await expect(page.locator('[data-open-q]')).toHaveCount(2);
 await click('[data-issue="wrong"]');await expect(page.locator('[data-open-q]')).toHaveCount(1);
 await click('[data-open-q]');await expect(page.locator('#Q1')).toBeFocused();
 await click('#back');await expect(page.locator('#queue')).toHaveAttribute('open','');
 await click('[data-issue="blank"]');await expect(page.locator('[data-open-q]')).toContainText('Q3');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 expect(await page.evaluate(()=>JSON.parse(localStorage.getItem('sach_troi_rc5_events_v1')).length)).toBe(2);
 expect(errors).toEqual([]);
});

test('RC5.4 two independent attempts, source gating, keywords, cinema and music',async({page})=>{
 const errors=[];page.on('pageerror',err=>errors.push(err.message));
 page.on('console',msg=>{if(/Shader Error|VALIDATE_STATUS|shader is not compiled/i.test(msg.text()))errors.push(msg.text())});
 await page.setViewportSize({width:1366,height:768});
 await page.emulateMedia({reducedMotion:'reduce'});
 const fixture={tests:{cls:[{id:'Q1',stem:'Fixture',options:{A:'one',B:'two',C:'three',D:'four'}}]},keys:{cls:{Q1:'B'}}};
 await page.route('**/journey.html',async route=>{
  const response=await route.fetch();await route.fulfill({response,body:(await response.text()).replace('/*PRIVATE*/null',JSON.stringify(fixture))});
 });
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 const click=s=>page.locator(s).click(),act=cmd=>click('[data-do="'+cmd+'"]');
 await page.selectOption('#quality','cinema');await expect(page.locator('#status')).toContainText('Điện ảnh');
 await click('#sound');await expect(page.locator('#soundToggle')).toHaveText('Phát');
 await click('#soundToggle');await expect(page.locator('#soundToggle')).toHaveText('Dừng');
 await click('#soundToggle');await click('#musicClose');
 await act('next');await act('next');await click('[data-course="1"]');await act('next');await act('next');await act('next');await act('next');
 await page.locator('#Q1 input[value="A"]').check();await act('review');
 await page.selectOption('#cause','1');await page.fill('#keyword','TEST-TAG');
 await page.fill('#reason','first idea');await act('probe');
 await expect(page.locator('.coach')).not.toContainText('Đáp án nguồn');
 await page.fill('#reason','first idea');await act('probe');await expect(page.locator('#tip')).toContainText('mới');
 await page.fill('#reason','second idea');await act('probe');await expect(page.locator('.coach')).toContainText('Đáp án nguồn · B');
 await act('summary');await expect(page.locator('main')).toContainText('TEST-TAG');await expect(page.locator('main')).toContainText('Đọc sai yêu cầu');
 await act('finish');await act('next');await expect(page.locator('main')).toContainText('Từ khóa và lỗi lần trước');
 expect(errors).toEqual([]);
});

test('RC6 delayed course bundles, capped cache and read-only Universe bridge',async({page})=>{
 const loads=[],errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.emulateMedia({reducedMotion:'reduce'});
 const state={version:1,topics:{'cls.function.dau-an-u':{level:4,studied:true},other:{level:3}}};
 await page.addInitScript(s=>{
  localStorage.setItem('sach_troi_universe_v1',JSON.stringify(s));
  window.ST_CATALOG=['noi','cls','tls'].map((id,i)=>({id,name:'Course '+id,revision:'1',field:'Y khoa',system:'System '+i,color:'#ffbf88',groups:[{id:'fixture',name:'Test group',lessons:[i===1?'Dấu ấn u':'Lesson '+id],pages:[[]]}]}));
 },state);
 await page.route('**/courses/*/content.js',async route=>{
  const id=route.request().url().split('/').at(-2);loads.push(id);
  const bundle={id,revision:'1',schema:1,data:{lessons:{fixture:['Content '+id]}}};
  await route.fulfill({contentType:'application/javascript',body:'document.currentScript.bundle='+JSON.stringify(bundle)});
 });
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 const click=s=>page.locator(s).click(),act=c=>click('[data-do="'+c+'"]');
 await act('next');await act('next');expect(loads).toEqual([]);
 await click('#libPanel > summary');await page.fill('#libQuery','Course cls');
 await click('[data-lib="check"]');await expect(page.locator('#libRows')).toContainText('Đã kiểm tra 1 bài');
 expect(loads.splice(0)).toEqual(['cls']);await click('#libPanel > summary');
 await click('#universePanel > summary');
 await expect(page.locator('#universePanel')).toContainText('1 / 2');
 await click('#universePanel [data-find]');
 await expect(page.locator('#uLesson')).toContainText('4/5');
 await expect(page.locator('main')).toContainText('Content cls');
 await click('#to-map');
 await click('#universePanel > summary');
 await page.locator('#universeFile').setInputFiles({name:'test.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({format:'SACH_TROI_BACKUP',backupVersion:2,data:{version:1,topics:{'cls.function.dau-an-u':{level:2}}}}))});
 await expect(page.locator('#universePanel')).toContainText('2/5');
 for(const i of [0,2,1]){
  await click('[data-course="'+i+'"]');await act('next');await act('next');await act('next');
  await expect(page.locator('main')).toContainText('Content '+['noi','cls','tls'][i]);await click('#to-map')
 }
 expect(loads).toEqual(['cls','noi','tls','cls']);
 expect(await page.evaluate(()=>JSON.parse(localStorage.getItem('sach_troi_universe_v1')))).toEqual(state);
 expect(errors).toEqual([]);
});

test('RC6.1 isolated native Universe study round trip',async({page})=>{
 test.setTimeout(60000);
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.route('**/*',route=>{
  const url=new URL(route.request().url());
  if(['localhost','127.0.0.1','[::1]'].includes(url.hostname))return route.continue();
  return route.fulfill({status:503,contentType:'application/json',body:'{}'})
 });
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 const click=s=>page.locator(s).click(),act=c=>click('[data-do="'+c+'"]');
 await act('next');await act('next');
 await page.locator('#lookup').fill('dau an u');await page.locator('#lookup').press('Enter');await act('study');await click('#to-map');
 await click('#universePanel > summary');await click('#handoff summary');
 await page.locator('[data-sync-id]').first().check();
 const wait=page.waitForEvent('download');await act('exportStudy');
 const transfer=await (await wait).path();
 await page.evaluate(()=>{localStorage.setItem('sach_troi_session','isolated-fixture');localStorage.setItem('sach_troi_universe_v1',JSON.stringify({version:1,topics:{'cls.function.dau-an-u':{level:2,history:['existing'],studied:false}}}))});
 await page.goto('/03_KNOWLEDGE_GRAPH/universe.html');
 await page.locator('#rcInbox').evaluate(box=>box.open=true);
 await page.locator('#rcInput').setInputFiles(transfer);
 await expect(page.locator('#rcPending button:not([data-rc-check])')).toHaveCount(1);
 page.once('dialog',dialog=>dialog.accept());
 await page.locator('#rcPending button:not([data-rc-check])').evaluate(b=>b.click());
 await expect(page.locator('#rcMessage')).toContainText('Đã lưu trên máy');
 await page.locator('#rcInput').setInputFiles(transfer);
 await expect(page.locator('#rcPending button:not([data-rc-check])')).toBeDisabled();
 const item=await page.evaluate(()=>JSON.parse(localStorage.getItem('sach_troi_universe_v1')).topics['cls.function.dau-an-u']);
 expect(item.studied).toBe(true);expect(item.level).toBe(2);expect(item.events.length).toBe(1);expect(item.history[0]).toBe('existing');
 const verify=async(rows,msg)=>{
  await page.route('**/v1/events?*',route=>route.fulfill({status:200,contentType:'application/json',body:JSON.stringify({events:rows,hasMore:false})}),{times:1});
  await page.locator('[data-rc-check]').evaluate(b=>b.click());
  await expect(page.locator('#rcMessage')).toContainText(msg);
 };
 const evt=item.events[0];
 await verify([],'chưa có sự kiện');
 await verify([{eventId:evt.eventId,payload:{appEvent:{...evt,type:'other'}}}],'khác bản');
 await verify([{eventId:evt.eventId,payload:{appEvent:evt}}],'đã xác nhận');
 expect(await page.evaluate(()=>JSON.parse(localStorage.getItem('sach_troi_universe_v1')).topics['cls.function.dau-an-u'].events.length)).toBe(1);
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');await act('next');await act('next');
 await expect(page.locator('#universePanel')).toContainText('Đã học');
});
test('RC6.2 rendered flight timing',async({page},info)=>{
 test.setTimeout(95000);
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 page.on('console',msg=>{if(/Shader Error|VALIDATE_STATUS|shader is not compiled/i.test(msg.text()))errors.push(msg.text())});
 await page.setViewportSize({width:1366,height:768});
 await page.emulateMedia({reducedMotion:'no-preference'});
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 const mode=await page.locator('body').getAttribute('data-mode');
 console.log('RC61-RENDER',mode,await page.evaluate(()=>{const gl=document.querySelector('#sky').getContext('webgl2')||document.querySelector('#sky').getContext('webgl');const ext=gl?.getExtension('WEBGL_debug_renderer_info');return ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'unknown'}));
 expect(mode).toBe('3d');
 for(const q of ['balanced','eco']){
  await page.selectOption('#quality',q);
  for(const step of [1,2,3,4,5]){
   await page.locator('[data-do="next"]').click();
   await page.waitForFunction(n=>metrics[0]?.to===n+1,step,{timeout:12000});
   console.log('RC61-FRAME',JSON.stringify(await page.evaluate(()=>metrics[0])));
   if(q==='balanced'&&[2,4].includes(step))await info.attach('screen-'+step,{body:await page.screenshot(),contentType:'image/png'})
  }
  await page.locator('[data-do="next"]').click();
  await page.locator('#recall').fill('Test recall');
  await page.locator('[data-do="recall"]').click();
  await expect(page.locator('#reason')).toBeVisible();
  await page.locator('#reason').fill('Test explanation');
  await page.locator('[data-do="summary"]').click();
  await expect(page.locator('h1')).toHaveText('Tổng kết');
  await page.locator('[data-do="finish"]').click();
  await page.waitForFunction(()=>metrics[0]?.from===9&&metrics[0]?.to===5);
  console.log('RC61-FRAME',JSON.stringify(await page.evaluate(()=>metrics[0])));
  await page.locator('[data-do="universe"]').click();
  await page.waitForFunction(()=>metrics[0]?.from===5&&metrics[0]?.to===3);
  console.log('RC61-FRAME',JSON.stringify(await page.evaluate(()=>metrics[0])));
  await page.locator('#perf summary').click();
  const download=page.waitForEvent('download');await page.locator('[data-do="exportMetrics"]').click();
  expect((await download).suggestedFilename()).toBe('RC7-frames.json');
  if(q==='balanced')await page.reload()
 }
 expect(errors).toEqual([]);
});

test('RC7 inventory, OCR source flags, direct question and invalid restore',async({page})=>{
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.emulateMedia({reducedMotion:'reduce'});
 const rows=[1,2].map(n=>({id:'HH-00'+n,topic:'Topic',stem:'Fixture '+n,source_status:n===1?'review_required':'ocr_normalized',options:{A:'a',B:'b',C:'c',D:n===1?'[OCR không đọc được]':'d'}}));
 let h=2166136261;for(const c of JSON.stringify(rows.map(q=>[q.id,q.stem,q.options])))h=Math.imul(h^c.charCodeAt(0),16777619);
 const data={rows},revision=require('node:crypto').createHash('sha256').update(JSON.stringify(data)).digest('hex').slice(0,16);
 const catalog=[{id:'noi',revision,color:'#ffbf88',name:'Fixture',field:'Example',system:'Example',groups:[{id:'hh',name:'Group',lessons:['Topic'],pages:[]}],quizIndex:[[{ids:rows.map(q=>q.id),hash:String(h>>>0),scored:false}]]}];
 await page.addInitScript(c=>window.ST_CATALOG=c,catalog);
 let mismatch=true;
 await page.route('**/courses/noi/content.js',route=>route.fulfill({contentType:'application/javascript',body:'document.currentScript.bundle='+JSON.stringify({schema:1,id:'noi',revision,data:mismatch?{...data,bad:true}:data})}));
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 const click=s=>page.locator(s).click();
 await click('[data-do="next"]');await click('[data-do="next"]');
 await click('#libPanel > summary');await click('#scanAll');
 await expect(page.locator('.libProgress')).toContainText('1 lỗi gói');mismatch=false;
 await click('#scanAll');await expect(page.locator('.libProgress')).toContainText('0 lỗi gói');
 await expect(page.locator('#libRows')).toContainText('1 câu cần đối chiếu');
 await click('#libPanel > summary');await click('#queue > summary');
 const file=events=>({name:'RC.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({format:'ST_RC5_1',events}))});
 const e={id:JSON.stringify(['noi','hh','Topic']),at:Date.now()-1000,kind:'practice',note:'Fixture',by:'',method:''};
 await page.locator('#restore').setInputFiles(file([{...e,tutor:{items:[null],tags:[]}}]));
 await expect(page.locator('#status')).toContainText('Chưa khôi phục');
 expect(await page.evaluate(()=>localStorage.getItem('sach_troi_rc5_events_v1'))).toBeNull();
 await page.locator('#restore').setInputFiles(file([e]));await click('[data-do="restoreNow"]');
 await page.fill('#lookup','HH1');await page.locator('#lookup').press('Enter');
 await expect(page.locator('#HH-001')).toBeFocused();
 await expect(page.locator('#HH-001 input[value="D"]')).toBeDisabled();
 await expect(page.locator('.sourceWarning')).toHaveCount(1);
 await click('[data-do="grid"]');await click('[data-mode-q="source"]');
 await expect(page.locator('#tiles button')).toHaveCount(1);
 expect(errors).toEqual([]);
});
