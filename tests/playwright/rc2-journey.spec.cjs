const {test,expect}=require('@playwright/test');
for(const width of [390,1366]) test('RC2 nine scenes, source import and return '+width,async({page})=>{
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.setViewportSize({width,height:800});
 await page.emulateMedia({reducedMotion:width===390?'reduce':'no-preference'});
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 const click=cmd=>page.locator('[data-do="'+cmd+'"]').click();
 for(let i=0;i<5;i++)await click('next');
 const names=await page.evaluate(()=>topics.slice());
 const bank=Array.from({length:144},(_,i)=>({id:'HH-'+String(i+1).padStart(3,'0'),topic:names[i%8],stem:'Fixture '+i,options:{A:'a',B:'b',C:'c',D:'d'}}));
 await page.locator('#load').setInputFiles({name:'fixture.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(bank))});
 await click('next');
 if(await page.locator('body').getAttribute('data-mode')==='3d'){
  await expect(page.locator('#thread')).toBeVisible();
  await expect(page.locator('#thread path')).toHaveAttribute('d',/^M/);
 }
 await page.locator('input[type=radio]').first().check();
 await page.locator('input[type=checkbox]').first().check();
 await click('review');
 await page.locator('#reason').fill('Lập luận thử');
 await click('summary');
 await expect(page.locator('#num')).toHaveText('09 / 09');
 await click('finish');
 await page.waitForFunction(()=>!sky||!sky.moving);
 await expect(page.locator('#thread')).toBeHidden();
 await expect(page.locator('[data-topic="1"]')).toHaveAttribute('aria-pressed','true');
 await click('next');await click('next');
 await expect(page.locator('input[type=radio]').first()).toBeChecked();
 await page.locator('#back').click();await click('sat');await click('universe');
 await expect(page.locator('#num')).toHaveText('03 / 09');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 expect(errors).toEqual([]);
});
for (const width of [390,1366]) test('RC2 live Three.js camera, same world, reduced motion and return '+width, async({page})=>{
 const errors=[];
 page.on('pageerror',err=>errors.push(err.message));
 page.on('console',msg=>{if(msg.type()==='error'&&msg.text().includes('THREE.WebGLProgram'))errors.push(msg.text())});
 await page.setViewportSize({width,height:800});
 await page.emulateMedia({reducedMotion:'no-preference'});
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 await expect(page.locator('body')).toHaveAttribute('data-mode','3d');
 const id=await page.evaluate(()=>[sky.world.uuid,sky.camera.uuid,sky.renderer.info.render.triangles]);
 // The entry lens is a shader on a plane. Check its pixels instead of counting a hidden picking sphere.
 expect(await page.evaluate(()=>{
  const gl=sky.renderer.getContext(),w=gl.drawingBufferWidth,h=gl.drawingBufferHeight;
  sky.renderer.render(sky.world,sky.camera);
  const row=new Uint8Array(w*4);
  gl.readPixels(0,Math.round(h*(innerWidth<=760?.724:.525)),w,1,gl.RGBA,gl.UNSIGNED_BYTE,row);
  let bright=0,dark=0;
  for(let i=0;i<row.length;i+=4){if(row[i]>95)bright++;if(row[i]<18)dark++}
  return bright>2&&dark>10&&gl.getError()===gl.NO_ERROR
 })).toBe(true);
 await page.locator('#marker').click();
 await page.waitForFunction(()=>!sky.moving);
 await page.locator('#marker').click();
 await page.waitForFunction(()=>!sky.moving);
 expect(await page.evaluate(()=>sky.renderer.info.render.triangles)).toBeGreaterThan(1000);
 await page.locator('#near').click();
 const zoom=await page.evaluate(()=>sky.views[2].zoom);
 expect(zoom).toBeGreaterThan(1);
 const zone=page.locator('#orbit-zone'),rect=await zone.boundingBox();
 await page.mouse.move(rect.x+30,rect.y+30);
 await page.mouse.down();
 await page.mouse.move(rect.x+55,rect.y+40,{steps:3});
 await page.mouse.up();
 const yaw=await page.evaluate(()=>sky.views[2].yaw);
 expect(yaw).not.toBe(0);
 await page.locator('#marker').click();
 await page.locator('#eco').click();
 expect(await page.evaluate(()=>sky.moving)).toBe(false);
 await page.locator('#marker').click();
 await page.locator('[data-topic="2"]').click();
 await page.locator('#marker').click();
 await expect(page.locator('h1')).toHaveText('Khó thở và kiểu thở');
 await page.locator('#back').click();
 await expect(page.locator('[data-topic="2"]')).toHaveAttribute('aria-pressed','true');
 await page.locator('[data-do=universe]').click();
 expect(await page.evaluate(()=>sky.views[2].yaw)).toBe(yaw);
 expect(await page.evaluate(()=>[sky.world.uuid,sky.camera.uuid,sky.views[2].zoom])).toEqual([id[0],id[1],zoom]);
 expect(errors).toEqual([]);
});
test('RC2 fallback stays navigable without WebGL', async({page})=>{
 await page.route('**/three-r149.min.js',r=>r.abort());
 await page.goto('/03_KNOWLEDGE_GRAPH/journey.html');
 await expect(page.locator('body')).toHaveAttribute('data-mode','2d');
 await page.locator('[data-do=next]').click();
 await expect(page.locator('h1')).toHaveText('Event Horizon');
});