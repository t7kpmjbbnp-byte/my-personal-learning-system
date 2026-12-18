import test from 'node:test';
import assert from 'node:assert/strict';
import {coverage} from '../src/coverage.js';
const asOf='2026-01-01T00:00:00Z';
const q={number:1,id:'a',topic:'A',verified:true};
const r={card_id:'a',review_datetime:asOf,answer_status:'verified',assisted:false,correct:false};
const base={questions:[q,{...q,number:3,id:'b'}],expected:3,reviews:[r],cards:{a:{due:asOf}},asOf};
test('separates missing, unseen, due and syllabus gaps',()=>{
 const x=coverage({...base,syllabus:['A','B']});
 assert.deepEqual([x.missing,x.unseen,x.due,x.remaining,x.topics[1].total],[[2],['b'],['a'],2,0]);
});
test('repeated reviews cannot inflate coverage or mastery',()=>{
 const x=coverage({...base,reviews:[r,r]});assert.equal(x.seen,1);assert.equal(x.accuracy,0);assert.equal(x.mastery,null);
});
test('assisted or provisional grades excluded',()=>{
 const x=coverage({...base,reviews:[{...r,assisted:true},{...r,answer_status:'provisional'}]});
 assert.equal(x.accuracy,null);assert.equal(x.seen,1);
});
test('reject ambiguous question and unmatched review',()=>{
 assert.throws(()=>coverage({...base,questions:[q,q]}));
 assert.throws(()=>coverage({...base,reviews:[{...r,card_id:'other'}]}));
});
test('missing schedule never means overdue',()=>{
 const x=coverage({...base,cards:{}});assert.deepEqual(x.unknownSchedule,['a']);assert.deepEqual(x.due,[]);
});
