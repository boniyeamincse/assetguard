// The button appears only when JavaScript works.
const password = document.getElementById('id_password');
const show = document.querySelector('.show');

show.hidden = false;
show.addEventListener('click', () => {
    const visible = password.type === 'password';
    password.type = visible ? 'text' : 'password';
    show.textContent = visible ? 'Hide' : 'Show';
    show.setAttribute('aria-pressed', visible);
    password.focus();
});
