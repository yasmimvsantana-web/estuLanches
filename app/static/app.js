const money = (value) => Number(value).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const statusNames = {
  received: "Recebido",
  preparing: "Preparando",
  ready: "Pronto",
  delivered: "Entregue",
  cancelled: "Cancelado"
};
const apiBase = ["localhost:5500", "127.0.0.1:5500"].includes(window.location.host)
  ? "http://127.0.0.1:8000"
  : "";

function showNotice(message, isError = false) {
  const notice = document.querySelector("#notice");
  notice.textContent = message;
  notice.classList.toggle("error", isError);
  notice.hidden = false;
  window.setTimeout(() => { notice.hidden = true; }, 5000);
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${apiBase}${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", ...options.headers }
    });
  } catch {
    throw new Error("Não foi possível acessar a API. Inicie o backend na porta 8000.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Falha na solicitação (${response.status}).`);
  }
  return response.status === 204 ? null : response.json();
}

async function loadMenu() {
  const items = await request("/api/menu");
  const menu = document.querySelector("#menu");
  const orderItems = document.querySelector("#order-items");
  menu.replaceChildren();
  orderItems.replaceChildren();

  if (!items.length) {
    menu.innerHTML = '<p class="empty">Nenhum item cadastrado ainda.</p>';
    orderItems.innerHTML = '<p class="empty">Adicione itens ao cardápio para registrar pedidos.</p>';
    document.querySelector("#order-submit").disabled = true;
    return;
  }

  items.forEach((item) => {
    const row = document.createElement("article");
    row.className = "menu-item";
    const details = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = item.name;
    const description = document.createElement("p");
    description.textContent = item.description || "Feito com carinho na cantina.";
    details.append(title, description);
    const price = document.createElement("span");
    price.className = "price";
    price.textContent = money(item.price);
    row.append(details, price);
    if (!item.available) {
      row.classList.add("unavailable");
      const badge = document.createElement("span");
      badge.className = "badge";
      badge.textContent = "Indisponível";
      row.append(badge);
    } else {
      const action = document.createElement("button");
      action.className = "icon-button";
      action.type = "button";
      action.textContent = "×";
      action.title = `Marcar ${item.name} como indisponível`;
      action.addEventListener("click", async () => {
        try {
          await request(`/api/menu/${item.id}`, { method: "DELETE" });
          await loadMenu();
        } catch (error) {
          showNotice(error.message, true);
        }
      });
      row.append(action);

      const label = document.createElement("label");
      label.className = "order-option";
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.value = item.id;
      checkbox.setAttribute("aria-label", `Incluir ${item.name} no pedido`);
      const quantity = document.createElement("input");
      quantity.type = "number";
      quantity.min = "1";
      quantity.max = "100";
      quantity.value = "1";
      quantity.className = "quantity";
      quantity.setAttribute("aria-label", `Quantidade de ${item.name}`);
      label.append(checkbox, document.createTextNode(item.name), quantity);
      orderItems.append(label);
    }
    menu.append(row);
  });
  document.querySelector("#order-submit").disabled = false;
}

async function loadOrders() {
  const orders = await request("/api/orders");
  const container = document.querySelector("#orders");
  container.replaceChildren();
  if (!orders.length) {
    container.innerHTML = '<p class="empty">Os pedidos aparecerão aqui.</p>';
    return;
  }
  orders.forEach((order) => {
    const card = document.createElement("article");
    card.className = "order-card";
    const head = document.createElement("div");
    head.className = "order-head";
    const title = document.createElement("strong");
    title.textContent = `Pedido #${order.id}`;
    const total = document.createElement("span");
    total.className = "price";
    total.textContent = money(order.total);
    head.append(title, total);
    const summary = document.createElement("p");
    summary.textContent = order.items.map((item) => `${item.quantity}× ${item.item_name}`).join(", ");
    const controls = document.createElement("div");
    controls.className = "order-controls";
    const badge = document.createElement("span");
    badge.className = "badge";
    badge.textContent = statusNames[order.status] || order.status;
    const select = document.createElement("select");
    select.setAttribute("aria-label", `Status do pedido ${order.id}`);
    Object.entries(statusNames).forEach(([value, name]) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = name;
      option.selected = value === order.status;
      select.append(option);
    });
    select.addEventListener("change", async () => {
      try {
        await request(`/api/orders/${order.id}/status?new_status=${encodeURIComponent(select.value)}`, { method: "PATCH" });
        await loadOrders();
      } catch (error) {
        showNotice(error.message, true);
      }
    });
    controls.append(badge, select);
    card.append(head, summary, controls);
    container.append(card);
  });
}

document.querySelector("#menu-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = Object.fromEntries(new FormData(form));
  data.price = Number(data.price).toFixed(2);
  try {
    await request("/api/menu", { method: "POST", body: JSON.stringify(data) });
    form.reset();
    showNotice("Item adicionado ao cardápio.");
    await loadMenu();
  } catch (error) {
    showNotice(error.message, true);
  }
});

document.querySelector("#order-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const items = [...document.querySelectorAll(".order-option")]
    .filter((label) => label.querySelector('input[type="checkbox"]').checked)
    .map((label) => ({
      menu_item_id: Number(label.querySelector('input[type="checkbox"]').value),
      quantity: Number(label.querySelector(".quantity").value)
    }));
  if (!items.length) {
    showNotice("Selecione ao menos um item para o pedido.", true);
    return;
  }
  try {
    await request("/api/orders", { method: "POST", body: JSON.stringify({ items }) });
    showNotice("Pedido registrado com sucesso.");
    await Promise.all([loadMenu(), loadOrders()]);
  } catch (error) {
    showNotice(error.message, true);
  }
});

document.querySelector("#refresh").addEventListener("click", () => {
  Promise.all([loadMenu(), loadOrders()]).catch((error) => showNotice(error.message, true));
});

Promise.all([loadMenu(), loadOrders()]).catch((error) => showNotice(error.message, true));
