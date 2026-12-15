const SIZE_ORDER = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "XXXL", "FREE"];
const STATUS = [["available", "Available"], ["hold", "On hold"], ["sold", "Sold"]];
const saved = JSON.parse(localStorage.getItem("filters") || "{}");
const state = {
  status: saved.status || ["available", "hold"],
  sizes: saved.sizes || [],
  cats: saved.cats || [],
  stores: saved.stores || [],
  includeUnsized: saved.includeUnsized ?? true,
  maxPrice: saved.maxPrice || 0, // 0 = any
};
const lastVisit = localStorage.getItem("lastVisit");
let items = [];

const $ = (id) => document.getElementById(id);
const save = () => localStorage.setItem("filters", JSON.stringify(state));

function ago(iso) {
  if (!iso) return "";
  const m = Math.round((Date.now() - new Date(iso)) / 60000);
  if (m < 60) return `${m}m ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h}h ago`;
  const d = Math.round(h / 24);
  return d < 30 ? `${d}d ago` : new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

function sizeRank(s) {
  const i = SIZE_ORDER.indexOf(s);
  if (i >= 0) return i;
  const n = parseFloat(s.replace(/[^\d.]/g, ""));
  return (s.startsWith("W") ? 100 : 200) + (isNaN(n) ? 0 : n);
}

function chips(el, options, selected, onToggle) {
  el.innerHTML = "";
  for (const [value, label, count] of options) {
    const b = document.createElement("button");
    b.className = "chip" + (selected.includes(value) ? " on" : "");
    b.innerHTML = `${label}${count != null ? `<small>${count}</small>` : ""}`;
    b.onclick = () => { onToggle(value); save(); renderFilters(); render(); };
    el.appendChild(b);
  }
}
const toggle = (arr, v) => { const i = arr.indexOf(v); i >= 0 ? arr.splice(i, 1) : arr.push(v); };

function count(fn) {
  const m = new Map();
  for (const it of items) for (const k of fn(it)) m.set(k, (m.get(k) || 0) + 1);
  return m;
}

function renderFilters() {
  chips($("statusChips"), STATUS.map(([v, l]) => [v, l]), state.status, (v) => toggle(state.status, v));
  const sizes = count((i) => i.sizes || []);
  chips($("sizeChips"), [...sizes.keys()].sort((a, b) => sizeRank(a) - sizeRank(b)).map((s) => [s, s === "FREE" ? "Free size" : s, sizes.get(s)]),
    state.sizes, (v) => toggle(state.sizes, v));
  const cats = count((i) => [i.category]);
  chips($("catChips"), [...cats.keys()].sort((a, b) => (a === "Other") - (b === "Other") || a.localeCompare(b)).map((c) => [c, c, cats.get(c)]),
    state.cats, (v) => toggle(state.cats, v));
  const stores = count((i) => [i.store]);
  chips($("storeChips"), [...stores.keys()].sort().map((s) => [s, "@" + s, stores.get(s)]), state.stores, (v) => toggle(state.stores, v));
  $("includeUnsized").checked = state.includeUnsized;
  const prices = items.map((i) => i.price).filter(Boolean);
  const top = Math.max(1000, Math.ceil(Math.max(0, ...prices) / 500) * 500);
  $("maxPrice").max = top;
  $("maxPrice").value = state.maxPrice || top;
  $("priceLabel").textContent = state.maxPrice ? `up to ₹${state.maxPrice}` : "any";
  const n = (state.sizes.length ? 1 : 0) + (state.cats.length ? 1 : 0) + (state.stores.length ? 1 : 0) + (state.maxPrice ? 1 : 0);
  $("filterCount").textContent = n || "";
}

function matches(it) {
  if (state.status.length && !state.status.includes(it.status)) return false;
  if (state.sizes.length) {
    if (!it.sizes || !it.sizes.length) { if (!state.includeUnsized) return false; }
    else if (!it.sizes.some((s) => state.sizes.includes(s))) return false;
  }
  if (state.cats.length && !state.cats.includes(it.category)) return false;
  if (state.stores.length && !state.stores.includes(it.store)) return false;
  if (state.maxPrice && it.price && it.price > state.maxPrice) return false;
  return true;
}

function render() {
  const grid = $("grid");
  grid.innerHTML = "";
  const tpl = $("cardTpl");
  const shown = items.filter(matches);
  const fresh = shown.filter((i) => lastVisit && i.firstSeen > lastVisit).length;
  $("summary").textContent = `${shown.length} item${shown.length === 1 ? "" : "s"}` + (fresh ? ` · ${fresh} new since your last visit` : "");
  $("empty").hidden = shown.length > 0;
  for (const it of shown) {
    const c = tpl.content.firstElementChild.cloneNode(true);
    c.classList.toggle("sold", it.status === "sold");
    const a = c.querySelector(".media");
    a.href = it.url;
    const slides = c.querySelector(".slides");
    if (it.images && it.images.length) {
      for (const src of it.images) {
        const img = document.createElement("img");
        img.loading = "lazy"; img.src = src; img.alt = "";
        slides.appendChild(img);
      }
      if (it.images.length > 1) c.querySelector(".dots").textContent = "•".repeat(it.images.length);
    } else slides.innerHTML = `<div class="noimg">Open on Instagram</div>`;
    const st = c.querySelector(".status");
    st.textContent = { available: "Available", sold: "Sold", hold: "On hold" }[it.status];
    st.classList.add(it.status);
    if (lastVisit && it.firstSeen > lastVisit) c.querySelector(".new").hidden = false;
    if (it.kind === "reel") { const k = c.querySelector(".kind"); k.hidden = false; k.textContent = "Reel"; }
    c.querySelector(".price").textContent = it.price ? `₹${it.price.toLocaleString("en-IN")}` : "Price in post";
    c.querySelector(".size").textContent = (it.sizes || []).slice(0, 3).map((s) => (s === "FREE" ? "Free size" : s)).join(" / ");
    c.querySelector(".store").textContent = "@" + it.store;
    c.querySelector(".when").textContent = ago(it.postedAt || it.firstSeen);
    c.querySelector(".caption").textContent = it.caption;
    grid.appendChild(c);
  }
}

$("filterBtn").onclick = () => {
  const f = $("filters");
  f.hidden = !f.hidden;
  $("filterBtn").setAttribute("aria-expanded", String(!f.hidden));
};
$("clearSizes").onclick = () => { state.sizes = []; save(); renderFilters(); render(); };
$("clearCats").onclick = () => { state.cats = []; save(); renderFilters(); render(); };
$("clearStores").onclick = () => { state.stores = []; save(); renderFilters(); render(); };
$("includeUnsized").onchange = (e) => { state.includeUnsized = e.target.checked; save(); render(); };
$("maxPrice").oninput = (e) => {
  const v = +e.target.value;
  state.maxPrice = v >= +e.target.max ? 0 : v;
  $("priceLabel").textContent = state.maxPrice ? `up to ₹${state.maxPrice}` : "any";
  save(); render();
};
$("maxPrice").onchange = () => renderFilters();

// remember when she last looked, but only once she has seen this load's items for a bit
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden") localStorage.setItem("lastVisit", new Date().toISOString());
});

fetch("items.json", { cache: "no-store" })
  .then((r) => r.json())
  .then((data) => {
    items = data.items || [];
    $("updated").textContent = data.updatedAt ? `updated ${ago(data.updatedAt)}` : "";
    renderFilters();
    render();
  })
  .catch(() => { $("empty").hidden = false; $("empty").textContent = "Couldn't load the feed. Check your connection."; });

if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js");
