import test from 'node:test';
import assert from 'node:assert/strict';
import {figure,present} from '../src/visual-learning.js';
const row={icon:'atom',label:'Sample',detail:'Small & large'};
const chart={title:'So sánh',section:'Test',kind:'compare',rows:[row,row],summary:'Recall',source:'Example'};
test('escape labels and reject external icons',()=>{
 const svg=figure({...chart,title:'<script>'});
 assert.match(svg,/&lt;script&gt;/);assert.match(svg,/Small &amp; large/);
 assert.doesNotMatch(svg,/<script|href=/);
 assert.throws(()=>figure({...chart,rows:[row,{...row,icon:'constructor'}]}));
});
test('bounded layout, stable output and sequence connectors',()=>{
 assert.throws(()=>figure({...chart,title:'x'.repeat(100)}));
 assert.equal(figure(chart),figure(chart));
 assert.match(present({},'lesson',[{...chart,kind:'sequence'}])[0],/v28m-8/);
});
test('quiz view excludes keys and lesson hints and retains ungraded source',()=>{
 const lesson={source:['x','y'].map(id=>({id,stem:'Question',options:['a','b','c','d'],key:'hidden'})),
 quiz:['y'],ungraded:['x']};
 const output=present({lesson},'quiz',[chart]);
 assert.deepEqual(output.map(q=>q.mode),['ungraded','single_select']);
 assert.doesNotMatch(JSON.stringify(output),/hidden|Recall/);
 lesson.quiz.push('x');assert.throws(()=>present({lesson},'quiz'));
});
