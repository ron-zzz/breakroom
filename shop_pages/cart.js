// ── Cart state
let cart = [];

// ── DOM refs (populated on DOMContentLoaded)
let badge, headerCount, cartItemsEl, cartEmpty, cartFooter;
let cartView, checkoutView, confirmView;
let fabBtn;

// ── Load cart: DB if logged in, else localStorage
async function loadCart() {
    const uid = localStorage.getItem('user_id');
    if (uid) {
        try {
            const res = await fetch(`http://localhost:5004/cart/${uid}`);
            const d   = await res.json();
            if (d.success) {
                cart = d.items.map(i => ({
                    id:     i.cart_item_id,
                    name:   i.item_name,
                    cat:    i.item_cat    || '',
                    price:  i.item_price  || 0,
                    imgSrc: i.item_img    || '',
                    qty:    i.quantity,
                    maxQty: i.stock_limit != null ? i.stock_limit : Infinity
                }));
            }
        } catch (err) {
            console.warn('[Cart] Could not load cart from server:', err);
        }
    } else {
        cart = JSON.parse(localStorage.getItem('breakroom_cart') || '[]');
    }
    updateCartUI();
    // FIX #1: attachAddToCart is no longer needed here — we use event delegation below.
}

// ── Add item to cart (with stock check)
async function addToCart(item) {
    const existing   = cart.find(c => c.name === item.name);
    const currentQty = existing ? existing.qty : 0;
    const max        = item.maxQty != null ? item.maxQty
                     : (existing?.maxQty != null ? existing.maxQty : Infinity);
    if (max === 0)         { showToast('Out of stock');            return; }
    if (currentQty >= max) { showToast('Maximum stock reached');   return; }

    const uid = localStorage.getItem('user_id');
    if (uid) {
        try {
            const res = await fetch(`http://localhost:5004/cart/${uid}/items`, {
                method:  'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    name:        item.name,
                    price:       item.price,
                    img:         item.imgSrc,
                    cat:         item.cat,
                    stock_limit: item.maxQty === Infinity ? null : item.maxQty
                })
            });
            const d = await res.json();
            if (d.success) {
                if (existing) { existing.qty++; existing.id = d.cart_item_id; }
                else cart.push({ ...item, qty: 1, id: d.cart_item_id });
            } else {
                console.warn('[Cart] Add item failed:', d.message);
            }
        } catch (err) {
            console.warn('[Cart] Network error adding item:', err);
            showToast('Could not reach server — try again');
            return;
        }
    } else {
        if (existing) existing.qty++;
        else cart.push({ ...item, qty: 1, id: Date.now() + Math.random() });
        localStorage.setItem('breakroom_cart', JSON.stringify(cart));
    }
    updateCartUI();
    showToast(item.name);
    flashFab();
}

// ── Remove one item
async function removeFromCart(id) {
    const uid = localStorage.getItem('user_id');
    if (uid) {
        try {
            await fetch(`http://localhost:5004/cart/items/${id}`, { method: 'DELETE' });
        } catch (err) {
            console.warn('[Cart] Network error removing item:', err);
        }
    }
    cart = cart.filter(c => String(c.id) !== String(id));
    if (!uid) localStorage.setItem('breakroom_cart', JSON.stringify(cart));
    updateCartUI();
}

// ── Change quantity (stock-checked on increase)
async function changeQty(id, delta) {
    const item = cart.find(c => String(c.id) === String(id));
    if (!item) return;
    if (delta > 0 && item.qty >= (item.maxQty != null ? item.maxQty : Infinity)) {
        showToast('Maximum stock reached');
        return;
    }
    const newQty = item.qty + delta;
    const uid    = localStorage.getItem('user_id');
    if (uid) {
        try {
            if (newQty <= 0) {
                await fetch(`http://localhost:5004/cart/items/${id}`, { method: 'DELETE' });
                cart = cart.filter(c => String(c.id) !== String(id));
            } else {
                await fetch(`http://localhost:5004/cart/items/${id}`, {
                    method:  'PATCH',
                    headers: { 'Content-Type': 'application/json' },
                    body:    JSON.stringify({ quantity: newQty })
                });
                item.qty = newQty;
            }
        } catch (err) {
            console.warn('[Cart] Network error updating quantity:', err);
        }
    } else {
        item.qty = newQty;
        if (item.qty <= 0) cart = cart.filter(c => String(c.id) !== String(id));
        localStorage.setItem('breakroom_cart', JSON.stringify(cart));
    }
    updateCartUI();
}

