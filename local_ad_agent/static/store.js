const state = {
  products: [],
  category: "All",
  search: "",
  sort: "model",
  cart: new Map(),
  featured: [],
  featuredIndex: 0,
  featuredTimer: null,
};

const CART_KEY = "civora_quote_cart";
const NOTES_KEY = "civora_quote_notes";
const QUOTE_NAME_KEY = "civora_quote_name";

const grid = document.querySelector("#product-grid");
const resultCount = document.querySelector("#result-count");
const filters = document.querySelector("#category-filters");
const searchInput = document.querySelector("#search");
const sortSelect = document.querySelector("#sort-select");
const cartPanel = document.querySelector("#cart-panel");
const cartItems = document.querySelector("#cart-items");
const cartCount = document.querySelector("#cart-count");
const quoteStatus = document.querySelector("#quote-status");
const quoteName = document.querySelector("#quote-name");
const quoteNotes = document.querySelector("#quote-notes");
const featuredImage = document.querySelector("#featured-image");
const featuredCategory = document.querySelector("#featured-category");
const featuredName = document.querySelector("#featured-name");
const featuredModel = document.querySelector("#featured-model");
const showcaseControls = document.querySelector("#showcase-controls");
const HERO_FEATURES = [
  ["School Courtyard Seating", "Learning and lunch areas", "URB-PT-001"],
  ["Public Park Picnic Area", "Park and recreation projects", "URB-PT-002"],
  ["Campus Commons Seating", "Higher-ed outdoor spaces", "URB-PT-003"],
  ["Shelter Dining Zone", "Pavilions and park shelters", "URB-PT-004"],
  ["Accessible Trail Rest Stop", "Inclusive public amenities", "URB-PT-005"],
  ["Office Patio Seating", "Commercial property courtyards", "URB-PT-006"],
  ["Community Pavilion Tables", "Municipal park gathering areas", "URB-PT-007"],
  ["Pocket Park Lunch Area", "Urban plaza improvements", "URB-PT-008"],
  ["Outdoor Learning Patio", "School and campus seating", "URB-PT-009"],
].map(([name, category, model]) => ({
  name,
  category,
  public_model: "In-use inspiration",
  image: `/static/lifestyle_images/${model}-lifestyle-1.png`,
}));

function normalized(value) {
  return String(value || "").toLowerCase();
}

function matchesSearch(product) {
  const haystack = [
    product.public_model,
    product.name,
    product.category,
    product.description,
    product.dimensions,
    ...(product.use_cases || []),
  ].map(normalized).join(" ");
  return haystack.includes(normalized(state.search));
}

function visibleProducts() {
  const products = state.products
    .filter((product) => state.category === "All" || product.category === state.category)
    .filter(matchesSearch);

  return products.sort((a, b) => {
    const key = state.sort === "model" ? "public_model" : state.sort;
    return String(a[key]).localeCompare(String(b[key]));
  });
}

function renderFilters() {
  const categories = ["All", ...new Set(state.products.map((product) => product.category))];
  filters.innerHTML = categories.map((category) => (
    `<button type="button" class="${category === state.category ? "active" : ""}" data-category="${category}">${category}</button>`
  )).join("");
}

function renderProducts() {
  const products = visibleProducts();
  resultCount.textContent = `${products.length} products`;
  grid.innerHTML = products.map((product) => `
    <article class="product-card">
      <div class="product-image-wrap">
        <img src="${product.image}" alt="${product.name}" loading="lazy" />
      </div>
      <div class="product-body">
        <div class="model-row">
          <strong>${product.public_model}</strong>
          <span>${product.category}</span>
        </div>
        <h2>${product.name}</h2>
        <p class="description">${product.description}</p>
        <div class="size-block">
          <span class="detail-label">Size</span>
          <dl>
            ${(product.size_details || [{label: "Size", value: product.dimensions}]).slice(0, 4).map((size) => `
              <div>
                <dt>${size.label}</dt>
                <dd>${size.value}</dd>
              </div>
            `).join("")}
          </dl>
        </div>
        <p class="use-cases"><span>Best for</span>${product.use_case_summary || product.use_cases.join(", ")}</p>
        <div class="tag-list">
          ${product.tags.map((tag) => `<span>${tag}</span>`).join("")}
        </div>
        <button type="button" data-add="${product.public_model}">Add to Quote</button>
      </div>
    </article>
  `).join("");
}

function setFeatured(index) {
  if (!state.featured.length) return;
  state.featuredIndex = index % state.featured.length;
  const feature = state.featured[state.featuredIndex];

  featuredImage.classList.add("changing");
  window.setTimeout(() => {
    featuredImage.src = feature.image;
    featuredImage.alt = feature.name;
    featuredCategory.textContent = feature.category;
    featuredName.textContent = feature.name;
    featuredModel.textContent = feature.public_model;
    featuredImage.classList.remove("changing");
  }, 140);

  showcaseControls.querySelectorAll("button").forEach((button, buttonIndex) => {
    button.classList.toggle("active", buttonIndex === state.featuredIndex);
  });
}

