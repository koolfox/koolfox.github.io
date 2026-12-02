// This catalog is generated from approved, hash-verified build inputs.
const allowed = /^s05-(?:translation|local-features|convolution|channels|pooling|training|lenet)-dialogue$/;
export async function availableApprovedFilms(data, courseRoot, request = fetch) {
 if (!Array.isArray(data?.films)) return [];
 const entries = data.films.filter(entry => typeof entry?.id==='string' && allowed.test(entry.id)
   && entry.session==='s05' && typeof entry.title==='string' && entry.title.trim()
   && Array.isArray(entry.pages) && entry.pages.length && entry.pages.every(p=>Number.isInteger(p)&&p>=1&&p<=76)
   && entry.video===`assets/media/${entry.id}.mp4` && entry.captions===`assets/media/${entry.id}.fa.vtt`);
 const checked = await Promise.all(entries.map(async entry=>{
  try {
   const paths=[`animations/${entry.id}/`,entry.video,entry.captions];
   const responses=await Promise.all(paths.map(path=>request(new URL(path,courseRoot).href,{method:'HEAD'})));
   return responses.every(response=>response.ok) ? {...entry,kind:'animations'} : null;
  } catch { return null; }
 }));
 return checked.filter(Boolean);
}

// Keep the older page playable directly; hide its button only where its
// verified replacement is available on this specific slide.
const replacements = {
  'convolution':'s05-convolution-dialogue',
  'convolution-code':'s05-convolution-dialogue',
  'pooling-s05p48':'s05-pooling-dialogue',
};
export function hasNewerFilm(entry, page, approvedFilms) {
 const replacement=replacements[entry.id];
 return entry.session==='s05' && Boolean(replacement) && approvedFilms.some(
  film=>film.id===replacement && film.session==='s05' && film.pages.includes(page));
}
