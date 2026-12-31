(function () {
    const all = document.getElementById('tick-all');
    const boxes = [...document.querySelectorAll('input[name="users"]')];
    const action = document.querySelector('select[name="action"][form="bulk"]');
    const role = document.querySelector('select[name="role"][form="bulk"]');
    const update = () => {
        const ticked = boxes.filter((box) => box.checked).length;
        const changesRole = action.value === 'change_role';
        document.getElementById('bulk').hidden = !ticked;
        role.parentElement.hidden = !changesRole;
        all.disabled = !boxes.length;
        all.checked = ticked > 0 && ticked === boxes.length;
        all.indeterminate = ticked > 0 && ticked < boxes.length;
        document.getElementById('ticked').textContent = ticked;
        document.getElementById('apply').disabled = !ticked || !action.value || (changesRole && !role.value);
    };
    all.addEventListener('change', () => {
        boxes.forEach((box) => { box.checked = all.checked; });
        update();
    });
    [...boxes, action, role].forEach((field) => field.addEventListener('change', update));
    update();
    window.addEventListener('pageshow', update); // the browser restores ticks after "back"
})();
