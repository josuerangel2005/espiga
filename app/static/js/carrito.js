(() => {
  const csrf = document.querySelector('meta[name="csrf-token"]').content;
  const badge = document.querySelector('[data-cart-count]');
  const status = document.querySelector('[data-cart-status]');
  let busy = false;

  async function mutate(url, payload, reload) {
    if (busy) return;
    busy = true;
    status.textContent = '';
    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf},
        body: JSON.stringify(payload),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || 'No se pudo actualizar el carrito.');
      badge.textContent = data.count;
      if (reload) window.location.reload();
      else status.textContent = 'Producto agregado al carrito.';
    } catch (error) {
      status.textContent = error.message;
    } finally {
      busy = false;
    }
  }

  document.addEventListener('click', (event) => {
    const button = event.target.closest('[data-cart-add], [data-cart-remove]');
    if (!button) return;
    const remove = button.hasAttribute('data-cart-remove');
    const payload = {
      producto_id: Number(remove ? button.dataset.cartRemove : button.dataset.cartAdd),
    };
    const quantity = button.closest('[data-cart-purchase]')?.querySelector('[name="cantidad"]');
    if (!remove && quantity) {
      if (!quantity.reportValidity()) return;
      payload.cantidad = quantity.valueAsNumber;
    }
    mutate(button.dataset.cartUrl, payload, remove);
  });

  document.addEventListener('submit', (event) => {
    const form = event.target.closest('[data-cart-edit]');
    if (!form) return;
    event.preventDefault();
    mutate(form.dataset.cartUrl, {
      producto_id: Number(form.dataset.cartEdit),
      cantidad: form.elements.cantidad.valueAsNumber,
    }, true);
  });
})();
