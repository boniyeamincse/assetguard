document.querySelectorAll('.chart-switch').forEach((button) => {
    const card = button.closest('.chart-card');
    const plot = card.querySelector('.bar-list');
    const table = card.querySelector('.chart-table');
    button.hidden = false;
    button.addEventListener('click', () => {
        plot.hidden = !plot.hidden;
        table.hidden = !plot.hidden;
        button.setAttribute('aria-pressed', String(plot.hidden));
        button.textContent = plot.hidden ? 'View as chart' : 'View as table';
    });
});
document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') event.target.closest('.bar-row')?.classList.add('dismissed');
});
document.querySelectorAll('.bar-row').forEach((row) => {
    for (const name of ['focus', 'mouseenter']) {
        row.addEventListener(name, () => row.classList.remove('dismissed'));
    }
});
