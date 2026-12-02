import { synthesize, timedCaptions, narrationLead } from './course-voice.js';
import { drawExample } from './course-video-scenes.js';

import { slidePages, proseFont, codeFont } from './course-video-pages.js';

const host = document.querySelector('#lesson-slide');
const panel = document.createElement('details');
panel.innerHTML = '<summary>فیلم با گفتار فارسی و دانلود WebM</summary><button type="button">ساخت فیلم این اسلاید</button> <button type="button" class="silent">ساخت نسخهٔ بی‌صدا</button> <span role="status"></span><canvas width="720" height="448" hidden></canvas><video controls playsinline hidden></video><a hidden>دانلود فیلم WebM</a> <a hidden class="captions">دانلود زیرنویس فارسی</a>';
host.before(panel);
const button = panel.querySelector('button');
const silent = panel.querySelector('.silent');
const status = panel.querySelector('span');
const canvas = panel.querySelector('canvas');
const video = panel.querySelector('video');
const link = panel.querySelector('a');
for (const node of [canvas, video]) node.style.cssText = 'width:100%;max-width:720px;height:auto;vertical-align:middle';
const captions = panel.querySelector('.captions');
const c = canvas.getContext('2d');
let current, cancel, url;

function reset() {
  cancel?.();
  if (captions.href) URL.revokeObjectURL(captions.href);
  captions.removeAttribute('href');
  captions.hidden = true;
  video.pause();
  video.removeAttribute('src');
  video.load();
  if (url) URL.revokeObjectURL(url);
  url = null;
  link.removeAttribute('href');
  video.hidden = canvas.hidden = link.hidden = true;
  button.disabled = silent.disabled = false;
  status.textContent = '';
}
function sync() {
  const slide = host.querySelector(':scope > :not([hidden])');
  if (slide === current) return;
  reset();
  current = slide;
  panel.hidden = !slide;
}
new MutationObserver(sync).observe(host, {childList:true, subtree:true, attributes:true, attributeFilter:['hidden']});
sync();

function wrap(text, width) {
  const lines = [];
  let line = '';
  for (const word of text.trim().split(/\s+/)) {
    if (line && c.measureText(line + ' ' + word).width > width) {
      lines.push(line); line = '';
    }
    line = line ? line + ' ' + word : word;
  }
  if (line) lines.push(line);
  return lines;
}

