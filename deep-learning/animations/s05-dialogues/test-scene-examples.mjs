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
