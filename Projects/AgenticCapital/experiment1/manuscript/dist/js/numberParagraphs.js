/**
 * Dynamic section.paragraph numbering (workingpapers/JSModules/numberParagraphs.js standard).
 * Skips .no-number paragraphs, paragraphs immediately following blockquotes,
 * and paragraphs inside dynamically imported asset containers or #Bibliography.
 */
document.addEventListener('DOMContentLoaded', () => {
  const sections = document.querySelectorAll('.section_div');
  sections.forEach((section, sectionIndex) => {
    if (section.id === 'Abstract' || section.id === 'Bibliography' || section.id === 'Footnotes') {
      return;
    }
    const header = section.querySelector('h2');
    const match = header && header.textContent.match(/^(\d+)\s*\./);
    if (!match) {
      return;
    }
    const sectionNumber = match[1];
    let paraCount = 1;
    section.querySelectorAll('p').forEach(p => {
      if (p.classList.contains('no-number')) return;
      if (p.closest('.imported-asset')) return;
      if (p.previousElementSibling && p.previousElementSibling.tagName === 'BLOCKQUOTE') return;
      const numNode = document.createTextNode(`${sectionNumber}.${paraCount} `);
      p.insertBefore(numNode, p.firstChild);
      paraCount++;
    });
  });
});
