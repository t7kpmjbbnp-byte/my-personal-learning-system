// Candidate Payload JSON codec. Only use after authenticated journal reads.
// Digests detect inconsistent projections. They do not authenticate the writer.
function ordered(value) {
  if (Array.isArray(value)) return value.map(ordered);
  if (value && typeof value === 'object')
    return Object.fromEntries(Object.keys(value).sort().map(k=>[k,ordered(value[k])]));
  return value;
}
async function digest(value) {
  const bytes=new TextEncoder().encode(JSON.stringify(ordered(value)));
  const hash=await crypto.subtle.digest('SHA-256',bytes);
  return Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('');
}
function apply(state,input,card) {
  const next=structuredClone(state);
  const cards=next.payload.appRecord.fsrs.cards;
  if (state.topicId!==input.topicId || state.revision!==input.baseRevision ||
      !Object.hasOwn(cards,input.cardId) || cards[input.cardId].card_id!==card.card_id ||
      card.last_review!==input.reviewedAt) throw Error('invalid projection');
  cards[input.cardId]=structuredClone(card);
  next.revision++;
  return next;
}
export async function encodeReview(event) {
  const {kind,subject,input,before,next}=event;
  const card=next.payload.appRecord.fsrs.cards[input.cardId];
  if (kind!=='fsrs_review' || event.masteryMutation!==false ||
      await digest(apply(before,input,card))!==await digest(next)) throw Error('invalid projection');
  const delta={version:1,kind,subject,input,card,base:await digest(before),target:await digest(next)};
  return JSON.stringify({...delta,checksum:await digest(delta)});
}
export async function recoverReview(json,state) {
  const {checksum,...delta}=JSON.parse(json);
  if (delta.version!==1 || delta.kind!=='fsrs_review' || checksum!==await digest(delta))
    throw Error('invalid journal');
  const current=await digest(state);
  if (current===delta.target) return {duplicate:true,state};
  if (current!==delta.base) throw Error('needs reconciliation');
  const next=apply(state,delta.input,delta.card);
  if (await digest(next)!==delta.target) throw Error('invalid projection');
  return {duplicate:false,state:next};
}
