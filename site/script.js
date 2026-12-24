const theme = document.querySelector('#theme');
const modes = ['system', 'light', 'dark'];
const labels = ['системная', 'светлая', 'тёмная'];
let mode = 'system';
try { const saved = localStorage.getItem('incy-theme'); if (modes.includes(saved)) mode = saved; } catch {}
function applyTheme() {
  document.documentElement.dataset.theme = mode;
  theme.textContent = `Тема: ${labels[modes.indexOf(mode)]}`;
}
applyTheme();
theme.hidden = false;
theme.addEventListener('click', () => {
  mode = modes[(modes.indexOf(mode) + 1) % modes.length];
  try { localStorage.setItem('incy-theme', mode); } catch {}
  applyTheme();
});
const status = document.querySelector('#status');
let timer;
document.querySelectorAll('[data-copy]').forEach(button => button.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(button.dataset.copy);
    status.textContent = 'Ссылка скопирована';
  } catch {
    window.prompt('Скопировать ссылку:', button.dataset.copy);
    return;
  }
  clearTimeout(timer);
  timer = setTimeout(() => { status.textContent = ''; }, 2500);
}));
