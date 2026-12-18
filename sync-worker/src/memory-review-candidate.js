// V3 candidate domain API. Deliberately NOT imported by the live Worker.
// Production adapters, OAuth and approval consumption must pass separate release gates.
const clone = x => structuredClone(x);
const canonical = x => JSON.stringify(x && typeof x === 'object' && !Array.isArray(x)
  ? Object.fromEntries(Object.keys(x).sort().map(k => [k, JSON.parse(canonical(x[k]))]))
  : Array.isArray(x) ? x.map(v => JSON.parse(canonical(v))) : x);
const same = (a,b) => a === undefined || b === undefined ? a === b : canonical(a) === canonical(b);
const id = x => typeof x === 'string' && /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(x)
  && !['constructor','prototype','__proto__'].includes(x);
const iso = x => typeof x === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(x)
  && Number.isFinite(Date.parse(x)) && new Date(x).toISOString() === x;
const object = x => x !== null && typeof x === 'object' && !Array.isArray(x);
const err = (status, error) => ({status, body:{error}});
const success = (event, duplicate, reconciled) => ({status:200,body:{
  reviewId:event.input.reviewId, topicId:event.input.topicId, revision:event.next.revision,
  due:event.next.payload.appRecord.fsrs.cards[event.input.cardId].due, duplicate,reconciled
}});
const keys = ['reviewId','topicId','cardId','baseRevision','reviewedAt','rating','evidenceId'];
const valid = x => object(x) && Object.keys(x).length === keys.length && keys.every(k=>Object.hasOwn(x,k))
  && [x.reviewId,x.topicId,x.cardId,x.evidenceId].every(id)
  && Number.isSafeInteger(x.baseRevision) && x.baseRevision >= 0 && x.baseRevision < Number.MAX_SAFE_INTEGER
  && iso(x.reviewedAt) && [1,2,3,4].includes(x.rating);
function validCard(card, old, input) {
  return object(card) && card.card_id === old.card_id && [1,2,3].includes(card.state)
    && (card.step === null || Number.isInteger(card.step) && card.step >= 0)
    && Number.isFinite(card.stability) && card.stability > 0
    && Number.isFinite(card.difficulty) && card.difficulty >= 1 && card.difficulty <= 10
    && iso(card.due) && Date.parse(card.due) >= Date.parse(input.reviewedAt)
    && card.last_review === input.reviewedAt
    && Object.keys(card).every(k=>['card_id','state','step','stability','difficulty','due','last_review'].includes(k));
}
// The executor MUST provide a global exclusive lock across all snapshot/event writers,
// durable pending intent, unique event IDs and CAS. Mock implementation is test-only.
// authorize checks trusted identity, exact topic and immutable approval for commit;
// caller cannot pass a scope, scheduler output, or evidence object in the JSON.
export function createReviewCandidate({store, authorize, evidence, schedule, now = () => new Date().toISOString()}) {
  async function plan(input, subject) {
    const state = await store.readState(input.topicId);
    if (!state || state.topicId !== input.topicId || state.payloadValid === false) return err(409,'state_unavailable');
    if (state.revision !== input.baseRevision) return err(409,'revision_conflict');
    const ns = state.payload?.appRecord?.fsrs;
    if (ns?.version !== 1 || ns.algorithm !== 'FSRS-6' || !object(ns.cards) ||
        Object.hasOwn(state.payload,'fsrs')) return err(409,'unsupported_fsrs_state');
    const old = Object.hasOwn(ns.cards,input.cardId) ? ns.cards[input.cardId] : null;
    if (!object(old) || !Number.isSafeInteger(old.card_id) || (old.last_review !== null && !iso(old.last_review)))
      return err(409,'card_unavailable');
    if (old.last_review && Date.parse(input.reviewedAt) <= Date.parse(old.last_review))
      return err(409,'review_time_conflict');
    const proof = await evidence({subject, input:clone(input)});
    if (!proof || proof.verified !== true || proof.independent !== true || proof.rating !== input.rating)
      return err(422,'review_evidence_unverified');
    const card = await schedule({card:clone(old), rating:input.rating, reviewedAt:input.reviewedAt});
    if (!validCard(card,old,input)) return err(422,'invalid_scheduler_output');
    const next = clone(state);
    next.revision += 1;
    next.payload.appRecord.fsrs.cards[input.cardId] = clone(card);
    if (JSON.stringify(next.payload).length > 150000) return err(413,'payload_too_large');
    // Candidate journal stores delta and exact before/after witness in fixture;
    // production mapping must choose compact witnesses and approved event semantics.
    return {event:{kind:'fsrs_review',input:clone(input),subject,before:state,next,masteryMutation:false}};
  }
  async function execute(mode, input, credential) {
    if (!valid(input)) return err(400,'invalid_review');
    const subject = await authorize({credential,mode,topicId:input.topicId,input:clone(input)});
    if (typeof subject !== 'string' || !subject) return err(403,'denied');
    return store.exclusive(async()=>{
      if (mode === 'prepare') {
        if (await store.pending()) return err(409,'needs_reconciliation');
        if (Date.parse(input.reviewedAt) > Date.parse(now())) return err(400,'future_review');
        const result = await plan(input,subject);
        return result.event ? {status:200,body:{reviewId:input.reviewId,revision:result.event.next.revision,
          due:result.event.next.payload.appRecord.fsrs.cards[input.cardId].due,persistence:'PROPOSAL_ONLY'}} : result;
      }
      const pending = await store.pending();
      if (pending && pending !== input.reviewId) return err(409,'needs_reconciliation');
      let event = await store.readEvent(input.reviewId);
      const duplicate = Boolean(event);
      if (event && (event.kind !== 'fsrs_review' || event.subject !== subject || !same(event.input,input)))
        return err(409,'review_id_conflict');
      if (!event) {
        // Unknown outcome must never automatically append a second event.
        if (pending) return err(409,'needs_reconciliation');
        if (Date.parse(input.reviewedAt) > Date.parse(now())) return err(400,'future_review');
        const result = await plan(input,subject);
        if (!result.event) return result;
        event = result.event;
        await store.setPending(input.reviewId);
        await store.appendEvent(event);
        const readback = await store.readEvent(input.reviewId);
        if (!readback || !same(readback,event)) return err(409,'needs_reconciliation');
      }
      const state = await store.readState(input.topicId);
      if (same(state,event.next)) {
        if (pending || !duplicate) await store.clearPending(input.reviewId);
        return success(event,duplicate,false);
      }
      // Do not trust revision alone (even newer revisions).
      if (!same(state,event.before)) return err(409,'needs_reconciliation');
      if (!pending && duplicate) await store.setPending(input.reviewId);
      if (!await store.compareAndSet(input.topicId,event.before,event.next)) return err(409,'needs_reconciliation');
      if (!same(await store.readState(input.topicId),event.next)) return err(409,'needs_reconciliation');
      await store.clearPending(input.reviewId);
      return success(event,duplicate,duplicate);
    });
  }
  return {prepare:(input,credential)=>execute('prepare',input,credential),
    commit:(input,credential)=>execute('commit',input,credential)};
}
