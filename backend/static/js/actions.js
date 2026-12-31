document.addEventListener('submit', (event) => {
    const message = event.target.dataset.confirm;
    if (message && !window.confirm(message)) event.preventDefault();
});

document.addEventListener('click', (event) => {
    if (event.target.closest('[data-back]') && document.referrer.startsWith(location.origin + '/')) {
        event.preventDefault();
        history.back();
    }
});