// ── FIX #1: Event delegation — handles buttons added/moved by filter re-renders
//    Replaces attachAddToCart() entirely. One listener on document handles all pages.
function setupProductCardDelegation() {
    document.addEventListener('click', function(e) {
        const btn = e.target.closest('.shop_prod-btn');
        if (!btn) return;
        e.preventDefault();
        e.stopPropagation();
        const card      = btn.closest('.shop_prod-card');
        if (!card) return;
        const name      = card.querySelector('h3')?.textContent.trim()                    || 'Product';
        const cat       = card.querySelector('.shop_prod-cat')?.textContent.trim()         || '';
        const priceText = card.querySelector('.shop_prod-price-now')?.textContent.trim()   || '₱0';
        const price     = parseInt(priceText.replace(/[₱,]/g, ''))                         || 0;
        const imgSrc    = card.querySelector('.shop_prod-img img')?.src                    || '';
        const stockText = card.dataset.stock || '';
        const m         = stockText.match(/\((\d+)\s+left\)/i);
        const maxQty    = m ? parseInt(m[1])
                        : (stockText.toLowerCase().includes('out of stock') ? 0 : Infinity);
        addToCart({ name, cat, price, imgSrc, maxQty });
    });
}

// Keep attachAddToCart as a no-op for backward compat in case any page calls it
function attachAddToCart() {}

// ── Render cart modal contents
function updateCartUI() {
    if (!badge) return;
    const totalQty = cart.reduce((s, c) => s + c.qty, 0);
    const subtotal  = cart.reduce((s, c) => s + c.price * c.qty, 0);
    const shipping  = cart.length > 0 ? 150 : 0;
    const total     = subtotal + shipping;

    badge.textContent       = totalQty;
    badge.style.display     = totalQty > 0 ? 'flex' : 'none';
    headerCount.textContent = totalQty + ' item' + (totalQty !== 1 ? 's' : '');

    cartEmpty.style.display   = cart.length === 0 ? 'flex'  : 'none';
    cartItemsEl.style.display = cart.length === 0 ? 'none'  : 'block';
    cartFooter.style.display  = cart.length === 0 ? 'none'  : 'block';

    cartItemsEl.innerHTML = cart.map(item => {
        const atMax = item.maxQty != null && item.qty >= item.maxQty;
        return `
        <div class="cart-item" data-id="${item.id}">
            <div class="cart-item-img">
                ${item.imgSrc
                    ? `<img src="${item.imgSrc}" alt="${item.name}" onerror="this.style.display='none'">`
                    : '🎱'}
            </div>
            <div class="cart-item-info">
                <div class="cart-item-name">${item.name}</div>
                <div class="cart-item-cat">${item.cat}</div>
                <div class="cart-item-price">₱${(item.price * item.qty).toLocaleString()}</div>
            </div>
            <div class="cart-item-controls">
                <div class="cart-qty-row">
                    <button class="cart-qty-btn" data-id="${item.id}" data-delta="-1">−</button>
                    <span class="cart-qty-val">${item.qty}</span>
                    <button class="cart-qty-btn" data-id="${item.id}" data-delta="1"
                        ${atMax ? 'disabled style="opacity:0.35;cursor:not-allowed"' : ''}>+</button>
                </div>
                <button class="cart-remove-btn" data-remove="${item.id}">Remove</button>
            </div>
        </div>`;
    }).join('');

    cartItemsEl.querySelectorAll('.cart-qty-btn').forEach(b => {
        b.addEventListener('click', () => changeQty(b.dataset.id, parseInt(b.dataset.delta)));
    });
    cartItemsEl.querySelectorAll('.cart-remove-btn').forEach(b => {
        b.addEventListener('click', () => removeFromCart(b.dataset.remove));
    });

    document.getElementById('cart-subtotal').textContent = '₱' + subtotal.toLocaleString();
    document.getElementById('cart-shipping').textContent = shipping ? '₱' + shipping.toLocaleString() : 'Free';
    document.getElementById('cart-total').textContent    = '₱' + total.toLocaleString();
}

