(() => {
  const { caseHref, caseLabel } = document.currentScript.dataset;
  const originalAction = () => [...document.querySelectorAll('main a[href]')].find(
    link => !link.closest('.mobile-case-access') &&
      link.getAttribute('href') === caseHref && link.textContent.trim() === caseLabel
  );
  const install = () => {
    const heading = document.querySelector('main h1') || document.querySelector('header h1') || document.querySelector('h1');
    if (!heading || !originalAction()) return false;
    if (document.querySelector('.mobile-case-access')) return true;
    const row = document.createElement('p');
    row.className = 'mobile-case-access';
    const link = document.createElement('a');
    link.href = caseHref;
    link.textContent = caseLabel;
    link.addEventListener('click', event => {
      const action = originalAction();
      if (action) { event.preventDefault(); action.click(); }
    });
    row.append(link);
    heading.after(row);
    return true;
  };
  if (!install()) {
    const observer = new MutationObserver(() => { if (install()) observer.disconnect(); });
    observer.observe(document.body, { childList: true, subtree: true });
  }
})();
