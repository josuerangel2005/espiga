(function () {
  "use strict";

  // CSRF token exposed by base.html through the <meta name="csrf-token"> tag.
  const meta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = meta ? meta.content : "";

  // JSON POSTs must echo the CSRF token in the X-CSRFToken header (S7).
  async function postJSON(url, payload) {
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken,
        "X-Requested-With": "XMLHttpRequest"
      },
      body: JSON.stringify(payload)
    });
    return response.json();
  }

  window.adminPostJSON = postJSON;

  // Progressive enhancement: change an order state through a JSON POST.
  // The plain form keeps working when JavaScript is unavailable.
  document.querySelectorAll("form[data-json-estado]").forEach(function (form) {
    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      const estado = new FormData(form).get("estado");
      try {
        const result = await postJSON(form.action, { estado: estado });
        if (result.ok) {
          window.location.reload();
          return;
        }
        let message = form.querySelector("[data-error]");
        if (!message) {
          message = document.createElement("p");
          message.setAttribute("role", "alert");
          message.setAttribute("data-error", "");
          message.className = "text-sm text-red-700";
          form.appendChild(message);
        }
        message.textContent = result.error || "No se pudo cambiar el estado.";
      } catch (error) {
        form.submit();
      }
    });
  });

  // Show a local preview of the selected product image without uploading it.
  document.querySelectorAll('input[type="file"][data-preview]').forEach(function (input) {
    input.addEventListener("change", function () {
      const target = document.getElementById(input.dataset.preview);
      const file = input.files && input.files[0];
      if (!target || !file) {
        return;
      }
      const reader = new FileReader();
      reader.addEventListener("load", function () {
        target.src = reader.result;
        target.classList.remove("hidden");
      });
      reader.readAsDataURL(file);
    });
  });

  const dashboard = document.getElementById("admin-dashboard");
  if (!dashboard || typeof Chart === "undefined") {
    return;
  }

  // Align chart chrome with the bakery theme tokens.
  Chart.defaults.color = "#726353";
  Chart.defaults.borderColor = "#e4d9c9";

  const periodo = dashboard.dataset.periodo || "dia";
  fetch("/admin/api/graficas?periodo=" + encodeURIComponent(periodo), {
    credentials: "same-origin"
  })
    .then(function (response) { return response.json(); })
    .then(function (data) {
      const metodos = document.getElementById("chart-metodos");
      const productos = document.getElementById("chart-productos");
      if (metodos) {
        new Chart(metodos, {
          type: "doughnut",
          data: {
            labels: data.metodos.labels,
            datasets: [{ data: data.metodos.values, backgroundColor: ["#7a4a24", "#d9a441"], borderColor: "#fffcf7", borderWidth: 2 }]
          },
          options: { responsive: true }
        });
      }
      if (productos) {
        new Chart(productos, {
          type: "bar",
          data: {
            labels: data.productos.labels,
            datasets: [{ label: "Unidades vendidas", data: data.productos.values, backgroundColor: "#d9a441", borderColor: "#7a4a24", borderWidth: 1 }]
          },
          options: { responsive: true, scales: { y: { beginAtZero: true } } }
        });
      }
    })
    .catch(function () { /* charts are non-critical: ignore network errors */ });
})();
