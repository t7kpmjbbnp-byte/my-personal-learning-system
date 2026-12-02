import { chromium } from "playwright";
import fs from "node:fs/promises";

const browser = await chromium.launch({
  headless: true,
  args: ["--use-gl=angle","--use-angle=swiftshader","--enable-webgl","--ignore-gpu-blocklist","--disable-dev-shm-usage"]
});
const context = await browser.newContext({viewport:{width:390,height:844},deviceScaleFactor:2,reducedMotion:"reduce"});
const page = await context.newPage();
const errors = [];
page.on("pageerror", error => errors.push(error.stack || error.message));
page.on("console", message => { if(message.type()==="error") errors.push(message.text()); });
await page.route("https://sach-troi-sync.h4grph4ms2.workers.dev/**", route => route.fulfill({status:200,contentType:"application/json",body:JSON.stringify({ok:true,state:null,events:[],states:[],hasMore:false})}));

try {
  await page.addInitScript(() => {
    // The universe page is owner-session gated; use a synthetic browser-only session.
    localStorage.setItem("sach_troi_session", "playwright-scene3-reduced-motion-only");
    const nativeRaf=window.requestAnimationFrame.bind(window), nativeCancel=window.cancelAnimationFrame.bind(window);
    const stats={scheduled:0,cancelled:0,pending:new Set()};
    Object.defineProperty(window,"__scene3RafStats",{value:stats});
    window.requestAnimationFrame=callback=>{let id;id=nativeRaf(timestamp=>{stats.pending.delete(id);callback(timestamp)});stats.pending.add(id);stats.scheduled++;return id};
    window.cancelAnimationFrame=id=>{if(stats.pending.delete(id))stats.cancelled++;nativeCancel(id)};
  });
  await page.goto("http://127.0.0.1:4173/universe.html",{waitUntil:"networkidle",timeout:45000});
  await page.waitForFunction(()=>window.THREE?.REVISION==="149",{timeout:15000});
  const galaxy=page.locator("#galaxies [data-galaxy]").first();
  await galaxy.waitFor({state:"attached",timeout:15000});
  // The WebGL canvas overlays the SVG hit area; dispatch the registered click handler directly.
  await galaxy.evaluate(element=>element.dispatchEvent(new MouseEvent("click",{bubbles:true})));
  const mother=page.locator("#galaxies .mother-planet-node[data-topic]").first();
  await mother.waitFor({state:"attached",timeout:15000});
  await mother.evaluate(element=>element.dispatchEvent(new MouseEvent("click",{bubbles:true})));
  await page.waitForFunction(()=>{
    const host=document.querySelector("#planetVisual"),canvas=document.querySelector("#planet3d");
    return host?.classList.contains("active")&&host.classList.contains("webgl-ready")&&canvas?.width>100&&canvas?.height>100;
  },{timeout:20000});
  await page.waitForTimeout(1600);
  const before=await page.evaluate(()=>({scheduled:window.__scene3RafStats.scheduled,pending:window.__scene3RafStats.pending.size,reducedMotion:matchMedia("(prefers-reduced-motion: reduce)").matches}));
  await page.waitForTimeout(350);
  const after=await page.evaluate(()=>({scheduled:window.__scene3RafStats.scheduled,pending:window.__scene3RafStats.pending.size}));
  if(!before.reducedMotion)throw new Error("prefers-reduced-motion was not enabled");
  if(after.scheduled!==before.scheduled||after.pending!==0)throw new Error(`Scene 3 continued scheduling RAF: ${JSON.stringify({before,after})}`);
  if(errors.length)throw new Error(`Browser errors: ${errors.join(" | ")}`);
  await fs.mkdir("artifacts",{recursive:true});
  await page.screenshot({path:"artifacts/scene3-reduced-motion.png",fullPage:true});
  console.log("PASS Scene 3 mobile reduced-motion: WebGL initialized, RAF became idle, no browser errors.");
} catch(error) {
  const state=await page.evaluate(()=>({url:location.href,title:document.title,mapScene:typeof mapScene!=="undefined"?mapScene:null,topic:typeof activeTopic!=="undefined"?activeTopic:null,planetHost:document.querySelector("#planetVisual")?.className,canvas:[document.querySelector("#planet3d")?.width,document.querySelector("#planet3d")?.height],galaxies:document.querySelectorAll("#galaxies [data-galaxy]").length,mothers:document.querySelectorAll("#galaxies .mother-planet-node[data-topic]").length})).catch(()=>({url:page.url()}));
  console.error("FAIL Scene 3 reduced-motion",error,{state,browserErrors:errors});
  throw error;
}
finally { await browser.close(); }
