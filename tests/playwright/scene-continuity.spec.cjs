const { test, expect } = require("@playwright/test");

for (const reduced of [false, true]) {
 test("V2 round trip restores viewpoint and selection, reduced=" + reduced, async ({page}) => {
  const errors=[];
  page.on("pageerror",error=>errors.push(error.message));
  await page.emulateMedia({reducedMotion:reduced?"reduce":"no-preference"});
  await page.addInitScript(()=>localStorage.setItem("sach_troi_session","playwright-smoke-only"));
  await page.goto("/03_KNOWLEDGE_GRAPH/universe.html");
  const view=page.locator("#universeView");
  await expect(view).toHaveClass(/universe-3d-ready/);
  const first=await page.evaluate(()=>{
   const galaxy=curriculum[0];
   universe3DState.camera.position.z=25;
   universe3DState.world.rotation.set(.16,.28,0);
   selectGalaxy(galaxy.id);
   return {id:galaxy.id,moving:!!lensFlight};
  });
  expect(first.moving).toBe(!reduced);
  await expect(view).toHaveClass(/mother-3d-ready/);
  const pose=await page.evaluate(()=>{
   const state=motherSystem3D;
   document.getElementById("universeView").dispatchEvent(new PointerEvent("pointerdown",{bubbles:true}));
   state.selectByIndex(state.focusOrder.length-1);
   state.setDistance(29);
   return {id:selectedMotherTopic,stopped:!lensFlight,zoom:state.camera.zoom};
  });
  expect(pose.stopped).toBe(true);
  expect(pose.zoom).toBe(1);
  await page.locator("#motherSystemExplore").click();
  await expect(view).toHaveClass(/scene3-active/);
  await expect(view).not.toHaveClass(/mother-3d-ready/);
  await page.locator("#planetBack").click();
  await expect(view).toHaveClass(/mother-3d-ready/);
  await expect.poll(()=>page.evaluate(()=>[selectedMotherTopic,motherSystem3D.getDistance(),!!lensFlight])).toEqual([pose.id,29,false]);
  await page.locator("#galaxyBack").click();
  await expect(view).toHaveClass(/universe-3d-ready/);
  await expect.poll(()=>page.evaluate(()=>[curriculum[focusedGalaxyIndex].id,universe3DState.camera.position.z,universe3DState.world.rotation.x,universe3DState.world.rotation.y,!!lensFlight])).toEqual([first.id,25,.16,.28,false]);
  expect(errors).toEqual([]);
 });
}
