import assert from "node:assert/strict";
import test from "node:test";
import fs from "node:fs";
import vm from "node:vm";
const html=fs.readFileSync(new URL("../../03_KNOWLEDGE_GRAPH/universe.html",import.meta.url),"utf8");
const save=html.slice(html.indexOf("function save(){"),html.indexOf("function normalizeBackup("));
const setRec=html.split("\n").find(s=>s.startsWith("function setRec("));
const actions=["studied","passed","reviewGood","reviewWeak","forgot"];
for(const key of actions) test(key+" keeps the durable record on save failure and retries once",()=>{
 const start='$("'+key+'").addEventListener("click",';
 const i=html.indexOf(start);
 assert.ok(i>=0,key);
 const body=html.slice(i,html.indexOf("\n",i));
 const initial={level:2,studied:true,history:[],forgets:0,reviewStage:0,lessons:[]};
 let blocked=true,calls=0,callback,stored=null;
 let pending=[];
 const ctx={state:{topics:{fixture:structuredClone(initial)}},activeTopic:"fixture",KEY:"test-fixture",observedProgressRaw:null,BACKUP_PREFIX:"backup",REVIEW_DAYS:[1,3,7,14,30],localStorage:{getItem:()=>null,setItem:(k,v)=>{if(blocked)throw Error("fixture failure");stored=JSON.parse(v);}},console:{error(){}},
 $:id=>id==="universeView"?{classList:{contains:()=>false}}:{addEventListener:(event,fn)=>callback=fn},
 rec:id=>ctx.state.topics[id],alert:()=>{},confirm:()=>true,prompt:()=>pending.shift(),
 setStorageStatus:()=>{},renderMap:()=>{},renderDetail:()=>{},renderReviewQueue:()=>{},renderJourney:()=>{},scheduleReview:()=>{},appendTopicEvent:(id,r,type)=>{(r.events??=[]).push(type)},autoSyncSatelliteAssessment:()=>calls++};
 vm.runInNewContext(save+"\n"+setRec+"\n"+body,ctx);
 const inputs=key==="passed"?["fixture","Tình huống giả có nhận xét cụ thể và đủ bằng chứng","fixture"]:["Tình huống giả có nhận xét cụ thể và đủ bằng chứng"];
 pending=[...inputs];callback();
 assert.equal(calls,0,key+" attempted sync after local failure");
 assert.equal(stored,null);
 assert.equal(JSON.stringify(ctx.state.topics.fixture),JSON.stringify(initial),key+" did not restore previous state");
 blocked=false;pending=[...inputs];callback();
 assert.equal(calls,1,key+" retry did not sync exactly once");
 assert.equal(stored.topics.fixture.events.length,1,key+" event count");
});


const progressStorage = html.slice(html.indexOf("function validState("), html.indexOf("function normalizeBackup("));
const key = "progress";
function fixtureTab(items) {
 const ctx = {KEY:key,BACKUP_PREFIX:"progress-backup-",state:{version:1,topics:{}},observedProgressRaw:undefined,
  status:[], console:{warn(){},error(){}},
  localStorage:{getItem:k=>items.get(k)??null,setItem:(k,v)=>items.set(k,v)}};
 ctx.setStorageStatus=(message,error)=>ctx.status.push({message,error});
 vm.runInNewContext(progressStorage,ctx);
 ctx.load();
 return ctx;
}
test("a stale second tab cannot replace working progress or rotate backups; reload allows retry",()=>{
 const items=new Map([[key,JSON.stringify({version:1,topics:{}})]]);
 const a=fixtureTab(items),b=fixtureTab(items);
 a.state.topics.a={events:[{eventId:"fixture-one"}]};
 assert.equal(a.save(),true);
 const before=Array.from(items);
 b.state.topics.b={events:[{eventId:"fixture-two"}]};
 assert.equal(b.save(),false);
 assert.deepEqual(Array.from(items),before);
 assert.match(b.status.at(-1).message,/Tab khác đã lưu/);
 assert.equal(b.status.at(-1).error,true);
 b.load();
 b.state.topics.b={events:[{eventId:"fixture-two"}]};
 assert.equal(b.save(),true);
 const saved=JSON.parse(items.get(key)).topics;
 assert.deepEqual(saved.a.events.map(e=>e.eventId),["fixture-one"]);
 assert.deepEqual(saved.b.events.map(e=>e.eventId),["fixture-two"]);
});
test("stale tab cannot resurrect a removed progress snapshot",()=>{
 const items=new Map([[key,JSON.stringify({version:1,topics:{old:{studied:true}}})]]);
 const tab=fixtureTab(items);
 items.delete(key);
 assert.equal(tab.save(),false);
 assert.equal(items.has(key),false);
 assert.equal(items.has("progress-backup-1"),false);
});
