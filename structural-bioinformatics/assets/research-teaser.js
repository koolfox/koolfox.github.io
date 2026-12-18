const slides=[...document.querySelectorAll('main article')];let current=0;
slides.forEach((slide,i)=>{const n=slide.querySelector('.deck-number');if(n)n.textContent=`${i+1} / ${slides.length}`});
function show(n){current=Math.max(0,Math.min(slides.length-1,n));slides.forEach((s,i)=>s.classList.toggle('active',i===current));document.querySelector('#count').textContent=`${current+1} / ${slides.length}`;document.querySelector('#prev').disabled=current===0;document.querySelector('#next').disabled=current===slides.length-1;history.replaceState(null,'','#slide='+(current+1))}
document.querySelector('#prev').addEventListener('click',()=>show(current-1));document.querySelector('#next').addEventListener('click',()=>show(current+1));
document.addEventListener('keydown',e=>{if(e.key==='ArrowLeft'||e.key==='PageDown')show(current+1);if(e.key==='ArrowRight'||e.key==='PageUp')show(current-1)});
const start=Number(new URLSearchParams(location.hash.slice(1)).get('slide'));show(Number.isInteger(start)&&start>0?start-1:0);
window.addEventListener('hashchange',()=>{const n=Number(new URLSearchParams(location.hash.slice(1)).get('slide'));if(Number.isInteger(n)&&n>0&&n-1!==current)show(n-1)});
