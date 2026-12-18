import {encodeReview,recoverReview} from '../src/review-delta.js';
import test from 'node:test';
import assert from 'node:assert/strict';
import {createReviewCandidate} from '../src/memory-review-candidate.js';
import {readFileSync} from 'node:fs';
const fixture=JSON.parse(readFileSync(new URL('./fixtures/fsrs-v6-synthetic.json',import.meta.url)));
const card=JSON.parse(fixture.card_json);
for (const k of ['due','last_review']) card[k]=new Date(card[k]).toISOString();
const input={reviewId:'review-001',topicId:'topic-001',cardId:'card-001',baseRevision:4,
 reviewedAt:card.last_review,rating:3,evidenceId:'verified-answer-001'};
const original={topicId:input.topicId,revision:4,lightLevel:3,forgetCount:2,learned:true,
 payload:{other:'keep',appRecord:{history:['keep'],fsrs:{version:1,algorithm:'FSRS-6',cards:{
 'card-001':{card_id:card.card_id,state:1,step:0,stability:null,difficulty:null,due:card.last_review,last_review:null}}}}}};
function setup() {
 let state=structuredClone(original),pending=null,events=new Map(),tail=Promise.resolve(),calls=0;
 const flags={};
 const store={exclusive:fn=>{const p=tail.then(fn);tail=p.catch(()=>{});return p},
  readState:async()=>structuredClone(state),pending:async()=>pending,setPending:async x=>{pending=x},
  clearPending:async x=>{assert.equal(pending,x);pending=null},
  readEvent:async x=>structuredClone(events.get(x)),
  appendEvent:async e=>{assert(!events.has(e.input.reviewId)); if(flags.failBeforeAppend) throw Error('unknown append outcome');
    events.set(e.input.reviewId,structuredClone(e)); if(flags.failAfterAppend) throw Error('lost response')},
  compareAndSet:async(_,before,next)=>{if(flags.failCas)throw Error('failed snapshot');
    assert.deepEqual(state,before);state=structuredClone(next);if(flags.failAfterCas)throw Error('lost response');return true}};
 const api=()=>createReviewCandidate({store,
 authorize:async({credential,mode,topicId})=>topicId===input.topicId&&(credential==='write'||
  (mode==='prepare'&&credential==='read'))?'synthetic-user':null,
 evidence:async()=>({verified:!flags.unverified,independent:!flags.assisted,rating:3}),
 // An upstream FSRS-6 output fixture, not a production scheduler.
 schedule:async()=>{calls++;return flags.invalidSchedule?{...card,due:'bad'}:structuredClone(card)},
 now:()=>input.reviewedAt});
 return {api,store,flags,events,state:()=>structuredClone(state),replace:s=>{state=s},calls:()=>calls};
}
const commit=(a,x=input)=>a.api().commit(x,'write');
test('prepare is read-only, commit needs independent scoped authorization',async()=>{
 const a=setup();assert.equal((await a.api().prepare(input,'read')).body.persistence,'PROPOSAL_ONLY');
 assert.equal((await a.api().commit(input,'read')).status,403);
 assert.equal((await a.api().commit(input,'owner-session')).status,403);
 assert.deepEqual(a.state(),original);assert.equal(a.events.size,0);
});
test('commit applies exact scheduler output only, preserves mastery and history',async()=>{
 const a=setup();const r=await commit(a);assert.equal(r.status,200);
 const next=structuredClone(original);next.revision++;next.payload.appRecord.fsrs.cards[input.cardId]=card;
 assert.deepEqual(a.state(),next);assert.equal(a.events.size,1);assert.equal(await a.store.pending(),null);
});
test('concurrent repeats have one append and one scheduler invocation',async()=>{
 const a=setup();const result=await Promise.all([commit(a),commit(a)]);
 assert.deepEqual(result.map(r=>r.body.duplicate),[false,true]);
 assert.equal(a.events.size,1);assert.equal(a.calls(),1);
});
test('changed replay and stale new ID are rejected',async()=>{
 const a=setup();await commit(a);
 assert.equal((await commit(a,{...input,rating:4})).body.error,'review_id_conflict');
 assert.equal((await commit(a,{...input,reviewId:'review-002'})).body.error,'revision_conflict');
});
test('event persisted, snapshot failed; retry after restart reconciles once',async()=>{
 const a=setup();a.flags.failCas=true;await assert.rejects(commit(a));
 assert.equal(a.events.size,1);assert.deepEqual(a.state(),original);
 assert.equal((await commit(a,{...input,reviewId:'review-002'})).body.error,'needs_reconciliation');
 a.flags.failCas=false;assert.equal((await commit(a)).body.reconciled,true);
 assert.equal(a.events.size,1);assert.equal(a.calls(),1);assert.equal(await a.store.pending(),null);
});
test('lost append response resumes from event readback',async()=>{
 const a=setup();a.flags.failAfterAppend=true;await assert.rejects(commit(a));
 a.flags.failAfterAppend=false;assert.equal((await commit(a)).body.reconciled,true);
 assert.equal(a.events.size,1);
});
test('lost snapshot response returns duplicate without writing again',async()=>{
 const a=setup();a.flags.failAfterCas=true;await assert.rejects(commit(a));
 a.flags.failAfterCas=false;assert.equal((await commit(a)).body.duplicate,true);
 assert.equal(a.state().revision,5);assert.equal(await a.store.pending(),null);
});
test('unknown append result without visible event freezes instead of blind retry',async()=>{
 const a=setup();a.flags.failBeforeAppend=true;await assert.rejects(commit(a));
 a.flags.failBeforeAppend=false;assert.equal((await commit(a)).body.error,'needs_reconciliation');
 assert.equal(a.events.size,0);assert.deepEqual(a.state(),original);
});
test('later revision and same revision tampering never reconcile by overwrite',async()=>{
 const a=setup();await commit(a);
 const s=a.state();s.revision++;a.replace(s);
 assert.equal((await commit(a)).body.error,'needs_reconciliation');assert.deepEqual(a.state(),s);
 const b=setup();b.flags.failCas=true;await assert.rejects(commit(b));b.flags.failCas=false;
 const altered=b.state();altered.lightLevel=4;b.replace(altered);
 assert.equal((await commit(b)).body.error,'needs_reconciliation');assert.deepEqual(b.state(),altered);
});
test('invalid evidence, assisted answer, scheduler result, extra FSRS fields and future time denied',async()=>{
 const a=setup();a.flags.unverified=true;assert.equal((await commit(a)).status,422);
 a.flags.unverified=false;a.flags.assisted=true;assert.equal((await commit(a)).status,422);
 a.flags.assisted=false;a.flags.invalidSchedule=true;assert.equal((await commit(a)).status,422);
 assert.equal((await commit(a,{...input,fsrs:card})).status,400);
 assert.equal((await commit(a,{...input,reviewedAt:'2099-01-01T00:00:00.000Z'})).status,400);
 assert.equal(a.events.size,0);
});
test('cross-topic permission denied; oversized snapshot cannot produce journal entry',async()=>{
 const a=setup();assert.equal((await commit(a,{...input,topicId:'unrelated-topic'})).status,403);
 const s=a.state();s.payload.other='x'.repeat(150000);a.replace(s);
 assert.equal((await commit(a)).status,413);assert.equal(a.events.size,0);
});
test('compact journal restores only selected card and detects replay or corruption',async()=>{
 const a=setup();await commit(a);const event=a.events.get(input.reviewId);
 const json=await encodeReview(event);
 assert(!json.includes('history'));
 const restored=await recoverReview(json,original);
 assert.deepEqual(restored.state,a.state());
 assert.equal((await recoverReview(json,restored.state)).duplicate,true);
 await assert.rejects(recoverReview(json,{...original,lightLevel:4}),/reconciliation/);
 const edited=JSON.parse(json);edited.input.rating=1;
 await assert.rejects(recoverReview(JSON.stringify(edited),original),/invalid journal/);
 event.next.forgetCount++;
 await assert.rejects(encodeReview(event),/invalid projection/);
});
