const selector = document.getElementById('asset_select');
const link = document.getElementById('asset_pdf_link');
const endpoint = link.href;
selector.addEventListener('change', () => {
    link.href = selector.value ? endpoint + '?' + new URLSearchParams({asset_id: selector.value}) : endpoint;
});
