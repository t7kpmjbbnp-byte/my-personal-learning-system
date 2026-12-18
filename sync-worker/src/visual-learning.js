// Server-side study figures. No scripts, remote fonts, user markup or learner identifiers.
import {icons} from './study-icons.js';
const gold='#EDCA86',ivory='#FFF7E6',mint='#82DFCA',rose='#FFACAA';
function esc(s,max=44) {
  if(typeof s!=='string'||!s.trim()||[...s].length>max||/[\x00-\x1F]/.test(s))
    throw Error('invalid or long label');
  return s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
}
function type(x,y,value,size,color=ivory,weight=500,face='Lato',anchor='start') {
  return `<text x="${x}" y="${y}" font-family="${face},sans-serif" font-size="${size}" font-weight="${weight}" fill="${color}" text-anchor="${anchor}">${esc(value,65)}</text>`;
}
function symbol(name,x,y,size,color) {
  if(!Object.hasOwn(icons,name)) throw Error('invalid icon');
  return `<g transform="translate(${x} ${y}) scale(${size/24})" fill="none" stroke="${color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${icons[name]}</g>`;
}
export function figure({title,section,rows,kind,summary,source}) {
  if(!['sequence','compare'].includes(kind)||!Array.isArray(rows)||rows.length<2||rows.length>5)
    throw Error('invalid figure');
  esc(title,28);esc(section,35);esc(summary,47);esc(source,55);
  const height=292+rows.length*119;
  const out=[`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 ${height}" width="1600" height="${height*2}" role="img"><title>${esc(title)}</title>
  <defs><linearGradient id="ink" x2="1" y2="0.8"><stop stop-color="#431625"/><stop offset=".53" stop-color="#191720"/><stop offset="1" stop-color="#0B1820"/></linearGradient></defs>
  <rect width="800" height="${height}" rx="28" fill="url(#ink)"/>
  <g fill="none" stroke="#EDCA86" opacity=".23"><circle cx="760" cy="10" r="127"/><circle cx="760" cy="10" r="106"/><ellipse cx="760" cy="10" rx="176" ry="31" transform="rotate(-32 760 10)"/></g>
  <path d="M681 49l4 15 15 4-15 4-4 15-4-15-15-4 15-4z" fill="#EDCA86"/>`,
  symbol('orbit',39,29,34,gold),type(88,55,section,21,gold,700),
  type(40,122,title,46,ivory,600,'Playfair Display')];
  rows.forEach(({icon,label,detail},i)=>{
    esc(label,31);esc(detail,51);
    const y=155+i*119,c=[gold,mint,rose,'#B8BCFF',ivory][i];
    out.push(`<rect x="36" y="${y}" width="728" height="105" rx="17" fill="#FFFFFF" fill-opacity=".055" stroke="#FFFFFF" stroke-opacity=".13"/>
    <circle cx="93" cy="${y+52}" r="33" fill="${c}" fill-opacity=".1"/>`,
    symbol(icon,74,y+33,38,c),type(149,y+43,label,30,c,700),type(149,y+80,detail,24));
    if(kind==='sequence'&&i<rows.length-1)out.push(`<path d="M93 ${y+90}v28m-8 -9l8 9 8-9" stroke="${c}" stroke-width="2.5" fill="none"/>`);
  });
  out.push(type(40,height-72,summary,26,gold,700),type(40,height-27,source,19,'#BBC4CE'),'</svg>');
  return out.join('');
}
// Separate figure and quiz views so learning cues stay outside independent assessment.
export function present(session,mode,figures=[]) {
  if(mode==='lesson') return figures.map(figure);
  if(mode!=='quiz') throw Error('unsupported mode');
  const {source,quiz,ungraded}=session.lesson;
  const selected=new Set(quiz),held=new Set(ungraded);
  if(source.some(q=>selected.has(q.id)===held.has(q.id)))throw Error('ambiguous grade');
  return source.map(({id,stem,options})=>({id,stem,options:[...options],
    mode:selected.has(id)?'single_select':'ungraded'}));
}
