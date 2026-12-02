/** Compute destinations without changing the current slide or publishing media. */
export function filmNavigation(pages, originPage, pageCount) {
  if (!Array.isArray(pages) || pages.length === 0 ||
      !Number.isInteger(pageCount) || pageCount < 1 ||
      !Number.isInteger(originPage) || originPage < 1 || originPage > pageCount ||
      pages.some(page => !Number.isInteger(page) || page < 1 || page > pageCount)) {
    throw new Error('Invalid film or slide navigation');
  }
  const sorted = [...new Set(pages)].sort((a,b) => a-b);
  if (!sorted.includes(originPage)) throw new Error('Origin slide does not belong to film');
  const after = sorted.at(-1) + 1;
  return {originPage, nextPage: after <= pageCount ? after : null, pages: sorted};
}
