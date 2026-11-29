"use strict";

const ordersList = document.getElementById("orders-list");
const ordersCount = document.getElementById("orders-count");
const filters = document.getElementById("filters");
const chat = document.getElementById("chat");
const messages = document.getElementById("messages");
const prompts = document.getElementById("prompts");
const demoScenarios = document.getElementById("demo-scenarios");
const initialPrompts = Array.from(prompts.children);
const form = document.getElementById("chat-form");
const input = document.getElementById("message");
const sendButton = document.getElementById("send");
const resetButton = document.getElementById("reset");
const modeLabel = document.getElementById("chat-mode");

const dateFormat = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
const statuses = {
  in_transit: { title: "In transit", icon: "truck" },
  payment_failed: { title: "Payment failed", icon: "card" },
  delivered: { title: "Delivered", icon: "check" },
};

const plannerLabels = {
  ollama: "Ollama",
  "local-rules": "Built-in rules",
  "rules-fallback": "Rules fallback",
};
const toolLabels = {
  plan: "Plan the request",
  get_order: "Read the order",
  list_orders: "Read purchase history",
  search_policies: "Search the policies",
  check_return_eligibility: "Calculate return eligibility",
};
const toolStatuses = {
  ok: "Completed",
  not_found: "No match",
  unavailable: "Unavailable",
  fallback: "Fallback",
  denied: "Access denied",
};

let orders = [];
let activeFilter = "all";
let loadState = "loading";
let history = [];
let pending = false;

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value !== undefined) node.textContent = value;
  return node;
}

function icon(name) {
  const namespace = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(namespace, "svg");
  const use = document.createElementNS(namespace, "use");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  use.setAttribute("href", "#i-" + name);
  svg.append(use);
  return svg;
}

function time(date) {
  const value = new Date(date + "T00:00:00Z");
  const node = element("time", null, dateFormat.format(value));
  node.dateTime = date;
  return node;
}

function detail(label, value) {
  const group = element("div");
  const description = element("dd");
  if (typeof value === "string") description.textContent = value;
  else description.append(value);
  group.append(element("dt", null, label), description);
  return group;
}

function renderOrder(order) {
  const card = element("article", "order");
  card.id = "order-" + order.id;
  const main = element("div", "order-main");
  const thumbnail = element("div", "product-thumb");
  thumbnail.setAttribute("aria-hidden", "true");
  thumbnail.append(icon("parcel"));
  if (typeof order.image === "string" && /^\/images\/[\w.-]+$/.test(order.image)) {
    const image = element("img");
    image.alt = "";
    image.loading = "lazy";
    image.addEventListener("error", () => image.remove(), { once: true });
    image.src = order.image;
    thumbnail.append(image);
  }

  const summary = element("div");
  const status = statuses[order.status];
  if (status) {
    const badge = element("span", "order-status status-" + order.status);
    badge.append(icon(status.icon), status.title);
    summary.append(badge);
  }
  const meta = element("div", "order-meta");
  meta.append(element("span", null, "#" + order.id), time(order.placedOn));
  summary.append(element("h3", "order-title", order.product), meta);

  const side = element("div", "order-side");
  const price = new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency: order.currency,
    currencyDisplay: "code",
  }).format(order.totalMinor / 100);
  side.append(element("span", "price", price));
  if (order.estimatedDeliveryOn) {
    const delivery = element("span", null, "Arrives ");
    delivery.append(time(order.estimatedDeliveryOn));
    side.append(delivery);
  }

  const actions = element("div", "order-actions");
  const expand = element("button", "text-button");
  expand.type = "button";
  expand.append("Order details", icon("chevron"));
  const details = element("dl", "order-details");
  details.id = "details-" + order.id;
  details.hidden = true;
  expand.setAttribute("aria-expanded", "false");
  expand.setAttribute("aria-controls", details.id);
  expand.addEventListener("click", () => {
    details.hidden = !details.hidden;
    expand.setAttribute("aria-expanded", String(!details.hidden));
  });
  details.append(detail("Order placed", time(order.placedOn)));
  if (order.deliveredOn) details.append(detail("Delivered", time(order.deliveredOn)));
  if (order.estimatedDeliveryOn) details.append(detail("Estimated delivery", time(order.estimatedDeliveryOn)));
  if (order.payment?.status) details.append(detail("Payment", order.payment.status === "paid" ? "Paid" : "Failed"));
  if (order.payment?.attemptedOn) details.append(detail("Payment attempted", time(order.payment.attemptedOn)));
  if (order.payment?.failureReason) details.append(detail("Payment issue", order.payment.failureReason));

  const ask = element("button", "text-button");
  ask.type = "button";
  ask.append("Ask about this order", icon("up-right"));
  ask.addEventListener("click", () => {
    input.value = "What is the status of order " + order.id + "?";
    resizeInput();
    document.getElementById("assistant").scrollIntoView({ block: "nearest" });
    input.focus({ preventScroll: true });
  });
  actions.append(expand, ask);
  main.append(thumbnail, summary, side);
  card.append(main, actions, details);
  return card;
}

