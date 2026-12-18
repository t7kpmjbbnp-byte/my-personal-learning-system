import test from 'node:test';
import assert from 'node:assert/strict';
import {studySession,questionDigest,readMemory} from '../src/learning-core.js';
const questions=['a','b','c','d'].map((id,i)=>({id,number:i+1,topic:i<2?'X':'Y',
  stem:'Example '+id,options:['first','second','third','fourth'],key:'D'}));
const evidence=await Promise.all(questions.map(async(q,i)=>({id:q.id,key:'A',
  level:['K','P','T','H'][i],reference:'synthetic p.1',digest:await questionDigest(q)})));
const asOf='2026-01-01T00:00:00Z';
const reviews=questions.map(q=>({card_id:q.id,review_datetime:asOf}));
const cards=Object.fromEntries(questions.map((q,i)=>[q.id,{due:new Date(Date.parse(asOf)+i*86400000).toISOString()}]));
const run=overrides=>studySession({questions,expected:5,evidence,asOf,cards,reviews,...overrides});
test('preserve source ordering and strip keys, explanations and private state',async()=>{
 const x=await run({focus:['b','a']});
 assert.deepEqual(x.lesson.source.map(q=>q.id),['a','b']);
 assert.deepEqual(Object.keys(x.lesson.source[0]),['id','stem','options']);
 assert.deepEqual(x.lesson.source[0].options,questions[0].options);
 assert.deepEqual(x.coverage.missing,[5]);
 assert.deepEqual((await run({focus:['a']})).lesson.related,['b']);
});
test('hold changed stem, reordered options and OCR conflicts',async()=>{
 for(const change of [{stem:'different'},{options:[...questions[0].options].reverse()}]){
   const x=await run({questions:[{...questions[0],...change},...questions.slice(1)]});
   assert.deepEqual(x.lesson.quiz,['b']);
 }
 assert.deepEqual((await run({evidence:[{...evidence[0],ocrConflict:true}]})).lesson.quiz,[]);
});
test('exclude assisted, disputed and missing help status from independent score',async()=>{
 const x=await run({answers:[{id:'a',choice:'B',assisted:false},{id:'b',choice:'A',assisted:true},
   {id:'c',choice:'A'},{id:'d',choice:'A'}]});
 assert.equal(x.assessment.independent,1);assert.equal(x.assessment.accuracy,0);
 assert.equal(x.assessment.held,2);assert.equal(x.assessment.assistedCorrect,1);
 assert.deepEqual(x.assessment.repair,['a']);assert.deepEqual(x.assessment.recall,['b']);
 assert.equal((await run({answers:[{id:'a',choice:'A'}]})).assessment.accuracy,null);
});
test('72 hours without boundary duplicates, no schedule mutation',async()=>{
 const before=structuredClone(cards);const x=await run({});
 assert.deepEqual(x.plan.days.map(d=>d.scheduled),[['a','b'],['c'],['d']]);
 assert.deepEqual(cards,before);assert.deepEqual(x.plan.now,['a']);
});
test('no invented reviews for unverified evidence or missing cards',async()=>{
 const x=await run({evidence:[],cards:{a:cards.a}});
 assert.deepEqual(x.plan.pendingDue,['a']);assert.deepEqual(x.plan.now,[]);
 assert.deepEqual(x.coverage.unknownSchedule,['b','c','d']);
});
test('ambiguous input fails closed',async()=>{
 for(const v of [{focus:['z']},{answers:[{id:'a'},{id:'a'}]},{answers:[{id:'a',choice:'E'}]},
 {evidence:[evidence[0],evidence[0]]}])await assert.rejects(run(v));
});
test('read scope denies untrusted query and arbitrary extra fields',async()=>{
 for(const input of [{topicId:'a'},{topicId:'a',path:'/v1/events'}])
   await assert.rejects(readMemory(input,{allowed:()=>false,get:()=>assert.fail()}),/denied|invalid request/);
});
test('reject snapshot of another topic and bad upstream response',async()=>{
 for(const response of [new Response('{}',{status:401}),Response.json({state:{topicId:'b'}})])
   await assert.rejects(readMemory({topicId:'a'},{allowed:()=>true,get:()=>response}));
});
test('K48 adapter binds exam to card IDs, chat view excludes leaked keys',async()=>{
 const {k48Session,chatLesson}=await import('../src/learning-core.js');
 const exam_id='NHI-RHM-AB48-20250924';
 const bank={exam_id,expected_count:60,questions:[{...questions[0],id:exam_id+'-Q01',key:'private-marker'}]};
 const state={cards:{'K48-Q01':{}},review_log:[]};
 const x=await k48Session(bank,state,{asOf});
 assert.deepEqual(x.lesson.ungraded,['K48-Q01']);
 assert.match(chatLesson(x),/K48-Q01/);
 assert.doesNotMatch(chatLesson(x),/private-marker/);
 assert.throws(()=>k48Session(bank,{cards:{}},{asOf}));
});
