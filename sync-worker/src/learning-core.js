// Pure local study workflow. No network, writes, inferred ratings or generated keys.
import {coverage} from './coverage.js';

const choice = value => typeof value === 'string' && /^[A-D]$/.test(value);
const label = value => typeof value === 'string' && value.trim().length > 0;
const hour = 3600000;

export async function questionDigest({id,stem,options}) {
  const bytes = new TextEncoder().encode(JSON.stringify([id,stem,options]));
  const hash = await crypto.subtle.digest('SHA-256',bytes);
  return Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('');
}

function unique(rows, allowed) {
  const result = new Map();
  for (const row of rows) {
    if (!allowed.has(row.id) || result.has(row.id)) throw Error('unknown or duplicate ID');
    result.set(row.id,row);
  }
  return result;
}

// Evidence must come from a trusted reviewer, never from the learner submission.
export async function studySession({questions,expected,asOf,cards,reviews,syllabus,
  evidence=[],answers=[],focus=[],limit=12}) {
  if (!Number.isInteger(limit) || limit<1 || limit>100 || !/Z$/.test(asOf) ||
      !Number.isFinite(Date.parse(asOf))) throw Error('invalid session');
  const ids=new Set(questions.map(q=>q.id));
  if (ids.size!==questions.length || focus.some(id=>!ids.has(id)) ||
      new Set(focus).size!==focus.length) throw Error('ambiguous scope');
  const keys=unique(evidence,ids), attempts=unique(answers,ids);
  const status=new Map(), source=[], results=[], verify=[], repair=[], recall=[];
  let independent=0,correct=0,assisted=0,assistedCorrect=0,unknownHelp=0,held=0;
  for (const q of questions) {
    const {id,stem,options}=q;
    if (!label(id) || !label(stem) || !Array.isArray(options) ||
        options.length!==4 || !options.every(label)) throw Error('incomplete source');
    const e=keys.get(id);
    const bound=e && e.digest===await questionDigest(q) && label(e.reference);
    const grade=bound && ['K','P','T','H'].includes(e.level) ? e.level : 'H';
    const trusted=['K','P'].includes(grade) && choice(e.key) &&
      !e.ocrConflict && new Set(options.map(x=>x.trim())).size===4;
    status.set(id,Boolean(trusted));
    if (!trusted) verify.push(id);
    if (!focus.length || focus.includes(id)) source.push({id,stem,options:[...options]});
    const a=attempts.get(id);
    if (!a || a.choice==null || a.choice==='') continue;
    if (!choice(a.choice) || [a.assisted,a.unsure,a.confused].some(
        flag=>flag!==undefined && typeof flag!=='boolean')) throw Error('invalid answer');
    if (!trusted) {
      held++;
      results.push({id,outcome:'pending'});
      continue;
    }
    const ok=a.choice===e.key;
    if (a.assisted===false) {independent++;correct+=Number(ok);}
    else if (a.assisted===true) {assisted++;assistedCorrect+=Number(ok);}
    else unknownHelp++;
    results.push({id,outcome:ok?'correct':'incorrect',level:grade,reference:e.reference});
    if (!ok || a.confused) repair.push(id);
    else if (a.unsure || a.assisted!==false) recall.push(id);
  }
  // Historical correctness is not portable across key revisions. Use logs for exposure only.
  const history=coverage({questions:questions.map(q=>({...q,verified:false})),
    expected,asOf,cards,reviews,syllabus});
  const {seen,available,missing,unseen,due,topics,scope,unknownSchedule}=history;
  const dueSet=new Set(due), unseenSet=new Set(unseen);
  const queue=[...new Set([...repair,...recall,...due,...unseen])].filter(id=>status.get(id));
  const day1=queue.slice(0,limit);
  const pendingDue=due.filter(id=>!status.get(id));
  const start=Date.parse(asOf);
  const days=[0,1,2].map(i=>{
    const from=start+24*i*hour, to=from+24*hour;
    const scheduled=i===0?due:questions.filter(({id})=>{
      const time=Date.parse(cards[id]?.due);
      return !unseenSet.has(id) && time>from && time<=to;
    }).map(q=>q.id);
    return {start:new Date(from).toISOString(),end:new Date(to).toISOString(),
      activity:['learn and retrieve','retest and interleave','mixed transfer and final repair'][i],
      scheduled,checkSource:scheduled.filter(id=>!status.get(id))};
  });
  // Include cards becoming due during the remainder of day one.
  for (const {id} of questions) {
    const t=Date.parse(cards[id]?.due);
    if (!unseenSet.has(id) && !dueSet.has(id) && t>start && t<=start+24*hour) {
      days[0].scheduled.push(id);
      if (!status.get(id)) days[0].checkSource.push(id);
    }
  }
  const related=new Set(questions.filter(q=>focus.includes(q.id)).map(q=>q.topic));
  return {
    lesson:{source,related:questions.filter(q=>related.has(q.topic)&&!focus.includes(q.id)).map(q=>q.id),
      quiz:source.filter(q=>status.get(q.id)).map(q=>q.id),
      ungraded:source.filter(q=>!status.get(q.id)).map(q=>q.id)},
    coverage:{scope,seen,available,expected,missing,unseen,topics,due,unknownSchedule},
    assessment:{results,independent,correct,assisted,assistedCorrect,unknownHelp,held,
      accuracy:independent?correct/independent:null,repair,recall},
    plan:{now:day1,backlog:queue.slice(limit),pendingDue,verify,days},
    persistence:'READ_ONLY'
  };
}

