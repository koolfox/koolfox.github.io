import {test} from 'node:test';
import assert from 'node:assert/strict';
import {adaptiveSourcePlan} from '../assets/slide-content.js';

const record={
 lines:['Outline','• First','• Second'],
 blocks:[{kind:'text',source_lines:[0,1,2],fa:'مرور\n• اول\n• دوم'}],
 source_layout:{width:960,height:540,images:[],graphics:[],
 lines:[0,1,2].map(index=>({index,font_size:index?24:44,color:'#ffffff',
 rect:[.08,.1+index*.3,.45,.18+index*.3]}))}
};

test('separated rows retain their source anchors and text',()=>{
 const plan=adaptiveSourcePlan(record);
 assert.equal(plan.reason,null);
 assert.deepEqual(plan.regions.map(r=>r.block.fa),record.blocks[0].fa.split('\n'));
 assert.deepEqual(plan.regions.map(r=>r.lines[0].index),[0,1,2]);
});

test('merged translation preserves both source bullets and displays the translation once',()=>{
 const copy=structuredClone(record);
 copy.blocks[0].fa='مرور\n• اول و دوم';
 const plan=adaptiveSourcePlan(copy);
 assert.deepEqual(plan.regions.flatMap(r=>r.block.source_lines),[0]);
 assert.deepEqual(plan.deferred.map(b=>b.fa),['• اول و دوم']);
});
