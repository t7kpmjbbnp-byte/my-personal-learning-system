// Read-only exam coverage. The caller supplies a stable mapping across exports.
export function coverage({questions, expected, reviews, cards, asOf, syllabus}) {
  if (!Number.isSafeInteger(expected) || expected < questions.length ||
      !Number.isFinite(Date.parse(asOf))) throw Error('invalid scope');
  const topics=new Map(), rows=new Map(), numbers=new Set();
  function group(name) {
    if(typeof name!=='string'||!name.trim()) throw Error('missing topic');
    if(!topics.has(name)) topics.set(name,{name,total:0,seen:0,unseen:[],due:[]});
    return topics.get(name);
  }
  if(syllabus) for(const name of syllabus) group(name);
  for(const q of questions) {
    if(!q.id || rows.has(q.id) || numbers.has(q.number) || !Number.isInteger(q.number) ||
       q.number<1 || q.number>expected) throw Error('ambiguous question');
    numbers.add(q.number);
    if(syllabus && !topics.has(q.topic)) throw Error('unmapped topic');
    group(q.topic).total++;
    rows.set(q.id,{q,seen:false,last:null});
  }
  let assisted=0,provisional=0;
  for(const r of reviews) {
    const row=rows.get(r.card_id);
    if(!row || !Number.isFinite(Date.parse(r.review_datetime))) throw Error('unmapped review');
    const time=Date.parse(r.review_datetime);
    if(time>Date.parse(asOf)) throw Error('future review');
    row.seen=true;
    if(r.assisted===true) assisted++;
    if(r.answer_status!=='verified'||row.q.verified!==true) provisional++;
    if(r.assisted===false && r.answer_status==='verified' && row.q.verified===true &&
       typeof r.correct==='boolean') {
      if(row.last?.time===time && row.last.correct!==r.correct) throw Error('conflicting grade');
      if(!row.last || time>row.last.time) row.last={time,correct:r.correct};
    }
  }
  const due=[],unseen=[],unknownSchedule=[],wrong=[];
  let graded=0;
  for(const [id,row] of rows) {
    const topic=group(row.q.topic);
    if(!row.seen){topic.unseen.push(id);unseen.push(id);continue;}
    topic.seen++;
    if(row.last){graded++;if(!row.last.correct)wrong.push(id);}
    const time=Date.parse(cards[id]?.due);
    if(!Number.isFinite(time)) unknownSchedule.push(id);
    else if(time<=Date.parse(asOf)){due.push({id,time});topic.due.push(id);}
  }
  const seen=rows.size-unseen.length;
  return {expected,available:rows.size,seen,remaining:expected-seen,unseen,
    missing:Array.from({length:expected},(_,i)=>i+1).filter(i=>!numbers.has(i)),
    topics:[...topics.values()],scope:syllabus?'mapped syllabus':'exam only',
    due:due.sort((a,b)=>a.time-b.time||a.id.localeCompare(b.id)).map(x=>x.id),
    unknownSchedule,assisted,provisional,graded,wrong,accuracy:graded?1-wrong.length/graded:null,
    mastery:null,retention:null,examReadiness:null};
}
export function k48Coverage(bank,state,asOf) {
  if(bank.exam_id!=='NHI-RHM-AB48-20250924'||bank.expected_count!==60) throw Error('wrong exam');
  const questions=bank.questions.map(q=>{
    const suffix='Q'+String(q.number).padStart(2,'0');
    if(q.id!==bank.exam_id+'-'+suffix || !Object.hasOwn(state.cards,'K48-'+suffix))
      throw Error('missing mapping');
    return {...q,id:'K48-'+suffix};
  });
  return coverage({questions,expected:bank.expected_count,reviews:state.review_log,cards:state.cards,asOf});
}
