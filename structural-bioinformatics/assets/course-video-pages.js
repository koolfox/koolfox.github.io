// Measure with the same fonts used to record. Each page carries its own dwell time.
export const proseFont = '20px sans-serif';
export const codeFont = '19px monospace';

export function slidePages(slide, context, fallback) {
  const pages = [];
  function add(lines, code = false, image = null) {
    for (let start = 0; start < lines.length; start += 3) {
      const rows = lines.slice(start,start+3);
      const words = rows.join(' ').trim().split(/\s+/).length;
      pages.push({rows, code, image, seconds:Math.max(image ? 5 : 3, words/2.5, code ? rows.join('').length/12 : 0)});
    }
  }
  function layout(text, code=false, image=null) {
    context.font = code ? codeFont : proseFont;
    const lines = [];
    for (const logical of (code ? text.replace(/\t/g,'    ') : text.trim().replace(/\s+/g,' ')).split('\n')) {
      let line = '';
      const tokens = code ? [...logical] : logical.match(/\S+\s*/gu) || [];
      for (const token of tokens) {
        if (line && context.measureText(line+token).width > 660) {
          lines.push(line); line='';
        }
        line += token;
      }
      lines.push(line);
    }
    add(lines,code,image);
  }
  let pending = '';
  function flush() {
    if (pending.trim()) layout(pending);
    pending='';
  }
  function visit(node) {
    if (node.nodeType===Node.TEXT_NODE) {pending+=node.textContent; return;}
    if (node.nodeType!==Node.ELEMENT_NODE || node.matches('[hidden],[role=status],textarea,input,script,style')) return;
    const block = node.matches('p,li,div,pre,tr,summary,figure,figcaption,h1,h2,h3,h4,h5,h6,button,label,option,br,img');
    if (block) flush();
    if (node.matches('pre')) layout(node.textContent,true);
    else if (node.matches('img')) layout(node.alt || fallback,false,node);
    else if (node.matches('tr')) layout([...node.cells].map(cell=>cell.textContent.trim()).join('  |  '));
    else node.childNodes.forEach(visit);
    if (block) flush();
  }
  visit(slide); flush();
  if (!pages.length) layout(fallback);
  return pages;
}
