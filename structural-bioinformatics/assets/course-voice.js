// The visible caption is the synthesis input. Code and punctuation-only pages
// get a Persian lead-in so a visual example always has audible context.
export function captionFor(page) {
  const text = page.rows.join(' ').trim();
  if (page.code) return 'نمونه کد. ' + text;
  return /[\u0600-\u06ff]/u.test(text) ? text : 'متن اسلاید. ' + text;
}

export function synthesize(worker, pages, signal) {
  return new Promise((resolve, reject) => {
    const waves = [];
    signal.addEventListener('abort', () => reject(new Error('Cancelled')), {once:true});
    worker.onerror = () => reject(new Error('Voice runtime unavailable'));
    worker.onmessage = ({data}) => {
      if (data.error) reject(new Error(data.error));
      else if (data.done && waves.length === pages.length) resolve(waves);
      else if (data.wave) waves.push(data.wave);
      else reject(new Error('Incomplete narration'));
    };
    worker.postMessage(pages.map(captionFor));
  });
}

export const narrationLead = .1;

export function timedCaptions(pages, topic, slide) {
  const stamp = seconds => new Date(Math.round(seconds * 1000)).toISOString().slice(11,23);
  const cues = pages.map(page => {
    const start = narrationLead + page.end - page.seconds;
    const text = captionFor(page).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
    return stamp(start) + ' --> ' + stamp(start + page.buffer.duration) + '\n' + text;
  });
  return ['WEBVTT', 'NOTE espeak-ng@1.0.2 voice=fa speed=155 topic=' + topic + ' slide=' + slide, ...cues].join('\n\n') + '\n';
}
