(() => {
  "use strict";
  const get = selector => document.querySelector(selector);
  const slides = Array.from(document.querySelectorAll("main article"));
  const bibliography = slides.findIndex(s => s.classList.contains("bibliography"));
  const number = i => (i + 1).toLocaleString("fa-IR") + " / " + slides.length.toLocaleString("fa-IR");
  let current = 0;
  let originLink;

  slides.forEach((slide, i) => {
    const label = slide.querySelector(".deck-number");
    if (label) label.textContent = number(i);
  });
  function show(i, ref = null) {
    current = Math.min(slides.length - 1, Math.max(0, i));
    slides.forEach((s, j) => s.classList.toggle("active", j === current));
    get("#count").textContent = current ? number(current) : "جلد";
    get("#prev").disabled = current === 0;
    get("#next").disabled = current === slides.length - 1;
    get("#refs").textContent = current === bibliography ? "بازگشت" : "منابع";
    const hash = ref ? "#" + ref.id : "#slide=" + (current + 1);
    if (location.hash !== hash) history.replaceState(null, "", hash);
    get("main").scrollTop = 0;
    if (ref) {
      ref.tabIndex = -1;
      ref.focus({preventScroll:true});
      ref.scrollIntoView({block:"nearest"});
    }
  }
  function fromHash() {
    const target = document.getElementById(location.hash.slice(1));
    if (target?.matches(".refs li")) return show(bibliography, target);
    const n = Number(new URLSearchParams(location.hash.slice(1)).get("slide"));
    show(Number.isInteger(n) && n > 0 ? n - 1 : 0);
  }
  function references(anchor = null) {
    if (current === bibliography) {
      const link = originLink;
      originLink = null;
      show(link ? link.i : bibliography - 1);
      (link?.button || get("#refs")).focus({preventScroll:true});
      get("main").scrollTop = link?.offset || 0;
    } else {
      originLink = {i:current, button:anchor, offset:get("main").scrollTop};
      show(bibliography, anchor && document.getElementById(anchor.hash.slice(1)));
    }
  }
  document.querySelectorAll("sup a").forEach(a => a.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    references(a);
  }));
  document.querySelectorAll(".refs a").forEach(a => {
    a.target = "_blank";
    a.rel = "noopener noreferrer";
  });
  get("#refs").onclick = () => references();
  get("#prev").onclick = () => show(current - 1);
  get("#next").onclick = () => show(current + 1);
  get("#screen").hidden = !document.fullscreenEnabled;
  get("#screen").onclick = () => document.fullscreenElement ?
    document.exitFullscreen() : document.documentElement.requestFullscreen();
  document.addEventListener("fullscreenchange", () => {
    get("#screen").textContent = document.fullscreenElement ? "خروج" : "تمام صفحه";
  });
  document.addEventListener("keydown", event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (current === bibliography && (event.key === "Escape" || event.key === "Backspace")) {
      event.preventDefault();
      references();
      return;
    }
    const targets = {
      ArrowLeft:current + 1, ArrowRight:current - 1,
      PageDown:current + 1, PageUp:current - 1, Home:0, End:slides.length - 1
    };
    if (Object.hasOwn(targets, event.key)) {
      event.preventDefault();
      originLink = null;
      show(targets[event.key]);
    }
  });
  window.addEventListener("hashchange", fromHash);
  fromHash();
})();
