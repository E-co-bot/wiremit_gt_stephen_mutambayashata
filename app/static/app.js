// Wiremit transfers page: plain JavaScript, no framework or build step.
// Every piece of data comes from the API; the page never does money
// maths itself (JavaScript numbers are floats).

// ---------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------

// Shortcut for document.getElementById.
const $ = (id) => document.getElementById(id);

// Call the API and return the parsed JSON. If the API answers with an
// error status, throw an Error carrying the API's own message, so the
// page can show exactly what the server said.
async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const body = await response.json();
  if (!response.ok) {
    // Validation errors list each field; other errors have one message.
    const message = body.details
      ? body.details.map((d) => d.message).join("; ")
      : body.error;
    throw new Error(message || `Request failed (${response.status})`);
  }
  return body;
}

// Show a message under a form; kind is "ok" or "error".
function showMessage(element, text, kind) {
  element.textContent = text;
  element.className = `message ${kind || ""}`;
}

// "2026-12-10T14:52:44Z" -> "10 Dec 2026, 16:52" in the viewer's time zone.
function formatDate(iso) {
  return new Date(iso).toLocaleString(undefined, {
    day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
  });
}

// Fill a <select> with options. textContent (not innerHTML) is used
// everywhere so names from the database can never inject HTML.
function fillSelect(select, items, getLabel) {
  select.replaceChildren();
  for (const item of items) {
    const option = document.createElement("option");
    option.value = item.id;
    option.textContent = getLabel(item);
    select.append(option);
  }
}

// ---------------------------------------------------------------------
// State: the selected customer's recipients, by id, so the transfers
// table can show names instead of recipient ids.
// ---------------------------------------------------------------------
let recipientNames = {};

// ---------------------------------------------------------------------
// Loading data
// ---------------------------------------------------------------------

async function checkHealth() {
  const badge = $("health");
  try {
    await api("/health");
    badge.textContent = "● API and database OK";
  } catch {
    badge.textContent = "● Database unreachable";
    badge.classList.add("down");
  }
}

async function loadCustomers() {
  const customers = await api("/customers");
  fillSelect($("customer"), customers, (c) => c.fullName);
  await onCustomerChange();
}

// When the customer changes, reload their recipients and transfers.
async function onCustomerChange() {
  const customerId = $("customer").value;
  const recipients = await api(`/customers/${customerId}/recipients`);
  fillSelect($("recipient"), recipients, (r) => r.fullName);
  recipientNames = Object.fromEntries(recipients.map((r) => [r.id, r.fullName]));
  showMessage($("form-message"), "");
  await loadTransfers();
}

async function loadTransfers() {
  const customerId = $("customer").value;
  const status = $("status-filter").value;
  const query = status ? `?status=${status}` : "";
  const tbody = $("transfers");
  try {
    const transfers = await api(`/customers/${customerId}/transfers${query}`);
    tbody.replaceChildren(...transfers.map(transferRow));
    showMessage($("list-message"), transfers.length ? "" : "No transfers yet.");
  } catch (error) {
    tbody.replaceChildren();
    showMessage($("list-message"), error.message, "error");
  }
}

// Build one <tr> for a transfer.
function transferRow(t) {
  const row = document.createElement("tr");
  const cells = [
    [t.id],
    [recipientNames[t.recipientId] || `#${t.recipientId}`],
    [`$${t.amount}`, "num"],
    [`$${t.fee}`, "num"],
    [`$${t.total}`, "num"],
  ];
  for (const [text, className] of cells) {
    const td = document.createElement("td");
    td.textContent = text;
    if (className) td.className = className;
    row.append(td);
  }

  const statusCell = document.createElement("td");
  const badge = document.createElement("span");
  badge.className = `badge ${t.status}`;
  badge.textContent = t.status;
  statusCell.append(badge);

  const createdCell = document.createElement("td");
  createdCell.textContent = formatDate(t.createdAt);

  // Only PENDING transfers can be cancelled, so only they get a button.
  const actionCell = document.createElement("td");
  if (t.status === "PENDING") {
    const button = document.createElement("button");
    button.className = "btn-cancel";
    button.textContent = "Cancel";
    button.addEventListener("click", () => cancelTransfer(t.id, button));
    actionCell.append(button);
  }

  row.append(statusCell, createdCell, actionCell);
  return row;
}