function renderOrders() {
  const shown = activeFilter === "all" ? orders : orders.filter(order => order.status === activeFilter);
  ordersCount.textContent = loadState === "ready"
    ? shown.length + (shown.length === 1 ? " order" : " orders")
    : "";
  ordersList.setAttribute("aria-busy", String(loadState === "loading"));
  if (shown.length) {
    ordersList.replaceChildren(...shown.map(renderOrder));
    return;
  }
  const descriptions = {
    loading: "Loading orders…",
    error: "Orders could not be loaded.",
    ready: "There are no orders with this status.",
  };
  const notice = element("div", "order-state");
  const status = element("p", null, descriptions[loadState]);
  status.setAttribute("role", "status");
  notice.append(status);
  if (loadState === "error") {
    const retry = element("button", "text-button", "Try again");
    retry.type = "button";
    retry.addEventListener("click", loadOrders);
    notice.append(retry);
  }
  ordersList.replaceChildren(notice);
}

function setFilter(filter) {
  activeFilter = filter;
  for (const button of filters.querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.dataset.filter === filter));
  }
  renderOrders();
}

function revealLinkedOrder() {
  if (!/^#order-[\w-]+$/i.test(location.hash)) return;
  const target = location.hash.slice(1);
  if (!orders.some(order => "order-" + order.id === target)) return;
  if (activeFilter !== "all") setFilter("all");
  document.getElementById(target)?.scrollIntoView({ block: "center" });
}

async function loadOrders() {
  loadState = "loading";
  renderOrders();
  try {
    const response = await fetch("/api/orders", { signal: AbortSignal.timeout(12000) });
    if (!response.ok) throw Error("Order request failed");
    const payload = await response.json();
    if (!Array.isArray(payload)) throw Error("Invalid order response");
    orders = payload.sort((a, b) => {
      const rank = { in_transit: 0, payment_failed: 1, delivered: 2 };
      return (rank[a.status] ?? 3) - (rank[b.status] ?? 3) || b.placedOn.localeCompare(a.placedOn);
    });
    loadState = "ready";
  } catch {
    loadState = "error";
  }
  renderOrders();
  revealLinkedOrder();
}

function citationTarget(value) {
  try {
    const target = new URL(value, location.origin);
    return target.origin === location.origin || target.protocol === "https:" ? target : null;
  } catch {
    return null;
  }
}

function renderSources(citations) {
  const list = element("ul", "sources");
  list.setAttribute("aria-label", "Answer sources");
  for (const citation of citations) {
    const target = citationTarget(citation.url);
    if (!target) continue;
    const link = element("a");
    link.href = target.href;
    if (!target.hash || target.origin !== location.origin) {
      link.target = "_blank";
      link.rel = "noopener noreferrer";
    }
    link.append(icon("file"), citation.label);
    const item = element("li");
    item.append(link);
    list.append(item);
  }
  return list;
}

function renderTrace(trace, mode, open) {
  const details = element("details", "trace");
  details.open = open;
  const summary = element("summary");
  const suffix = trace.length === 1 ? "step" : "steps";
  summary.append(icon("tools"), (plannerLabels[mode] ?? "Assistant") + " · " + trace.length + " " + suffix);
  const steps = element("ol");
  for (const step of trace) {
    const item = element("li");
    const title = step.tool === "plan" && step.status === "fallback"
      ? "Try Ollama" : toolLabels[step.tool] ?? step.tool;
    const heading = element("div", "trace-heading");
    heading.append(element("strong", null, title), element("span", "trace-status", toolStatuses[step.status] ?? step.status));
    if (Number.isFinite(step.durationMs)) heading.append(element("span", "trace-time", step.durationMs + " ms"));
    item.append(heading);
    if (step.detail) item.append(element("div", "trace-detail", step.detail));
    steps.append(item);
  }
  details.append(summary, steps);
  return details;
}

function addMessage(text, kind) {
  const bubble = element("article", "message message-" + kind);
  bubble.setAttribute("aria-label", kind === "user" ? "You" : "Shopping assistant");
  bubble.append(element("p", null, text));
  messages.append(bubble);
  return bubble;
}

function updateSuggestions(suggestions) {
  if (!suggestions?.length) {
    prompts.replaceChildren(...initialPrompts);
    return;
  }
  const buttons = suggestions.slice(0, 4).map(question => {
    const button = element("button", null, question);
    button.type = "button";
    button.dataset.prompt = question;
    return button;
  });
  prompts.replaceChildren(...buttons);
}

function setPending(value) {
  pending = value;
  sendButton.disabled = value;
  resetButton.disabled = value;
  for (const button of document.querySelectorAll("#prompts button, #demo-scenarios button")) button.disabled = value;
}

function moveChatToLatest() {
  chat.scrollTop = chat.scrollHeight;
}

function resizeInput() {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 110) + "px";
}

