import test from 'node:test';
import assert from 'node:assert/strict';
import {availableApprovedFilms} from '../assets/approved-film-catalog.mjs';

const root=new URL('https://example.org/deep-learning/');
const id='s05-translation-dialogue';
const film={id,session:'s05',title:'فیلم',pages:[5,6],video:`assets/media/${id}.mp4`,captions:`assets/media/${id}.fa.vtt`};

test('only a complete player, film, and caption set is offered',async()=>{
 let seen=[];
 const yes=async(url,options)=>{seen.push([url,options.method]);return {ok:true}};
 assert.equal((await availableApprovedFilms({films:[film]},root,yes)).length,1);
 assert.equal(seen.length,3);
 assert.ok(seen.every(([,method])=>method==='HEAD'));
 const noCaptions=async url=>({ok:!url.endsWith('.fa.vtt')});
 assert.deepEqual(await availableApprovedFilms({films:[film]},root,noCaptions),[]);
});
test('rejects malformed ids, paths and pages before requesting assets',async()=>{
 let calls=0;const request=async()=>{calls++;return {ok:true}};
 const bad=[{...film,id:'s05-unknown-dialogue'},{...film,video:'https://evil.invalid/a.mp4'},
            {...film,pages:[77]}];
 assert.deepEqual(await availableApprovedFilms({films:bad},root,request),[]);
 assert.equal(calls,0);
});
