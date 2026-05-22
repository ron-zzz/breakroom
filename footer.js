(function () {
    var pathname = window.location.pathname;
    var isIndexPage = /index\.html$/.test(pathname) || pathname === '/' || /appdev-final[\/\\]?$/.test(pathname);
    var inShopPages = pathname.indexOf('/shop_pages/') !== -1 || pathname.indexOf('\\shop_pages\\') !== -1;
    var prefix  = inShopPages ? '../' : '';
    var faqHref = isIndexPage ? '#faq' : prefix + 'index.html#faq';

    var role    = (localStorage.getItem('user_role') || '').toLowerCase();
    var isOwner = role === 'owner';

    // ── Inject TC modal CSS
    var style = document.createElement('style');
    style.textContent = [
        '.tc-overlay{display:none;position:fixed;inset:0;background:rgba(0,0,0,.6);z-index:9999;justify-content:center;align-items:center;}',
        '.tc-overlay.active{display:flex;}',
        '.tc-modal-box{background:#fff;border-radius:14px;width:90%;max-width:580px;max-height:80vh;overflow:hidden;display:flex;flex-direction:column;position:relative;box-shadow:0 24px 64px rgba(0,0,0,.22);}',
        '.tc-modal-close{position:absolute;top:14px;right:14px;background:none;border:none;font-size:1.2rem;cursor:pointer;color:#888;line-height:1;transition:color .15s;padding:4px;}',
        '.tc-modal-close:hover{color:#1f2a44;}',
        '.tc-tabs{display:flex;padding:20px 24px 0;border-bottom:2px solid #e5e7eb;}',
        '.tc-tab{background:none;border:none;cursor:pointer;padding:8px 18px 12px;font-size:.88rem;font-weight:600;color:#718096;position:relative;transition:color .15s;font-family:inherit;}',
        '.tc-tab.active{color:#1f2a44;}',
        '.tc-tab.active::after{content:"";position:absolute;bottom:-2px;left:0;right:0;height:2px;background:#1f2a44;border-radius:2px 2px 0 0;}',
        '.tc-tab:hover:not(.active){color:#2d3f66;}',
        '.tc-content{padding:20px 24px 24px;overflow-y:auto;flex:1;}',
        '.tc-content h2{color:#1f2a44;font-size:1.1rem;margin-bottom:12px;}',
        '.tc-content p,.tc-content li{font-size:.9rem;line-height:1.7;color:#444;}',
        '.tc-content ul{padding-left:20px;margin-bottom:12px;}'
    ].join('');
    document.head.appendChild(style);

    // ── Inject TC modal HTML
    if (!document.getElementById('tc-modal-overlay')) {
        var overlay = document.createElement('div');
        overlay.id = 'tc-modal-overlay';
        overlay.className = 'tc-overlay';
        overlay.innerHTML = '<div class="tc-modal-box">'
            + '<button class="tc-modal-close" id="tc-close-btn">✕</button>'
            + '<div class="tc-tabs">'
            +   '<button class="tc-tab active" data-tc="tos">Terms of Service</button>'
            +   '<button class="tc-tab" data-tc="privacy">Privacy Policy</button>'
            + '</div>'
            + '<div class="tc-content" id="tc-tos">'
            +   '<h2>Terms of Service</h2>'
            +   '<p>Last updated: May 2026</p>'
            +   '<p>By using BreakRoom, you agree to the following terms:</p>'
            +   '<ul>'
            +     '<li>You must be at least 13 years old to use this platform.</li>'
            +     '<li>You are responsible for maintaining the security of your account.</li>'
            +     '<li>Bookings are subject to venue availability and cancellation policies.</li>'
            +     '<li>BreakRoom reserves the right to suspend accounts that violate our guidelines.</li>'
            +     '<li>All payments are processed securely. Refunds are subject to our refund policy.</li>'
            +     '<li>We may update these terms at any time. Continued use means you accept the changes.</li>'
            +   '</ul>'
            +   '<p>For questions, contact us at redacted1@example.com.</p>'
            + '</div>'
            + '<div class="tc-content" id="tc-privacy" style="display:none">'
            +   '<h2>Privacy Policy</h2>'
            +   '<p>Last updated: May 2026</p>'
            +   '<p>BreakRoom takes your privacy seriously. Here\'s how we handle your data:</p>'
            +   '<ul>'
            +     '<li>We collect your name, email, and booking history to provide our services.</li>'
            +     '<li>Your data is never sold to third parties.</li>'
            +     '<li>We use cookies to improve your browsing experience.</li>'
            +     '<li>You can request deletion of your account and data at any time.</li>'
            +     '<li>Payment information is processed securely and not stored on our servers.</li>'
            +     '<li>We may share anonymized data for analytics purposes only.</li>'
            +   '</ul>'
            +   '<p>For privacy concerns, contact us at redacted1@example.com.</p>'
            + '</div>'
            + '</div>';
        overlay.addEventListener('click', function (e) { if (e.target === overlay) closeTCModal(); });
        overlay.querySelector('#tc-close-btn').addEventListener('click', function () { closeTCModal(); });
        overlay.querySelectorAll('.tc-tab').forEach(function (btn) {
            btn.addEventListener('click', function () { switchTCTab(this.dataset.tc, this); });
        });
        document.body.appendChild(overlay);
    }

    window.openTCModal = function (tab) {
        document.getElementById('tc-modal-overlay').classList.add('active');
        switchTCTab(tab || 'tos');
    };
    window.closeTCModal = function () {
        document.getElementById('tc-modal-overlay').classList.remove('active');
    };
    window.switchTCTab = function (tab, btn) {
        document.querySelectorAll('#tc-modal-overlay .tc-content').forEach(function (c) { c.style.display = 'none'; });
        document.querySelectorAll('#tc-modal-overlay .tc-tab').forEach(function (t) { t.classList.remove('active'); });
        var content = document.getElementById('tc-' + tab);
        if (content) content.style.display = '';
        if (btn) {
            btn.classList.add('active');
        } else {
            var targetBtn = document.querySelector('#tc-modal-overlay .tc-tab[data-tc="' + tab + '"]');
            if (targetBtn) targetBtn.classList.add('active');
        }
    };

    // ── Inject login-notice modal CSS
    var noticeStyle = document.createElement('style');
    noticeStyle.textContent = [
        '.br-notice-overlay{display:flex;position:fixed;inset:0;z-index:10000;background:rgba(15,22,40,.6);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);align-items:center;justify-content:center;opacity:0;pointer-events:none;transition:opacity .28s ease;}',
        '.br-notice-overlay.active{opacity:1;pointer-events:all;}',
        '.br-notice-modal{background:#fff;border-radius:20px;width:100%;max-width:420px;padding:36px 32px 28px;box-shadow:0 24px 64px rgba(15,22,40,.25);text-align:center;font-family:Inter,sans-serif;transform:scale(.85) translateY(20px);opacity:0;transition:transform .3s cubic-bezier(.34,1.56,.64,1),opacity .28s ease;}',
        '.br-notice-overlay.active .br-notice-modal{transform:scale(1) translateY(0);opacity:1;}',
        '.br-notice-icon{font-size:2.8rem;margin-bottom:14px;}',
        '.br-notice-modal h3{font-size:1.25rem;color:#1f2a44;margin-bottom:10px;}',
        '.br-notice-modal p{font-size:.92rem;color:#4a5568;margin-bottom:24px;line-height:1.6;}',
        '.br-notice-actions{display:flex;gap:10px;}',
        '.br-notice-btn{flex:1;border:none;border-radius:10px;padding:12px 0;font-size:.92rem;font-weight:700;font-family:Inter,sans-serif;cursor:pointer;transition:background .15s;}',
        '.br-notice-btn-primary{background:#1f2a44;color:#fff;}',
        '.br-notice-btn-primary:hover{background:#2d3f68;}',
        '.br-notice-btn-secondary{background:#f4f6fb;color:#4a5568;font-weight:600;}',
        '.br-notice-btn-secondary:hover{background:#e8eaf2;}'
    ].join('');
    document.head.appendChild(noticeStyle);

    // ── Inject login-notice modal HTML
    if (!document.getElementById('br-notice-overlay')) {
        var noticeOverlay = document.createElement('div');
        noticeOverlay.id = 'br-notice-overlay';
        noticeOverlay.className = 'br-notice-overlay';
        noticeOverlay.innerHTML = '<div class="br-notice-modal">'
            + '<div class="br-notice-icon">🔒</div>'
            + '<h3>Log in to add to cart</h3>'
            + '<p>You need to be logged in to add items to your cart.</p>'
            + '<div class="br-notice-actions">'
            +   '<button class="br-notice-btn br-notice-btn-secondary" id="br-notice-cancel">Cancel</button>'
            +   '<button class="br-notice-btn br-notice-btn-primary" id="br-notice-login">Log in</button>'
            + '</div>'
            + '</div>';
        noticeOverlay.addEventListener('click', function (e) { if (e.target === noticeOverlay) closeBrNotice(); });
        noticeOverlay.querySelector('#br-notice-cancel').addEventListener('click', function () { closeBrNotice(); });
        noticeOverlay.querySelector('#br-notice-login').addEventListener('click', function () {
            closeBrNotice();
            var parts = window.location.pathname.replace(/\\/g, '/').split('/');
            var filename = parts[parts.length - 1];
            var redirectTo = inShopPages ? 'shop_pages/' + filename : filename;
            sessionStorage.setItem('login_redirect', redirectTo);
            window.location.href = inShopPages ? '../login.html' : 'login.html';
        });
        document.body.appendChild(noticeOverlay);
    }

    function closeBrNotice() {
        var el = document.getElementById('br-notice-overlay');
        if (el) el.classList.remove('active');
    }
    window.showLoginNotice = function () {
        var el = document.getElementById('br-notice-overlay');
        if (el) el.classList.add('active');
    };

    // ── Fix footer links
    document.querySelectorAll('.footer_section a').forEach(function (a) {
        var text = a.textContent.trim();
        if (text === 'FAQ') {
            a.href = faqHref;
        }
        if (text === 'Terms & Conditions') {
            a.href = '#';
            a.addEventListener('click', function (e) { e.preventDefault(); openTCModal('tos'); });
        }
        if (text === 'Shop' && isOwner) {
            var li = a.closest('li');
            if (li) li.style.display = 'none';
        }
    });
})();
