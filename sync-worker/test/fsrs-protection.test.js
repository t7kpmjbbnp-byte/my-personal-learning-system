import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import worker,{SyncWriteCoordinator} from '../src/index.js';
const fixture=JSON.parse(readFileSync(new URL('./fixtures/fsrs-v6-synthetic.json',import.meta.url)));
const app=readFileSync(new URL('../../03_KNOWLEDGE_GRAPH/universe.html',import.meta.url),'utf8');
const copy=x=>JSON.parse(JSON.stringify(x));
const schedule={version:1,algorithm:'FSRS-6',cards:{'synthetic-card-1':JSON.parse(fixture.card_json)}};
const baseRecord={level:2,studied:true,forgets:1,history:['existing evidence'],lessons:[{id:'synthetic-lesson',progress:{level:1,history:['keep']}}]};
const stateFor=payload=>({title:'Synthetic topic',map:'Synthetic map',lightLevel:2,forgetCount:1,learned:true,status:'Đang học',payload});
const now='2026-12-18T07:00:00.000Z';
function setup(t){
 const statePages=[],events=[];
 const env={APP_ORIGIN:'https://example.test',NOTION_TOKEN:'mock-only',OWNER_LOGIN_PASSWORD:'synthetic-password',SESSION_SIGNING_SECRET:'synthetic-example-secret-32-characters',TOPIC_STATE_SOURCE_ID:'state',EVENT_LOG_SOURCE_ID:'events'};
 function restart(){const c=new SyncWriteCoordinator({},env);env.SYNC_WRITE_COORDINATOR={idFromName:()=> 'global',get:()=>({fetch:r=>c.fetch(r)})};}
 restart();
 const orig=globalThis.fetch;
 const respond=x=>new Response(JSON.stringify(x),{status:200,headers:{'content-type':'application/json'}});
 globalThis.fetch=async (request,init={})=>{
  const u=new URL(request.url||request);assert.equal(u.hostname,'api.notion.com','only mocked transport allowed');
  const method=init.method||request.method||'GET',body=JSON.parse(init.body||'{}');
  if(u.pathname.endsWith('/query')){const rows=u.pathname.includes('/events/')?events:statePages;const f=body.filter;const val=(p,key)=>{let o=p.properties[key];return (o?.title||o?.rich_text||[]).map(x=>x.plain_text??x.text?.content).join('')};
   const result=f?.property?rows.filter(p=>val(p,f.property)===(f.title?.equals??f.rich_text?.equals)):rows;
   return respond({results:copy(result),has_more:false});}
  if(method==='POST'&&u.pathname==='/v1/pages'){const rows=body.parent.data_source_id==='events'?events:statePages;let p={id:'page-'+(statePages.length+events.length+1),properties:copy(body.properties)};rows.push(p);return respond(p);}
  if(method==='PATCH'&&u.pathname.startsWith('/v1/pages/')){let p=statePages.find(p=>u.pathname.endsWith('/'+p.id));assert.ok(p);p.properties=copy(body.properties);return respond(p);}
  throw Error('Unexpected mocked route: '+method+' '+u.pathname);
 };
 t.after(()=>{globalThis.fetch=orig});
 const send=(path,method='GET',body,token)=>worker.fetch(new Request('https://worker.test'+path,{method,headers:{'content-type':'application/json',...(token?{authorization:'Bearer '+token}:{})},...(body?{body:JSON.stringify(body)}:{})}),env);
 const login=async()=>{let r=await send('/auth/login','POST',{password:env.OWNER_LOGIN_PASSWORD,deviceId:'test-device-id-123',deviceName:'synthetic-test'});assert.equal(r.status,200);return (await r.json()).token};
 const get=async token=>{const r=await send('/v1/state?topicId=synthetic-topic','GET',undefined,token);assert.equal(r.status,200);return (await r.json()).state};
 const post=(token,requestId,baseRevision,payload)=>send('/v1/state','POST',{requestId,topicId:'synthetic-topic',baseRevision,occurredAt:now,device:'synthetic-test',state:stateFor(payload)},token);
 return {send,login,get,post,statePages,events};
}
function appWritePayload(record,revision){
 const start=app.indexOf('async function postTopicSnapshot('),end=app.indexOf('\nfunction backupLocalStateForSync',start);
 assert.ok(start>=0&&end>start);
 let sent;
 const s={stableJson:JSON.stringify,topicDescriptor:()=>({title:'Synthetic topic',map:'Synthetic map'}),crypto:{randomUUID:()=> 'app-snapshot'},deviceId:()=> 'synthetic-test',writeSyncJson:()=>{},SYNC_QUEUE_KEY:'queue',submitQueuedSnapshot:async(id,p)=>{sent=copy(p.body);return revision+1}};
 runInNewContext(app.slice(start,end)+'\nglobalThis.f=postTopicSnapshot;',s);
 return s.f('synthetic-topic',record,{revision}, {},{}).then(()=>sent);
}
function backup(record){
 const start=app.indexOf('function validState('),end=app.indexOf('function topicId(',start);
 const s={};runInNewContext(app.slice(start,end)+'\nglobalThis.normalize=normalizeBackup',s);
 return copy(s.normalize({format:'SACH_TROI_BACKUP',backupVersion:2,data:{version:1,topics:{'synthetic-topic':record}}})).topics['synthetic-topic'];
}
async function seed(a,token) {
 assert.equal((await a.post(token,'initial',0,{appRecord:baseRecord})).status,200);
 // Seed solely in mocked Notion fixture to simulate a future authorized FSRS route.
 const property=a.statePages[0].properties['Payload JSON'];
 const value=JSON.parse(property.rich_text.map(x=>x.text.content).join(''));
 value.appRecord.fsrs=schedule;
 property.rich_text=[{text:{content:JSON.stringify(value)}}];
}
test('generic snapshot route cannot create FSRS through owner session',async t=>{
 const a=setup(t),tok=await a.login();
 assert.equal((await a.post(tok,'attempt',0,{appRecord:{...baseRecord,fsrs:schedule}})).status,409);
 assert.equal(a.statePages.length,0);
});
test('server guard blocks old client and malicious replacement; permits unchanged namespace',async t=>{
 const a=setup(t),tok=await a.login();await seed(a,tok);
 for(const record of [baseRecord,{...baseRecord,fsrs:{...schedule,version:9}}]){
  let r=await a.post(tok,'attempt',1,{appRecord:record});assert.equal(r.status,409);assert.equal((await r.json()).error,'protected_fsrs_conflict');
 }
 const before=await a.get(tok);assert.equal(before.revision,1);assert.deepEqual(before.payload.appRecord.fsrs,schedule);
 const body=await appWritePayload({...before.payload.appRecord,history:['existing evidence','new evidence']},before.revision);
 assert.equal((await a.send('/v1/state','POST',body,tok)).status,200);
 const after=await a.get(tok);assert.equal(after.revision,2);assert.deepEqual(after.payload.appRecord.fsrs,schedule);assert.equal(after.lightLevel,2);
});
test('generic event cannot change FSRS or lose history; unchanged readback succeeds',async t=>{
 const a=setup(t),tok=await a.login();await seed(a,tok);
 const body={eventId:'ordinary-event',topicId:'synthetic-topic',type:'Học',occurredAt:now,baseRevision:1,device:'synthetic-test',beforeLevel:2,afterLevel:2,state:stateFor({appRecord:baseRecord})};
 let r=await a.send('/v1/events','POST',body,tok);assert.equal(r.status,409);assert.equal(a.events.length,0);
 body.state.payload.appRecord={...baseRecord,fsrs:schedule};
 r=await a.send('/v1/events','POST',body,tok);assert.equal(r.status,200);assert.equal(a.events.length,1);
 r=await a.send('/v1/events','POST',body,tok);assert.equal(r.status,200);assert.equal((await r.json()).duplicate,true);assert.equal(a.events.length,1);
 assert.deepEqual((await a.get(tok)).payload.appRecord.fsrs,schedule);
});
test('generic paths reject top-level FSRS creation; preserve legacy data without migration',async t=>{
 const a=setup(t),tok=await a.login();
 assert.equal((await a.post(tok,'create',0,{appRecord:baseRecord,fsrs:schedule})).status,409);
 await seed(a,tok);
 const p=a.statePages[0].properties['Payload JSON'];
 const data=JSON.parse(p.rich_text[0].text.content);data.fsrs=schedule;
 p.rich_text=[{text:{content:JSON.stringify(data)}}];
 const before=await a.get(tok);
 assert.equal((await a.post(tok,'drop',1,{appRecord:before.payload.appRecord})).status,409);
 assert.equal((await a.post(tok,'keep',1,before.payload)).status,200);
 assert.deepEqual((await a.get(tok)).payload.fsrs,schedule);
});
test('candidate review endpoint is not exposed, even to owner session',async t=>{
 const a=setup(t),tok=await a.login();
 const r=await a.send('/v1/reviews','POST',{reviewId:'synthetic'},tok);
 assert.equal(r.status,404);assert.equal(a.statePages.length,0);assert.equal(a.events.length,0);
});

test('scoped read adapter against Worker returns only schedule and revision',async t=>{
 const {readMemory}=await import('../src/learning-core.js');
 const a=setup(t),tok=await a.login();await seed(a,tok);
 // Notion returns plain_text on read, absent in the mocked write body.
 const title=a.statePages[0].properties["Topic ID"].title[0];
 title.plain_text=title.text.content;
 const before=copy(a.statePages);
 const info=await readMemory({topicId:'synthetic-topic'},{
   allowed:(scope,id)=>scope==='memory:read' && id==='synthetic-topic',
   get:path=>a.send(path,'GET',undefined,tok)
 });
 assert.deepEqual(info,{topicId:'synthetic-topic',revision:1,
   due:[{id:'synthetic-card-1',due:new Date(schedule.cards['synthetic-card-1'].due).toISOString()}]});
 assert.deepEqual(a.statePages,before);assert.equal(a.events.length,0);
});