// ── Checkout pre-fill
async function prefillCheckout() {
    const uid = localStorage.getItem('user_id');
    if (!uid) {
        const fullName = (localStorage.getItem('user_name') || '').trim();
        const spaceIdx = fullName.indexOf(' ');
        document.getElementById('co-fname').value = spaceIdx > -1 ? fullName.slice(0, spaceIdx) : fullName;
        document.getElementById('co-lname').value = spaceIdx > -1 ? fullName.slice(spaceIdx + 1) : '';
        const email = localStorage.getItem('user_email') || '';
        document.getElementById('co-email').value = email === 'undefined' ? '' : email;
        return;
    }
    try {
        const res = await fetch(`http://localhost:5003/user/${uid}`);
        const d   = await res.json();
        if (d.success) {
            const full     = d.user.full_name || '';
            const spaceIdx = full.indexOf(' ');
            setReadonlyField('co-fname', spaceIdx > -1 ? full.slice(0, spaceIdx) : full);
            setReadonlyField('co-lname', spaceIdx > -1 ? full.slice(spaceIdx + 1) : '');
            setReadonlyField('co-email', d.user.email || '');
        }
    } catch (err) {
        console.warn('[Cart] Could not prefill checkout:', err);
    }
}

function setReadonlyField(id, value) {
    if (!value) return;
    const el    = document.getElementById(id);
    el.value    = value;
    el.readOnly = true;
    el.classList.add('co-prefilled');
}

function buildCheckoutSummary() {
    const subtotal = cart.reduce((s, c) => s + c.price * c.qty, 0);
    const shipping = 150;
    document.getElementById('co-subtotal').textContent = '₱' + subtotal.toLocaleString();
    document.getElementById('co-shipping').textContent = '₱' + shipping.toLocaleString();
    document.getElementById('co-total').textContent    = '₱' + (subtotal + shipping).toLocaleString();
    document.getElementById('co-items-list').innerHTML = cart.map(item =>
        `<div class="co-item-row">
            <span>${item.name} × ${item.qty}</span>
            <span>₱${(item.price * item.qty).toLocaleString()}</span>
        </div>`
    ).join('');
}

// ── Helpers
function openCart()  { showView('cart'); document.getElementById('cart-overlay').classList.add('open'); document.body.style.overflow = 'hidden'; }
function closeCart() { document.getElementById('cart-overlay').classList.remove('open'); document.body.style.overflow = ''; }
function showView(v) {
    cartView.style.display      = v === 'cart'     ? 'flex' : 'none';
    checkoutView.style.display  = v === 'checkout' ? 'flex' : 'none';
    confirmView.style.display   = v === 'confirm'  ? 'flex' : 'none';
}
function flashFab() {
    fabBtn.classList.remove('flash');
    void fabBtn.offsetWidth;
    fabBtn.classList.add('flash');
}
let toastTimer;
function showToast(msg) {
    let toast = document.getElementById('cart-toast');
    if (!toast) {
        toast = document.createElement('div');
        toast.className = 'cart-toast';
        toast.id        = 'cart-toast';
        document.body.appendChild(toast);
    }
    toast.innerHTML = `<strong>${msg}</strong>`;
    clearTimeout(toastTimer);
    toast.classList.add('show');
    toastTimer = setTimeout(() => toast.classList.remove('show'), 2200);
}

