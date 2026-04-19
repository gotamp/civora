const CART_KEY = "civora_quote_cart";
const NOTES_KEY = "civora_quote_notes";
const QUOTE_NAME_KEY = "civora_quote_name";

const state = {
  products: [],
  cart: new Map(),
};

const reviewItems = document.querySelector("#review-items");
const reviewCount = document.querySelector("#review-count");
const quoteForm = document.querySelector("#quote-form");
const quoteResult = document.querySelector("#quote-result");

function loadSavedCart() {
  const saved = JSON.parse(localStorage.getItem(CART_KEY) || "[]");
  if (!Array.isArray(saved)) return;
  saved.forEach((item) => {
    const product = state.products.find((candidate) => candidate.public_model === item.public_model);
    const quantity = Math.max(1, Number(item.quantity) || 1);
    if (product) {
      state.cart.set(product.public_model, { product, quantity });
    }
  });
}

function saveCart() {
  const items = [...state.cart.values()].map(({ product, quantity }) => ({
    public_model: product.public_model,
    quantity,
  }));
  localStorage.setItem(CART_KEY, JSON.stringify(items));
}

function renderItems() {
  const items = [...state.cart.values()];
  const total = items.reduce((sum, item) => sum + item.quantity, 0);
  reviewCount.textContent = items.length ? `${total} items in quote` : "No items selected";

  if (!items.length) {
    reviewItems.innerHTML = `
      <div class="empty-review">
        <h2>Your quote is empty.</h2>
        <p>Add products from the catalog, then come back here to send the quote to fulfillment.</p>
        <a class="primary-action" href="/store">Browse Catalog</a>
      </div>
    `;
    return;
  }

  reviewItems.innerHTML = items.map(({ product, quantity }) => `
    <article class="review-item">
      <img src="${product.image}" alt="${product.name}" />
      <div>
        <div class="model-row">
          <strong>${product.public_model}</strong>
          <span>${product.category}</span>
        </div>
        <h3>${product.name}</h3>
        <p>${product.description}</p>
        <dl class="review-size">
          ${(product.size_details || []).slice(0, 3).map((size) => `
            <div><dt>${size.label}</dt><dd>${size.value}</dd></div>
          `).join("")}
        </dl>
      </div>
      <div class="quantity-control">
        <label>
          <span>Qty</span>
          <input type="number" min="1" value="${quantity}" data-qty="${product.public_model}" />
        </label>
        <button type="button" data-remove="${product.public_model}">Remove</button>
      </div>
    </article>
  `).join("");
}

reviewItems.addEventListener("input", (event) => {
  const input = event.target.closest("input[data-qty]");
  if (!input) return;
  const item = state.cart.get(input.dataset.qty);
  if (!item) return;
  item.quantity = Math.max(1, Number(input.value) || 1);
  saveCart();
  renderItems();
});

reviewItems.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-remove]");
  if (!button) return;
  state.cart.delete(button.dataset.remove);
  saveCart();
  renderItems();
});

document.querySelector("#clear-quote").addEventListener("click", () => {
  state.cart.clear();
  saveCart();
  renderItems();
});

quoteForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!quoteForm.reportValidity()) {
    quoteResult.innerHTML = '<p class="error-text">Name, email, and phone are required before sending to fulfillment.</p>';
    return;
  }
  const items = [...state.cart.values()].map(({ product, quantity }) => ({
    public_model: product.public_model,
    quantity,
  }));
  if (!items.length) {
    quoteResult.innerHTML = '<p class="error-text">Add at least one item before sending a quote.</p>';
    return;
  }

  const formData = new FormData(quoteForm);
  const notes = String(formData.get("notes") || "").trim();
  const quoteName = localStorage.getItem(QUOTE_NAME_KEY) || "Civora Quote";
  localStorage.setItem(NOTES_KEY, notes);

  quoteResult.innerHTML = "<p>Sending quote to fulfillment...</p>";
  const response = await fetch("/quotes", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
      contact: {
        name: formData.get("name"),
        organization: formData.get("organization"),
        email: formData.get("email"),
        phone: formData.get("phone"),
        project_location: formData.get("project_location"),
      },
      quote_name: quoteName,
      notes,
      items,
    }),
  });
  const result = await response.json();
  if (!response.ok) {
    quoteResult.innerHTML = `<p class="error-text">${result.error || "Quote could not be sent."}</p>`;
    return;
  }

  quoteResult.innerHTML = `
    <h2>Quote sent.</h2>
    <p>Fulfillment package created as <strong>${result.quote_id}</strong>.</p>
    <a class="primary-action" href="${result.excel_url}">Download Quote</a>
  `;
});

fetch("/static/arlau_products.json")
  .then((response) => response.json())
  .then((data) => {
    state.products = data.products || [];
    quoteForm.elements.notes.value = localStorage.getItem(NOTES_KEY) || "";
    loadSavedCart();
    renderItems();
  })
  .catch(() => {
    reviewCount.textContent = "Quote data could not be loaded.";
  });
