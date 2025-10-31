(function(){
  const btn = document.getElementById('copy-link-btn');
  if (!btn) return;
  const url = btn.dataset.url || window.location.href;
  const status = document.getElementById('copy-status');
  btn.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(url);
      status.textContent = 'Copied!';
      setTimeout(()=>status.textContent='',1500);
    } catch {
      status.textContent = 'Copy failed — right-click and copy instead.';
    }
  });
})();