// ---------------------------------------------------------------------
// Actions
// ---------------------------------------------------------------------

// Fee preview: ask the server what this amount would cost. Waits 300 ms
// after the last keystroke (a "debounce") so typing "250" sends one
// request, not three.
let quoteTimer;
function onAmountInput() {
  clearTimeout(quoteTimer);
  const quote = $("quote");
  const amount = $("amount").value.trim();
  showMessage($("form-message"), ""); // clear the last send's result
  if (!amount) {
    quote.textContent = "Fee and total appear here.";
    quote.className = "quote";
    return;
  }
  quoteTimer = setTimeout(async () => {
    try {
      const q = await api(`/fees?amount=${encodeURIComponent(amount)}`);
      quote.textContent = `Fee $${q.fee} · Customer pays $${q.total}`;
      quote.className = "quote";
    } catch (error) {
      quote.textContent = error.message;
      quote.className = "quote error";
    }
  }, 300);
}

async function createTransfer(event) {
  event.preventDefault(); // stop the browser from reloading the page
  const message = $("form-message");
  const button = event.submitter;
  button.disabled = true; // prevents a double click sending twice
  try {
    const transfer = await api("/transfers", {
      method: "POST",
      body: JSON.stringify({
        customerId: Number($("customer").value),
        recipientId: Number($("recipient").value),
        // Sent as a string: the server turns it into an exact Decimal.
        amount: $("amount").value.trim(),
      }),
    });
    showMessage(
      message,
      `Transfer #${transfer.id} created: $${transfer.total} (incl. $${transfer.fee} fee), ${transfer.status}.`,
      "ok",
    );
    $("amount").value = "";
    $("quote").textContent = "Fee and total appear here.";
    await loadTransfers();
  } catch (error) {
    showMessage(message, error.message, "error");
  } finally {
    button.disabled = false;
  }
}

async function cancelTransfer(id, button) {
  button.disabled = true;
  let text, kind;
  try {
    await api(`/transfers/${id}/cancel`, { method: "PATCH" });
    [text, kind] = [`Transfer #${id} cancelled.`, "ok"];
  } catch (error) {
    // e.g. 409 if it was paid in the meantime
    [text, kind] = [error.message, "error"];
  }
  await loadTransfers(); // refresh the table first, then show the result
  showMessage($("list-message"), text, kind);
}

async function lookupTransfer(event) {
  event.preventDefault();
  const result = $("lookup-result");
  const id = $("lookup-id").value.trim();
  if (!id) return;
  try {
    const t = await api(`/transfers/${encodeURIComponent(id)}`);
    result.textContent =
      `Transfer #${t.id}: ${t.status}\n` +
      `Customer ${t.customerId} → recipient ${t.recipientId}\n` +
      `Amount $${t.amount} + fee $${t.fee} = $${t.total}\n` +
      `Created ${formatDate(t.createdAt)}`;
  } catch (error) {
    result.textContent = error.message; // e.g. "Transfer 999 not found"
  }
}

// ---------------------------------------------------------------------
// Wire up events and load the first data
// ---------------------------------------------------------------------
$("customer").addEventListener("change", onCustomerChange);
$("status-filter").addEventListener("change", loadTransfers);
$("amount").addEventListener("input", onAmountInput);
$("transfer-form").addEventListener("submit", createTransfer);
$("lookup-form").addEventListener("submit", lookupTransfer);

checkHealth();
loadCustomers().catch((error) => showMessage($("list-message"), error.message, "error"));