async function record(voiced) {
  const slide = current;
  if (!slide) return;
  const codecs = voiced ? ['vp9,opus','vp8,opus'] : ['vp9','vp8'];
  const type = codecs.map(codec => 'video/webm;codecs='+codec)
    .find(mime => window.MediaRecorder?.isTypeSupported(mime));
  if (!type || !canvas.captureStream) {
    status.textContent = 'ضبط WebM در این مرورگر پشتیبانی نمی‌شود.'; return;
  }
  reset();
  const topic = Number(document.querySelector('#lesson-select').value);
  const index = [...host.children].indexOf(slide) + 1;
  const heading = [...slide.querySelectorAll('h1,h2,h3,h4,h5,h6')].at(-1)?.textContent || document.querySelector('#lesson-title').textContent;
  const pages = slidePages(slide,c,heading);
  let seconds=0;

  let pageIndex=0;
  function paint(t) {
    while (pageIndex+1<pages.length && t>=pages[pageIndex].end) pageIndex++;
    const page=pages[pageIndex];
    const progress='در حال ساخت فیلم · صفحهٔ '+(pageIndex+1).toLocaleString('fa')+' از '+pages.length.toLocaleString('fa');
    if (status.textContent!==progress) status.textContent=progress;
    c.fillStyle='#132434'; c.fillRect(0,0,720,448);
    c.save(); c.translate(0,62); c.direction='ltr';
    const {title, explanation} = drawExample(c,topic,Math.min(1,(t-page.end+page.seconds)/page.seconds));
    c.restore();
    if (page.figure) {
      c.fillStyle='#132434'; c.fillRect(0,68,720,185);
      const scale=Math.min(670/page.figure.naturalWidth,178/page.figure.naturalHeight);
      const w=page.figure.naturalWidth*scale, h=page.figure.naturalHeight*scale;
      c.drawImage(page.figure,(720-w)/2,68+(185-h)/2,w,h);
    }
    c.direction='rtl'; c.textAlign='right';
    c.fillStyle='#ffc768'; c.font='18px sans-serif'; c.fillText('مثال شماتیک · '+title,690,30,660);
    c.fillStyle='white'; c.font='bold 23px sans-serif'; c.fillText(heading,690,65,660);
    c.font='21px sans-serif'; wrap(page.figure ? 'شکل منبع این اسلاید' : explanation,660).slice(0,2).forEach((s,i)=>c.fillText(s,690,262+i*28));
    c.fillStyle='#253d50'; c.fillRect(0,308,720,140);
    c.fillStyle='#69e1bc'; c.font='17px sans-serif'; c.fillText('از متن اسلاید '+index.toLocaleString('fa'),690,337);
    c.fillStyle='white'; c.font=page.code ? codeFont : proseFont;
    c.direction=page.code ? 'ltr' : 'rtl'; c.textAlign=page.code ? 'left' : 'right';
    page.rows.forEach((s,i)=>c.fillText(s,page.code ? 30 : 690,365+i*29,660));
  }
  let stream, recorder, frame, active = true;
  let audio, worker;
  const abort = new AbortController();
  function stop() {
    worker?.terminate();
    abort.abort();
    document.removeEventListener('visibilitychange', visibility);
    if (audio) void audio.close();
    active = false;
    cancelAnimationFrame(frame);
    if (recorder?.state === 'recording') recorder.stop();
    stream?.getTracks().forEach(track=>track.stop());
    cancel = null;
  }
  function visibility() {
    if (document.hidden && voiced && active) {
      failed();
      status.textContent='ضبط متوقف شد. هنگام ساخت فیلم این زبانه را باز نگه دارید.';
    }
  }
  document.addEventListener('visibilitychange', visibility);
  cancel = stop;
  function failed() {
    stop(); canvas.hidden=true; button.disabled=silent.disabled=false;
    status.textContent='ساخت فیلم ناموفق بود. دوباره تلاش کنید یا نسخهٔ بی‌صدا را انتخاب کنید.';
  }
  try {
    button.disabled=silent.disabled=true; canvas.hidden=false;
    status.textContent='در حال ساخت فیلم…';
    if (voiced) {
      status.textContent='در حال آماده‌سازی گفتار فارسی…';
      audio = new AudioContext();
      await audio.resume();
      if (!active) return;
      worker = new Worker(new URL('./course-voice-worker.js', import.meta.url), {type:'module'});
      const waves = await synthesize(worker, pages, abort.signal);
      worker.terminate();
      for (const [i, wave] of waves.entries()) {
        const buffer = await audio.decodeAudioData(wave);
        if (!active) return;
        if (!buffer.getChannelData(0).some(sample => Math.abs(sample) > .001)) throw new Error('Silent narration');
        pages[i].buffer = buffer;
        pages[i].seconds = Math.max(pages[i].seconds, buffer.duration + .2);
      }
    }
    for (const page of pages) page.end = seconds += page.seconds;
    for (const page of pages) {
      if (!page.image?.src || new URL(page.image.src).origin!==location.origin) continue;
      const figure=new Image();
      figure.crossOrigin='anonymous';
      figure.src=page.image.src;
      try { await figure.decode(); page.figure=figure; } catch { /* Keep the source description. */ }
      if (!active) return;
    }
    paint(0);
    stream=canvas.captureStream(15);
    const destination = audio?.createMediaStreamDestination();
    if (destination) stream.addTrack(destination.stream.getAudioTracks()[0]);
    recorder=new MediaRecorder(stream,{mimeType:type,videoBitsPerSecond:1200000});
    const chunks=[];
    recorder.ondataavailable=e=>{ if(e.data.size) chunks.push(e.data); };
    recorder.onerror=()=>{ if(active) failed(); };
    recorder.onstop=()=>{
      if(!active) return;
      if(!chunks.length){failed();return;}
      stop();
      url=URL.createObjectURL(new Blob(chunks,{type:'video/webm'}));
      video.src=link.href=url; link.download='topic-'+topic+'-slide-'+index+(voiced ? '' : '-silent')+'.webm';
      if (voiced) {
        captions.href = URL.createObjectURL(new Blob([timedCaptions(pages, topic, index)], {type:'text/vtt;charset=utf-8'}));
        captions.download = link.download.replace('.webm','.fa.vtt');
        captions.hidden = false;
      }
      video.hidden=link.hidden=false; canvas.hidden=true; button.disabled=silent.disabled=false;
      status.textContent='فیلم آماده است.';
    };
    recorder.start();
    const start = audio ? audio.currentTime + narrationLead : 0;
    if (audio) {
      for (const page of pages) {
        const source = audio.createBufferSource();
        source.buffer = page.buffer;
        source.connect(destination);
        source.start(start + page.end - page.seconds);
      }
    }
    let previous=performance.now(), elapsed=0;
    function tick(now) {
      // A suspended tab must resume the same page instead of skipping source material.
      elapsed += Math.min(.25,Math.max(0,(now-previous)/1000));
      previous=now;
      const t=Math.min(seconds,audio ? Math.max(0,audio.currentTime-start) : elapsed);
      paint(t);
      if(t>=seconds) recorder.stop();
      else frame=requestAnimationFrame(tick);
    }
    frame=requestAnimationFrame(tick);
  } catch { if (active) failed(); }
}
button.onclick = () => record(true);
silent.onclick = () => record(false);