async function askAssistant(text, { demo = false } = {}) {
  const message = text.trim();
  if (!message || pending) return;
  addMessage(message, "user");
  const waiting = addMessage("Looking that up…", "pending");
  setPending(true);
  moveChatToLatest();
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, history: demo ? [] : history }),
      signal: AbortSignal.timeout(80000),
    });
    if (!response.ok) throw Error("Chat request failed");
    const result = await response.json();
    if (typeof result.answer !== "string") throw Error("Invalid chat response");

    waiting.remove();
    const bubble = addMessage(result.answer, "assistant");
    if (result.citations?.length) bubble.append(renderSources(result.citations));
    if (result.trace?.length) bubble.append(renderTrace(result.trace, result.mode, demo));
    modeLabel.textContent = plannerLabels[result.mode] ?? "Assistant";
    updateSuggestions(result.suggestions);
    if (demo) history = [];
    history.push(
      { role: "user", content: message },
      { role: "assistant", content: result.answer.slice(0, 1600) },
    );
    history = history.slice(-8);
  } catch {
    waiting.remove();
    addMessage("The assistant is temporarily unavailable. Please try sending your question again.", "error");
    const retry = element("button", null, "Retry question");
    retry.type = "button";
    retry.dataset.prompt = message;
    prompts.replaceChildren(retry);
  } finally {
    setPending(false);
    moveChatToLatest();
  }
}

filters.addEventListener("click", event => {
  const filter = event.target.closest("button[data-filter]")?.dataset.filter;
  if (filter) setFilter(filter);
});
form.addEventListener("submit", event => {
  event.preventDefault();
  if (pending || !input.value.trim()) return;
  const text = input.value;
  input.value = "";
  resizeInput();
  askAssistant(text);
});
input.addEventListener("input", resizeInput);
input.addEventListener("keydown", event => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
  event.preventDefault();
  if (!pending) form.requestSubmit();
});
prompts.addEventListener("click", event => {
  const question = event.target.closest("button[data-prompt]")?.dataset.prompt;
  if (question) askAssistant(question);
});
demoScenarios.addEventListener("click", event => {
  const question = event.target.closest("button[data-demo]")?.dataset.demo;
  if (question) askAssistant(question, { demo: true });
});
resetButton.addEventListener("click", () => {
  history = [];
  messages.replaceChildren();
  updateSuggestions();
  modeLabel.textContent = "";
  input.value = "";
  resizeInput();
  chat.scrollTop = 0;
  input.focus();
});
window.addEventListener("hashchange", revealLinkedOrder);
loadOrders();
