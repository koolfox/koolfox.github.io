import test from 'node:test';
import assert from 'node:assert/strict';
import {filmNavigation} from './film-navigation.mjs';

test('returns to the current slide or the slide after the film topic',()=>{
  assert.deepEqual(filmNavigation([12,10,11,12],11,76),{originPage:11,nextPage:13,pages:[10,11,12]});
  assert.deepEqual(filmNavigation([75,76],76,76),{originPage:76,nextPage:null,pages:[75,76]});
});
test('does not offer an unrelated or invalid origin',()=>{
  assert.throws(()=>filmNavigation([10,11],12,76));
  assert.throws(()=>filmNavigation([77],77,76));
});
