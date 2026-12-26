/* MealMet Frontend Interactions (AJAX Cart, Coupon Copy, Navbar, Toasts) */

(function () {
    'use strict';

    function getCsrfToken() {
        const match = document.cookie.match(/csrftoken=([^;]+)/);
        if (match) return decodeURIComponent(match[1]);
        const input = document.querySelector('input[name="csrfmiddlewaretoken"]');
        return input ? input.value : '';
    }

    function showToast(message, type = 'info') {
        let container = document.getElementById('mm-toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'mm-toast-container';
            document.body.appendChild(container);
        }
        const el = document.createElement('div');
        el.className = `mm-toast ${type}`;
        const icon = type === 'success' ? 'bi-check-circle-fill text-success'
            : type === 'error' ? 'bi-exclamation-triangle-fill text-danger'
            : 'bi-bag-check-fill text-warning';
        el.innerHTML = `<i class="bi ${icon}"></i><span>${message}</span>`;
        container.appendChild(el);
        setTimeout(() => {
            el.style.transition = 'opacity 0.3s ease, transform 0.3s ease';
            el.style.opacity = '0';
            el.style.transform = 'translateY(10px)';
            setTimeout(() => el.remove(), 320);
        }, 3200);
    }

    window.mealmetToast = showToast;

    // Navbar scroll elevation
    const navbar = document.querySelector('.mm-navbar');
    if (navbar) {
        window.addEventListener('scroll', () => {
            navbar.classList.toggle('scrolled', window.scrollY > 12);
        }, { passive: true });
    }

    // Copy coupon code buttons
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-copy-coupon]');
        if (!btn) return;
        const code = btn.getAttribute('data-copy-coupon');
        if (navigator.clipboard && window.isSecureContext) {
            navigator.clipboard.writeText(code).then(() => {
                showToast(`Coupon "${code}" copied! Paste at cart or checkout.`, 'success');
            });
        } else {
            const temp = document.createElement('textarea');
            temp.value = code;
            document.body.appendChild(temp);
            temp.select();
            document.execCommand('copy');
            temp.remove();
            showToast(`Coupon "${code}" copied! Paste at cart or checkout.`, 'success');
        }
        const orig = btn.innerHTML;
        btn.innerHTML = '<i class="bi bi-check2"></i> Copied';
        setTimeout(() => { btn.innerHTML = orig; }, 1600);
    });

    // AJAX Add to Cart forms
    document.addEventListener('submit', (e) => {
        const form = e.target.closest('form.js-add-to-cart');
        if (!form) return;
        e.preventDefault();

        const btn = form.querySelector('button[type="submit"]');
        const originalHtml = btn ? btn.innerHTML : '';
        if (btn) {
            btn.disabled = true;
            btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Adding...';
        }

        fetch(form.action, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCsrfToken(),
                'X-Requested-With': 'XMLHttpRequest',
                'Accept': 'application/json',
            },
            body: new FormData(form),
        })
        .then(async (res) => {
            if (res.redirected && res.url.includes('/accounts/login')) {
                window.location.href = res.url;
                return null;
            }
            if (!res.ok) {
                throw new Error('Please log in to add items to your cart.');
            }
            return res.json();
        })
        .then((data) => {
            if (!data) return;
            if (data.ok) {
                document.querySelectorAll('.js-cart-count').forEach((badge) => {
                    badge.textContent = data.cart_item_count;
                });
                showToast(data.message, 'success');
                if (btn) {
                    btn.innerHTML = '<i class="bi bi-check-lg me-1"></i>Added';
                    setTimeout(() => {
                        btn.innerHTML = originalHtml;
                        btn.disabled = false;
                    }, 1100);
                }
            }
        })
        .catch(() => {
            if (btn) {
                btn.innerHTML = originalHtml;
                btn.disabled = false;
            }
            form.submit();
        });
    });

    // Quick-fill saved address on checkout page
    document.addEventListener('click', (e) => {
        const card = e.target.closest('[data-fill-address]');
        if (!card) return;
        const fields = {
            'id_full_name': card.dataset.name,
            'id_phone': card.dataset.phone,
            'id_address_line': card.dataset.address,
            'id_landmark': card.dataset.landmark,
            'id_city': card.dataset.city,
            'id_state': card.dataset.state,
            'id_pincode': card.dataset.pincode,
        };
        Object.entries(fields).forEach(([id, val]) => {
            const input = document.getElementById(id);
            if (input && val !== undefined) input.value = val;
        });
        document.querySelectorAll('[data-fill-address]').forEach((el) => el.classList.remove('border-danger', 'bg-soft-mm'));
        card.classList.add('border-danger', 'bg-soft-mm');
        showToast('Delivery address filled!', 'success');
    });

    // Show/hide password toggle buttons
    document.addEventListener('click', (e) => {
        const btn = e.target.closest('[data-toggle-password]');
        if (!btn) return;
        const targetId = btn.getAttribute('data-toggle-password');
        const input = document.getElementById(targetId);
        if (!input) return;
        const icon = btn.querySelector('i');
        if (input.type === 'password') {
            input.type = 'text';
            if (icon) { icon.classList.remove('bi-eye'); icon.classList.add('bi-eye-slash'); }
            btn.setAttribute('aria-label', 'Hide password');
        } else {
            input.type = 'password';
            if (icon) { icon.classList.remove('bi-eye-slash'); icon.classList.add('bi-eye'); }
            btn.setAttribute('aria-label', 'Show password');
        }
    });

    // Confirm delete dialogs
    document.addEventListener('submit', (e) => {
        const form = e.target.closest('form[data-confirm]');
        if (!form) return;
        if (!window.confirm(form.getAttribute('data-confirm'))) {
            e.preventDefault();
        }
    });
})();
