document.addEventListener('DOMContentLoaded', function() {
    const sidebar = document.getElementById('sidebar');
    const sidebarToggle = document.getElementById('sidebar-toggle');
    const sidebarClose = document.getElementById('sidebar-close');
    const sidebarOverlay = document.getElementById('sidebar-overlay');

    // Toggle sidebar on mobile
    sidebarToggle.addEventListener('click', function() {
        sidebar.classList.toggle('open');
        sidebarOverlay.style.display = sidebar.classList.contains('open') ? 'block' : 'none';
        sidebarOverlay.classList.toggle('show');
    });

    // Close sidebar
    sidebarClose.addEventListener('click', function() {
        sidebar.classList.remove('open');
        sidebarOverlay.style.display = 'none';
        sidebarOverlay.classList.remove('show');
    });

    // Close sidebar when clicking overlay
    sidebarOverlay.addEventListener('click', function() {
        sidebar.classList.remove('open');
        sidebarOverlay.style.display = 'none';
        sidebarOverlay.classList.remove('show');
    });



    // Accordion functionality for dropdowns
    const dropdownToggles = sidebar.querySelectorAll('.dropdown-toggle');
    dropdownToggles.forEach(toggle => {
        toggle.addEventListener('click', function(e) {
            e.preventDefault();

            const menuId = this.getAttribute('data-toggle');
            const menu = document.getElementById(menuId);

            // Close all other menus (accordion behavior)
            document.querySelectorAll('.submenu.open').forEach(openMenu => {
                if (openMenu.id !== menuId) {
                    openMenu.classList.remove('open');
                }
            });

            document.querySelectorAll('.dropdown-toggle.open').forEach(openToggle => {
                if (openToggle !== this) {
                    openToggle.classList.remove('open');
                }
            });

            // Toggle current menu
            menu.classList.toggle('open');
            this.classList.toggle('open');
        });
    });

    // Close sidebar on mobile when clicking a link
    const navLinks = sidebar.querySelectorAll('a.nav-link, .submenu-link');
    navLinks.forEach(link => {
        link.addEventListener('click', function() {
            if (window.innerWidth <= 768) {
                sidebar.classList.remove('open');
                sidebarOverlay.style.display = 'none';
                sidebarOverlay.classList.remove('show');
            }
        });
    });
});
