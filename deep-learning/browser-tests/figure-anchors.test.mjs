import test from 'node:test';
import assert from 'node:assert/strict';
import {figurePhrase, figureSurface} from '../assets/slide-content.js';

test('caption rendering uses the parallel Persian term and retains language examples',()=>{
  const record={image_text:[{en:'Input; Output; He loved to eat',fa:'ورودی؛ خروجی (Output)؛ او غذا خوردن را دوست داشت',verified:true}]};
  const phrase=part=>figurePhrase(record,{label:0,part});
  assert.deepEqual(phrase(1),{text:'خروجی',source:'Output'});
  assert.equal(phrase(2),null);
  assert.equal(phrase(3),null);
  record.image_text[0].verified=false;
  assert.equal(phrase(0),null);
});

test('only overwrite visible ink on an uninterrupted flat background',()=>{
  const data=new Uint8Array(80*50*4).fill(255);
  const sample=()=>figureSurface({width:80,height:50,data},[.25,.2,.75,.8]);
  const paint=(x,y,rgb)=>data.set(rgb,(y*80+x)*4);
  assert.equal(sample(),null);
  for(let x=30;x<40;x++)for(let y=14;y<30;y++)paint(x,y,[20,35,130]);
  assert.deepEqual(sample(),{background:'rgb(255,255,255)',color:'rgb(20,35,130)'});
  for(let x=45;x<50;x++)for(let y=14;y<30;y++)paint(x,y,[240,15,15]);
  assert.equal(sample(),null);
  for(let x=0;x<80;x++)paint(x,9,[0,0,0]);
  assert.equal(sample(),null);
});

test('short diagram aliases retain the verified translation without duplicating English',()=>{
  const record={image_text:[{en:'DOWN; LOSE; motion',fa:'DOWN (پایین)؛ LOSE (باخت).؛ UP (بالا)',verified:true}]};
  assert.equal(figurePhrase(record,{label:0,part:0}).text,'پایین');
  assert.equal(figurePhrase(record,{label:0,part:1}).text,'باخت');
  assert.equal(figurePhrase(record,{label:0,part:2}).text,'UP (بالا)');
});
