(function () {
    const invite = document.getElementById('id_invite');
    const update = () => { document.getElementById('passwords').hidden = invite.checked; };
    invite.addEventListener('change', update);
    window.addEventListener('pageshow', update);
})();
