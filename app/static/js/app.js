// Художественная мастерская — минимальный ванильный JS
// Без внешних зависимостей

// Подтверждение удаления (data-confirm)
document.addEventListener('click', function(e) {
    var el = e.target.closest('[data-confirm]');
    if (el) {
        if (!confirm(el.dataset.confirm)) {
            e.preventDefault();
        }
    }
});

// Подсчёт суммы корзины (только для отображения, сервер пересчитывает всегда)
function updateCartTotal() {
    var total = 0;
    document.querySelectorAll('.cart-item').forEach(function(item) {
        var price = parseFloat(item.dataset.price || 0);
        var qty = parseInt(item.querySelector('input[name="quantity"]')?.value || 1, 10);
        total += price * qty;
    });
    var totalEl = document.querySelector('.cart-total');
    if (totalEl) {
        totalEl.textContent = new Intl.NumberFormat('ru-RU').format(total) + ' ₽';
    }
}

// Автоматическое обновление при изменении количества
document.addEventListener('input', function(e) {
    if (e.target.matches('input[name="quantity"]')) {
        updateCartTotal();
    }
});

// CSRF-токен из meta-тега (для потенциальных AJAX-запросов)
function getCsrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.content : '';
}
