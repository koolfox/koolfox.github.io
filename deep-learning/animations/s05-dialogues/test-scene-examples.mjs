import test from 'node:test';
import assert from 'node:assert/strict';
import {kernel, convolution, convolutionWithKernel, poolingWithFirstValue} from './scenes.mjs';

test('changing a shared filter weight affects positions according to their inputs',()=>{
  const changed=kernel.map(row=>row.slice());
  changed[0][0]=2;
  const result=convolutionWithKernel(changed);
  assert.equal(convolution[0][0],4);
  assert.equal(result[0][0],5);
  assert.equal(convolution[1][0],2);
  assert.equal(result[1][0],2);
});

test('changing the first pooling entry from one to two retains the maximum six',()=>{
  assert.equal(poolingWithFirstValue(1),6);
  assert.equal(poolingWithFirstValue(2),6);
});

test('pooling output-size and backward-pass scenes show their own topics',async()=>{
  const {drawScene}=await import('./scenes.mjs');
  const labels=[];
  const ctx={setTransform(){},clearRect(){},scale(){},fillRect(){},fillText(text){labels.push(String(text))}};
  const canvas={width:780,height:780,getContext(){return ctx}};
  drawScene(canvas,{id:'s05-pooling-dialogue',step:8});
  assert.ok(labels.some(text=>text.includes('out =')));
  assert.ok(labels.some(text=>text.includes('حاشیه')));
  labels.length=0;
  drawScene(canvas,{id:'s05-training-dialogue',step:7});
  assert.ok(labels.some(text=>text.includes('max(1, 2, 5, 6) = 6')));
  assert.ok(labels.some(text=>text.includes('گرادیان به خانه ۶')));
  assert.ok(!labels.some(text=>text.includes('y₁ = w')));
});
