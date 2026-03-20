/* ============================================================
   app.js — Global JS
   ============================================================ */

(function () {
  'use strict';

  // ── Flash auto-dismiss ──────────────────────────────────────
  function initFlash() {
    const flashes = document.querySelectorAll('.flash');
    flashes.forEach((el, i) => {
      // Stagger dismiss
      setTimeout(() => {
        el.style.transition = 'opacity 0.4s ease, transform 0.4s ease, margin 0.4s ease, padding 0.4s ease';
        el.style.opacity = '0';
        el.style.transform = 'translateY(-4px)';
        el.style.marginBottom = '0';
        el.style.paddingTop = '0';
        el.style.paddingBottom = '0';
        setTimeout(() => el.remove(), 420);
      }, 4000 + i * 300);
    });
  }

  // ── Password strength meter ────────────────────────────────
  function initPasswordStrength() {
    const fields = document.querySelectorAll('input[type="password"][name="password"]');
    fields.forEach(input => {
      // Create strength indicator
      const wrap = document.createElement('div');
      wrap.className = 'password-strength';
      const bar = document.createElement('div');
      bar.className = 'password-strength__bar';
      wrap.appendChild(bar);
      input.parentNode.insertBefore(wrap, input.nextSibling);

      input.addEventListener('input', () => {
        const val = input.value;
        const score = getPasswordScore(val);
        wrap.className = 'password-strength';
        if (val.length === 0) return;
        if (score < 2) wrap.classList.add('password-strength--weak');
        else if (score < 4) wrap.classList.add('password-strength--medium');
        else wrap.classList.add('password-strength--strong');
      });
    });
  }

  function getPasswordScore(password) {
    let score = 0;
    if (password.length >= 8)  score++;
    if (password.length >= 12) score++;
    if (/[A-Z]/.test(password)) score++;
    if (/[0-9]/.test(password)) score++;
    if (/[^A-Za-z0-9]/.test(password)) score++;
    return score;
  }

  // ── Confirm dialogs (data-confirm attribute) ───────────────
  function initConfirm() {
    document.addEventListener('submit', (e) => {
      const form = e.target;
      const msg = form.dataset.confirm;
      if (msg && !window.confirm(msg)) {
        e.preventDefault();
      }
    });

    // Also support on buttons/links
    document.addEventListener('click', (e) => {
      const el = e.target.closest('[data-confirm]');
      if (!el || el.tagName === 'FORM') return;
      const msg = el.dataset.confirm;
      if (msg && !window.confirm(msg)) {
        e.preventDefault();
      }
    });
  }

  // ── Animate page elements on load ─────────────────────────
  function initAnimations() {
    const targets = document.querySelectorAll(
      '.auth-card, .admin-page, .admin-stats__card, .admin-module-card'
    );
    targets.forEach((el, i) => {
      el.style.animationDelay = `${i * 40}ms`;
      el.classList.add('animate-in');
    });
  }

  // ── Active nav link ────────────────────────────────────────
  function initActiveNav() {
    const current = window.location.pathname;
    document.querySelectorAll('nav a').forEach(a => {
      const href = a.getAttribute('href');
      if (href && current.startsWith(href) && href !== '/') {
        a.classList.add('active');
      }
    });
  }

  // ── Init ───────────────────────────────────────────────────
  document.addEventListener('DOMContentLoaded', () => {
    initFlash();
    initPasswordStrength();
    initConfirm();
    initAnimations();
    initActiveNav();
  });

})();