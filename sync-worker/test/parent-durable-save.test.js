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
 const ctx={state:{topics:{fixture:structuredClone(initial)}},activeTopic:"fixture",KEY:"test-fixture",BACKUP_PREFIX:"backup",REVIEW_DAYS:[1,3,7,14,30],localStorage:{getItem:()=>null,setItem:(k,v)=>{if(blocked)throw Error("fixture failure");stored=JSON.parse(v);}},console:{error(){}},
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

