import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync, spawnSync} from 'node:child_process';
import {mkdtempSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {videoEncodingArgs} from './video-encoding.mjs';

const hasTools = ['ffmpeg','ffprobe'].every(tool => spawnSync(tool,['-version']).status === 0);
test('the last image stays visible through the narration', {skip:!hasTools}, () => {
  const dir=mkdtempSync(path.join(tmpdir(),'lesson5-encode-test-'));
  try {
    const png=fileURLToPath(new URL('../../assets/university-logo.png',import.meta.url));
    const frames=path.join(dir,'frames.txt');
    const audio=path.join(dir,'audio.wav');
    const video=path.join(dir,'video.mp4');
    const quote = p => p.replaceAll("'", "'\\''");
    writeFileSync(frames, [0.7,0.7,0.71].map(seconds=>`file '${quote(png)}'\nduration ${seconds}\n`).join('')+`file '${quote(png)}'\n`);
    execFileSync('ffmpeg',['-y','-v','error','-f','lavfi','-i','sine=frequency=440:duration=2.11','-c:a','pcm_s16le',audio]);
    execFileSync('ffmpeg', videoEncodingArgs(frames,audio,video,2.11));
    const probe=JSON.parse(execFileSync('ffprobe',['-v','error','-show_entries','stream=codec_type,duration','-of','json',video],{encoding:'utf8'}));
    const v=Number(probe.streams.find(s=>s.codec_type==='video').duration);
    const a=Number(probe.streams.find(s=>s.codec_type==='audio').duration);
    assert.ok(v >= a, `video ${v}s ended before audio ${a}s`);
    assert.ok(v-a <= 1/12 + .001, `last frame was extended too far: ${v-a}s`);
  } finally {rmSync(dir,{recursive:true,force:true});}
});
