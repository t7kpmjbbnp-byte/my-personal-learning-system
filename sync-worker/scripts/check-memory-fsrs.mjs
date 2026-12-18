// Offline acceptance harness. Only synthetic JSON crosses process boundaries.
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import {createReviewCandidate} from '../src/memory-review-candidate.js';
const adapter = fileURLToPath(new URL('../../05_OPEN_SOURCE_LAB/langgraph-core/',import.meta.url));
function schedule(request) {
  const script = `
import json,sys
from datetime import datetime
from fsrs_adapter import recommend_next_review,validate_recommendation_payload
r=json.load(sys.stdin)
p=recommend_next_review(json.dumps(r['card']),r['rating'],
    reviewed_at=datetime.fromisoformat(r['reviewedAt'].replace('Z','+00:00')))
validate_recommendation_payload(p)
assert p['algorithm']=='FSRS-6'
print(p['card_json'])
`;
  const card = JSON.parse(execFileSync(process.env.PYTHON || 'python', ['-c',script],
    {cwd:adapter,input:JSON.stringify(request),encoding:'utf8'}));
  for (const k of ['due','last_review']) card[k]=new Date(card[k]).toISOString();
  return card;
}
const time='2026-01-01T00:00:00.000Z';
const initial={topicId:'test-topic',revision:0,lightLevel:2,forgetCount:1,
  payload:{appRecord:{history:['preserve'],fsrs:{version:1,algorithm:'FSRS-6',cards:{
    test:{card_id:12345,state:1,step:0,stability:null,difficulty:null,due:time,last_review:null}
  }}}}};
const request=(rating,rev,at)=>({reviewId:'test-'+rev,topicId:'test-topic',cardId:'test',
  baseRevision:rev,reviewedAt:at,rating,evidenceId:'answer-'+rev});
async function session(db, input, interrupt) {
  const store={
    exclusive:fn=>fn(), pending:()=>db.pending,setPending:id=>{db.pending=id},
    clearPending:id=>{assert.equal(id,db.pending);db.pending=null},
    readState:()=>structuredClone(db.state),readEvent:id=>structuredClone(db.events[id]),
    appendEvent:e=>{assert(!db.events[e.input.reviewId]);db.events[e.input.reviewId]=structuredClone(e)},
    compareAndSet:(_,before,next)=>{
      if(interrupt)throw Error('simulated interruption');
      assert.deepEqual(db.state,before);db.state=structuredClone(next);return true;
    }
  };
  const api=createReviewCandidate({store,schedule,authorize:()=> 'test-subject',
    evidence:()=>({verified:true,independent:true,rating:input.rating}),now:()=>input.reviewedAt});
  if(interrupt) await assert.rejects(api.commit(input),/simulated interruption/);
  else {
    const result=await api.commit(input);
    assert.equal(result.status,200);
    assert.equal(result.body.reconciled,input.baseRevision===0);
    assert.equal((await api.commit(input)).body.duplicate,true);
  }
  return db;
}
if(process.argv[2]==='session'){
  const {db,input,interrupt}=JSON.parse((await import('node:fs')).readFileSync(0,'utf8'));
  process.stdout.write(JSON.stringify(await session(db,input,interrupt)));
} else {
  const run=(db,input,interrupt=false)=>JSON.parse(execFileSync(process.execPath,[process.argv[1],'session'],
    {input:JSON.stringify({db,input,interrupt}),encoding:'utf8'}));
  for(const rating of [1,2,3,4]){
    const input=request(rating,0,time);
    const interrupted=run({state:initial,events:{},pending:null},input,true);
    assert.deepEqual(interrupted.state,initial);
    assert.equal(interrupted.pending,input.reviewId);
    const restored=run(interrupted,input);
    const first=restored.state.payload.appRecord.fsrs.cards.test;
    assert.equal(restored.pending,null);
    assert.equal(first.last_review,time);
    assert.equal(first.due,new Date(Date.parse(time)+[0,1,5.5,10,8*1440][rating]*60000).toISOString());
    const second=run(restored,request(3,1,first.due));
    const card=second.state.payload.appRecord.fsrs.cards.test;
    assert.equal(card.last_review,first.due);
    assert.equal(Object.keys(second.events).length,2);
    const expected=structuredClone(initial);
    expected.revision=2;expected.payload.appRecord.fsrs.cards.test=card;
    assert.deepEqual(second.state,expected);
    console.log({rating,firstDue:first.due,nextDue:card.due});
  }
}
