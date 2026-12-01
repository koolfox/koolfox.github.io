// Timed kinetic captions share the lesson's source order, figures and examples.
function storyboard(slide, title) {
  const scenes = [];
  function add(text, type = 'text', image) {
    text = text.trim();
    if (!text) return;
    scenes.push({ text, type, image, seconds: Math.max(3, Math.ceil(1 + text.split(/\s+/).length / 2.4)) });
  }
  const heading = [...slide.querySelectorAll('h2,h3,h4,h5,h6')].pop()?.textContent || title;
  add(heading, 'title');
  for (const node of slide.querySelectorAll('p,li,pre,tr,label,img')) {
    if (node.closest('[role=status],[aria-live],[hidden]') || node.matches('label[for=own-slide-answer]')) continue;
    if (node.matches('img')) add(node.alt || heading, 'figure', node);
    else if (node.matches('pre')) node.textContent.split('\n').forEach(line => add(line, 'code'));
    else if (node.matches('tr')) {
      const headers = [...node.closest('table').querySelectorAll('thead th')];
      add([...node.cells].map((cell, i) => cell.tagName === 'TD' && headers[i] ? headers[i].textContent + ' — ' + cell.textContent : cell.textContent).join('\n'), 'table');
    } else if (!node.querySelector('p,li,pre,tr')) {
      const sentences = node.textContent.split(/(?<=[؟!?])\s+|(?<=\.)\s+(?!\d)/u);
      sentences.forEach(sentence => add(sentence));
    }
  }
  add('مکث کنید. «' + heading + '» را با یک مثال از همین اسلاید توضیح دهید.', 'recall');
  return scenes;
}

export function mountSlideReview(anchor, slide, title) {
  const scenes = storyboard(slide, title);
  const endTimes = [];
  let duration = 0;
  for (const scene of scenes) endTimes.push(duration += scene.seconds);
  const panel = document.createElement('details');
  panel.className = 'slide-review';
  panel.innerHTML = '<summary>مرور گام به گام</summary><figure><figcaption></figcaption><div class="review-stage"></div></figure><div class="review-controls"><button type="button">پخش</button><input type="range" min="0" step="0.1" aria-label="زمان مرور"><output dir="ltr"></output></div>';
  anchor.before(panel);
  const stage = panel.querySelector('.review-stage');
  const caption = panel.querySelector('figcaption');
  const button = panel.querySelector('button');
  const seek = panel.querySelector('input');
  const output = panel.querySelector('output');
  seek.max = duration;
  let time = 0, active = -1, frame = 0, origin = 0;
  let phrases = [], highlighted = -1;
  const clock = seconds => new Date(Math.floor(seconds) * 1000).toISOString().slice(14, 19);
  function render() {
    const index = endTimes.findIndex(end => end > time);
    const next = index < 0 ? scenes.length - 1 : index;
    if (next !== active) {
      active = next;
      const scene = scenes[next];
      caption.textContent = [title, (next + 1).toLocaleString('fa') + ' / ' + scenes.length.toLocaleString('fa')].join(' · ');
      const card = document.createElement(scene.type === 'code' ? 'pre' : 'div');
      card.className = 'review-card';
      phrases = [];
      highlighted = -1;
      if (scene.type === 'text') {
        // Keep the whole sentence visible as the reading cue advances.
        const words = scene.text.split(/\s+/);
        for (let start = 0; start < words.length; start += 5) {
          const phrase = document.createElement('span');
          phrase.textContent = words.slice(start, start + 5).join(' ');
          card.append(phrase, ' ');
          phrases.push(phrase);
        }
      } else card.textContent = scene.text;
      if (scene.type === 'code') card.dir = 'ltr';
      stage.replaceChildren(...(scene.image ? [scene.image.cloneNode()] : []), card);
    }
    if (phrases.length) {
      const elapsed = time - (endTimes[active - 1] || 0);
      const cue = Math.min(phrases.length - 1, Math.floor(elapsed / scenes[active].seconds * phrases.length));
      if (cue !== highlighted) {
        phrases[highlighted]?.classList.remove('review-cue');
        phrases[cue].classList.add('review-cue');
        highlighted = cue;
      }
    }
    seek.value = time;
    output.value = clock(time) + ' / ' + clock(duration);
  }
  function pause() {
    cancelAnimationFrame(frame);
    frame = 0;
    button.textContent = time >= duration ? 'پخش دوباره' : 'پخش';
  }
  function tick(now) {
    time = Math.min(duration, (now - origin) / 1000);
    render();
    if (time >= duration) pause();
    else frame = requestAnimationFrame(tick);
  }
  button.onclick = () => {
    if (frame) return pause();
    if (time >= duration) time = 0;
    origin = performance.now() - time * 1000;
    button.textContent = 'مکث';
    frame = requestAnimationFrame(tick);
  };
  seek.oninput = () => {
    time = Number(seek.value);
    origin = performance.now() - time * 1000;
    render();
    if (!frame) pause();
  };
  panel.ontoggle = () => { if (!panel.open) pause(); };
  render();
  return () => { pause(); panel.remove(); };
}