// Trusted host injects the authorization decision and a GET-only Worker adapter.
// Never accept a caller-supplied URL, bearer token, or unrestricted state query.
export async function readMemory(input,{allowed,get}) {
  if (!input || Object.keys(input).length!==1 || !label(input.topicId) ||
      input.topicId.length>200) throw Error('invalid request');
  const {topicId}=input;
  if (await allowed('memory:read',topicId)!==true) throw Error('denied');
  const response=await get('/v1/state?topicId='+encodeURIComponent(topicId));
  if (response.status!==200) throw Error('read failed');
  const {state}=await response.json();
  if (!state || state.topicId!==topicId || state.payloadValid!==true ||
      !Number.isSafeInteger(state.revision) || state.revision<0) throw Error('invalid snapshot');
  const ns=state.payload?.appRecord?.fsrs;
  if (!ns || ns.algorithm!=='FSRS-6' || ns.version!==1 || !ns.cards ||
      typeof ns.cards!=='object' || Array.isArray(ns.cards) || Object.hasOwn(state.payload,'fsrs'))
    throw Error('unsupported schedule');
  const due=Object.entries(ns.cards).map(([id,card])=>{
    if (!label(id)||typeof card?.due!=='string'||!Number.isFinite(Date.parse(card.due)))
      throw Error('invalid due');
    return {id,due:new Date(card.due).toISOString()};
  });
  return {topicId,revision:state.revision,due};
}

// Keep both source and scheduling IDs stable. Never import the provisional source key.
export function k48Session(bank,state,settings) {
  if(bank.exam_id!=='NHI-RHM-AB48-20250924' || bank.expected_count!==60)
    throw Error('wrong exam');
  const questions=bank.questions.map(({number,stem,options,topic,id})=>{
    const suffix='Q'+String(number).padStart(2,'0');
    const cardId='K48-'+suffix;
    if(id!==bank.exam_id+'-'+suffix || !Object.hasOwn(state.cards,cardId))
      throw Error('missing mapping');
    return {id:cardId,number,stem,options,topic};
  });
  return studySession({...settings,questions,expected:60,cards:state.cards,reviews:state.review_log});
}

// This view is safe to show before submission. Never serialize the evidence map into it.
export function chatLesson({lesson}) {
  const source=lesson.source.map(({id,stem,options})=>
    ['**'+id+'** · '+stem,...options.map((o,i)=>'- '+ 'ABCD'[i]+'. '+o)].join('\n'));
  return ['### Academic Sprint · '+source.length+' câu nguồn',...source,
    'Nộp cả cụm theo mã câu. Thêm ? khi phân vân. Ghi riêng mã đã dùng gợi ý.'].join('\n\n');
}
