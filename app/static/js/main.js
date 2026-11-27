(() => {
  const toggles = [...document.querySelectorAll('[data-toggle]')];
  const modalTriggers = new WeakMap();

  function toggle(trigger, panel, show) {
    panel.hidden = !show;
    // Some panels have explicit Tailwind display classes.
    panel.classList.toggle('hidden', !show);
    trigger.setAttribute('aria-expanded', String(show));
  }

  document.addEventListener('click', (event) => {
    const trigger = event.target.closest('[data-toggle], [data-modal-open], [data-modal-close]');
    if (!trigger) return;
    if (trigger.hasAttribute('data-toggle')) {
      const panel = document.getElementById(trigger.dataset.toggle);
      if (panel) toggle(trigger, panel, panel.hidden || panel.classList.contains('hidden'));
    } else if (trigger.hasAttribute('data-modal-open')) {
      const dialog = document.getElementById(trigger.dataset.modalOpen);
      if (dialog instanceof HTMLDialogElement && !dialog.open) {
        modalTriggers.set(dialog, trigger);
        dialog.showModal();
      }
    } else {
      trigger.closest('dialog')?.close();
    }
  });

  document.addEventListener('close', (event) => {
    modalTriggers.get(event.target)?.focus();
    modalTriggers.delete(event.target);
  }, true);

  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || document.querySelector('dialog[open]')) return;
    const expanded = toggles.filter((trigger) => trigger.getAttribute('aria-expanded') === 'true');
    const active = expanded.find((trigger) =>
      trigger === document.activeElement ||
      document.getElementById(trigger.dataset.toggle)?.contains(document.activeElement));
    for (const trigger of expanded) {
      const panel = document.getElementById(trigger.dataset.toggle);
      if (panel) toggle(trigger, panel, false);
    }
    (active ?? expanded.at(-1))?.focus();
  });

  for (const select of document.querySelectorAll('[data-entrega]')) {
    const address = document.getElementById(select.dataset.entrega);
    const container = address?.closest('[data-direccion]');
    if (!container) continue;
    const sync = () => {
      const delivery = select.value === 'DOMICILIO';
      container.hidden = !delivery;
      address.required = delivery;
    };
    select.addEventListener('change', sync);
    sync();
  }

  // A validation response preserves the server-rendered errors inside the dialog.
  const invalidDialog = document.querySelector('dialog[data-reopen]');
  if (invalidDialog) {
    const trigger = [...document.querySelectorAll('[data-modal-open]')].find(
      (element) => element.dataset.modalOpen === invalidDialog.id);
    if (trigger) modalTriggers.set(invalidDialog, trigger);
    invalidDialog.showModal();
    invalidDialog.querySelector('[aria-invalid="true"]')?.focus();
  }
})();