// ── Wire up everything once DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    const overlay = document.getElementById('cart-overlay');
    fabBtn        = document.getElementById('cart-fab-btn');
    const closeBtn= document.getElementById('cart-close-btn');
    badge         = document.getElementById('cart-badge');
    headerCount   = document.getElementById('cart-header-count');
    cartItemsEl   = document.getElementById('cart-items');
    cartEmpty     = document.getElementById('cart-empty');
    cartFooter    = document.getElementById('cart-footer');
    cartView      = document.getElementById('cart-view');
    checkoutView  = document.getElementById('checkout-view');
    confirmView   = document.getElementById('confirm-view');

    // FIX #1: Set up event delegation once — works for all cards including after filter re-renders
    setupProductCardDelegation();

    fabBtn.addEventListener('click',  () => openCart());
    closeBtn.addEventListener('click', closeCart);
    overlay.addEventListener('click', e => { if (e.target === overlay) closeCart(); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape') closeCart(); });

    // Checkout navigation
    document.getElementById('go-to-checkout').addEventListener('click', async () => {
        buildCheckoutSummary();
        await prefillCheckout();
        showView('checkout');
    });
    document.getElementById('back-to-cart').addEventListener('click', () => showView('cart'));

    // FIX #2: Payment method — toggle active class AND check the radio input so :checked works
    document.querySelectorAll('.checkout-payment-card').forEach(label => {
        label.addEventListener('click', () => {
            document.querySelectorAll('.checkout-payment-card').forEach(c => c.classList.remove('active'));
            label.classList.add('active');
            // Ensure the hidden radio inside this label is checked
            const radio = label.querySelector('input[type="radio"]');
            if (radio) radio.checked = true;
        });
    });

    // Place order
    document.getElementById('place-order-btn').addEventListener('click', async () => {
        const fname   = document.getElementById('co-fname').value.trim();
        const email   = document.getElementById('co-email').value.trim();
        const address = document.getElementById('co-address').value.trim();
        if (!fname || !email || !address) {
            alert('Please fill in at least your name, email, and address.');
            return;
        }
        const orderId  = 'BR-' + Date.now().toString(36).toUpperCase();
        document.getElementById('confirm-order-id').textContent = 'Order ID: ' + orderId;
        const subtotal = cart.reduce((s, c) => s + c.price * c.qty, 0);
        const uid      = localStorage.getItem('user_id');

        // FIX #2: Read payment from the checked radio (works because we sync it above)
        const selectedPayment = document.querySelector('input[name="payment"]:checked')?.value || 'cod';

        if (uid) {
            try {
                const orderRes = await fetch('http://localhost:5004/orders', {
                    method:  'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        user_id:  parseInt(uid),
                        order_id: orderId,
                        items:    cart.map(c => ({ name: c.name, qty: c.qty, price: c.price })),
                        total:    subtotal + 150,
                        payment:  selectedPayment
                    })
                });
                const orderData = await orderRes.json();
                if (!orderData.success) {
                    console.warn('[Cart] Order save failed:', orderData.message);
                }
                await fetch(`http://localhost:5004/cart/${uid}`, { method: 'DELETE' });
            } catch (err) {
                console.warn('[Cart] Network error placing order:', err);
            }
        }
        cart = [];
        localStorage.removeItem('breakroom_cart');
        updateCartUI();
        showView('confirm');
    });

    document.getElementById('confirm-close-btn').addEventListener('click', closeCart);

    document.getElementById('cart-clear-btn').addEventListener('click', async () => {
        if (confirm('Clear all items from your cart?')) {
            const uid = localStorage.getItem('user_id');
            if (uid) {
                try {
                    await fetch(`http://localhost:5004/cart/${uid}`, { method: 'DELETE' });
                } catch (err) {
                    console.warn('[Cart] Network error clearing cart:', err);
                }
            }
            cart = [];
            localStorage.removeItem('breakroom_cart');
            updateCartUI();
        }
    });

    loadCart();
});
