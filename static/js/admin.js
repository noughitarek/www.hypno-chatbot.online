/* ============================================================
   admin.js — Admin panel JS
   Sidebar toggle + persistence
   ============================================================ */

(function () {
  'use strict';

  const STORAGE_KEY = 'admin_sidebar_collapsed';

  function init() {
    const sidebar = document.getElementById('adminSidebar');
    const toggle  = document.getElementById('sidebarToggle');

    if (!sidebar || !toggle) return;

    // Restore state from localStorage
    try {
      if (localStorage.getItem(STORAGE_KEY) === '1') {
        sidebar.classList.add('collapsed');
      }
    } catch (_) {}

    toggle.addEventListener('click', () => {
      const isCollapsed = sidebar.classList.toggle('collapsed');
      try { localStorage.setItem(STORAGE_KEY, isCollapsed ? '1' : '0'); } catch (_) {}
    });

    // On mobile: close sidebar when clicking outside
    document.addEventListener('click', (e) => {
      if (window.innerWidth > 768) return;
      if (!sidebar.contains(e.target) && !toggle.contains(e.target)) {
        sidebar.classList.add('collapsed');
        try { localStorage.setItem(STORAGE_KEY, '1'); } catch (_) {}
      }
    });
  }

  document.addEventListener('DOMContentLoaded', init);

})();