function startFeaturedRotation() {
  window.clearInterval(state.featuredTimer);
  state.featuredTimer = window.setInterval(() => {
    setFeatured(state.featuredIndex + 1);
  }, 4200);
}

function renderFeaturedShowcase() {
  state.featured = HERO_FEATURES;

  showcaseControls.innerHTML = state.featured.map((feature, index) => (
    `<button type="button" aria-label="Show ${feature.public_model}" data-featured="${index}"></button>`
  )).join("");
  setFeatured(0);
  startFeaturedRotation();
}

function renderCart() {
  const items = [...state.cart.values()];
  cartCount.textContent = items.reduce((sum, item) => sum + item.quantity, 0);

  if (!items.length) {
    cartItems.innerHTML = "<p>Your quote cart is empty.</p>";
    return;
  }

  cartItems.innerHTML = items.map(({ product, quantity }) => `
    <div class="cart-item">
      <strong>${product.public_model} · ${product.name}</strong>
      <span>Quantity: ${quantity}</span>
      <button type="button" data-remove="${product.public_model}">Remove</button>
    </div>
  `).join("");
}

function defaultQuoteName() {
  const date = new Date();
  return `Civora Quote - ${date.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  })}`;
}

function saveCart() {
  const items = [...state.cart.values()].map(({ product, quantity }) => ({
    public_model: product.public_model,
    quantity,
  }));
  localStorage.setItem(CART_KEY, JSON.stringify(items));
}

function loadCart() {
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

function addToCart(model) {
  const product = state.products.find((item) => item.public_model === model);
  if (!product) return;

  const current = state.cart.get(model);
  state.cart.set(model, {
    product,
    quantity: current ? current.quantity + 1 : 1,
  });
  saveCart();
  renderCart();
  cartPanel.classList.add("open");
  cartPanel.setAttribute("aria-hidden", "false");
}

function removeFromCart(model) {
  state.cart.delete(model);
  saveCart();
  renderCart();
}

function deleteQuote() {
  state.cart.clear();
  quoteName.value = defaultQuoteName();
  quoteNotes.value = "";
  localStorage.removeItem(CART_KEY);
  localStorage.removeItem(QUOTE_NAME_KEY);
  localStorage.removeItem(NOTES_KEY);
  renderCart();
  quoteStatus.textContent = "Quote deleted.";
}

quoteName.addEventListener("input", () => {
  localStorage.setItem(QUOTE_NAME_KEY, quoteName.value);
});

quoteNotes.addEventListener("input", () => {
  localStorage.setItem(NOTES_KEY, quoteNotes.value);
});

filters.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-category]");
  if (!button) return;
  state.category = button.dataset.category;
  renderFilters();
  renderProducts();
});

grid.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-add]");
  if (button) addToCart(button.dataset.add);
});

cartItems.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-remove]");
  if (button) removeFromCart(button.dataset.remove);
});

document.querySelector("#cart-toggle").addEventListener("click", () => {
  cartPanel.classList.add("open");
  cartPanel.setAttribute("aria-hidden", "false");
});

document.querySelector("#cart-close").addEventListener("click", () => {
  cartPanel.classList.remove("open");
  cartPanel.setAttribute("aria-hidden", "true");
});

document.querySelector("#hero-quote").addEventListener("click", () => {
  cartPanel.classList.add("open");
  cartPanel.setAttribute("aria-hidden", "false");
});

showcaseControls.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-featured]");
  if (!button) return;
  setFeatured(Number(button.dataset.featured));
  startFeaturedRotation();
});

searchInput.addEventListener("input", () => {
  state.search = searchInput.value;
  renderProducts();
});

sortSelect.addEventListener("change", () => {
  state.sort = sortSelect.value;
  renderProducts();
});

document.querySelector("#delete-quote").addEventListener("click", deleteQuote);

fetch("/static/arlau_products.json")
  .then((response) => response.json())
  .then((data) => {
    state.products = data.products;
    quoteName.value = localStorage.getItem(QUOTE_NAME_KEY) || defaultQuoteName();
    localStorage.setItem(QUOTE_NAME_KEY, quoteName.value);
    quoteNotes.value = localStorage.getItem(NOTES_KEY) || "";
    loadCart();
    renderFilters();
    renderFeaturedShowcase();
    renderProducts();
    renderCart();
  })
  .catch(() => {
    resultCount.textContent = "Product data could not be loaded.";
  });
