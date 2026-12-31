document.addEventListener("DOMContentLoaded", function() {
    // Add Bootstrap classes to all form inputs automatically
    const inputs = document.querySelectorAll(':is(#assetForm, #vulnForm) input:not([type="hidden"]):not([type="checkbox"]), :is(#assetForm, #vulnForm) textarea');
    inputs.forEach(input => {
        input.classList.add('form-control');
    });

    const selects = document.querySelectorAll(':is(#assetForm, #vulnForm) select');
    selects.forEach(select => {
        select.classList.add('form-select');
    });

    // Add subtle focus animations
    const allFields = document.querySelectorAll('.form-control, .form-select');
    allFields.forEach(field => {
        field.addEventListener('focus', function() {
            const parent = this.closest('.form-group-custom');
            if(parent) {
                parent.style.transform = 'translateX(5px)';
                parent.style.transition = 'transform 0.3s ease';
            }
        });
        field.addEventListener('blur', function() {
            const parent = this.closest('.form-group-custom');
            if(parent) {
                parent.style.transform = 'translateX(0)';
            }
        });
    });
});
