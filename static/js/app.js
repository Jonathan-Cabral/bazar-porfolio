/* ===== HELPERS ===== */

async function api(url, opts = {}) {
    const config = {
        headers: { "Content-Type": "application/json" },
        ...opts,
    };
    if (config.body && typeof config.body === "object") {
        config.body = JSON.stringify(config.body);
    }
    const res = await fetch(url, config);
    if (!res.ok) {
        const err = await res.text();
        throw new Error(err || `Erro ${res.status}`);
    }
    return res.json();
}

function formatBRL(v) {
    return new Intl.NumberFormat("pt-BR", {
        style: "currency",
        currency: "BRL",
    }).format(v || 0);
}

function formatNum(v) {
    return new Intl.NumberFormat("pt-BR").format(v || 0);
}

function formatDate(iso) {
    if (!iso) return "-";
    const [y, m, d] = iso.split("-");
    return `${d}/${m}/${y}`;
}

/* ===== TOAST ===== */

function toast(msg, type = "info") {
    const container = document.getElementById("toast-container");
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = msg;
    container.appendChild(el);
    setTimeout(() => {
        el.style.opacity = "0";
        el.style.transition = "opacity 0.3s";
        setTimeout(() => el.remove(), 300);
    }, 3000);
}

/* ===== MODAL ===== */

function abrirModal(titulo, htmlContent) {
    document.getElementById("modal-title").textContent = titulo;
    document.getElementById("modal-body").innerHTML = htmlContent;
    document.getElementById("modal-overlay").classList.remove("hidden");
}

function fecharModal() {
    document.getElementById("modal-overlay").classList.add("hidden");
}

document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") fecharModal();
});

document.getElementById("modal-overlay")?.addEventListener("click", (e) => {
    if (e.target === e.currentTarget) fecharModal();
});

/* ===== CARRINHO (localStorage) ===== */

const CARRINHO_KEY = "bazar_carrinho";

function carrinhoGet() {
    try {
        const raw = localStorage.getItem(CARRINHO_KEY);
        const ids = raw ? JSON.parse(raw) : [];
        return Array.isArray(ids) ? ids.filter(n => Number.isInteger(n)) : [];
    } catch {
        return [];
    }
}

function carrinhoSet(ids) {
    const unicos = [...new Set(ids.filter(n => Number.isInteger(n)))];
    localStorage.setItem(CARRINHO_KEY, JSON.stringify(unicos));
    atualizarBadgeCarrinho();
    window.dispatchEvent(new CustomEvent("carrinho:atualizado"));
    return unicos;
}

function carrinhoTem(id) {
    return carrinhoGet().includes(id);
}

function carrinhoAdicionar(id) {
    const ids = carrinhoGet();
    if (ids.includes(id)) return ids;
    ids.push(id);
    return carrinhoSet(ids);
}

function carrinhoRemover(id) {
    return carrinhoSet(carrinhoGet().filter(x => x !== id));
}

function carrinhoLimpar() {
    return carrinhoSet([]);
}

function atualizarBadgeCarrinho() {
    const badge = document.getElementById("nav-cart-badge");
    if (!badge) return;
    const total = carrinhoGet().length;
    badge.textContent = total;
    badge.classList.toggle("hidden", total === 0);
}

window.addEventListener("storage", (e) => {
    if (e.key === CARRINHO_KEY) {
        atualizarBadgeCarrinho();
        window.dispatchEvent(new CustomEvent("carrinho:atualizado"));
    }
});

document.addEventListener("DOMContentLoaded", atualizarBadgeCarrinho);

/* ===== SIDEBAR (mobile) ===== */

function toggleSidebar() {
    const sidebar = document.getElementById("sidebar");
    const backdrop = document.getElementById("sidebar-backdrop");
    if (!sidebar || !backdrop) return;
    sidebar.classList.toggle("open");
    backdrop.classList.toggle("show");
}

/* ===== DEMO RESET ===== */

async function resetarDemo(btn) {
    if (!confirm("Restaurar os dados fictícios da demo? As alterações feitas agora serão descartadas.")) {
        return;
    }
    const original = btn ? btn.textContent : null;
    if (btn) { btn.disabled = true; btn.textContent = "Restaurando..."; }
    try {
        await api("/api/demo/reset", { method: "POST" });
        carrinhoLimpar();
        toast("Dados da demo restaurados.", "success");
        setTimeout(() => location.reload(), 600);
    } catch (e) {
        toast("Erro ao restaurar: " + e.message, "error");
        if (btn) { btn.disabled = false; btn.textContent = original; }
    }
}
