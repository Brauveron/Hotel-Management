/**
 * assets/js/app.js
 * ================
 * Client-side interactivity for Savannah Lodge. Plain JavaScript, no
 * libraries. Each feature is a small function hooked onto HTML data-*
 * attributes, so pages only need to add the attribute to use it.
 *
 *   1. Mobile navigation toggle
 *   2. Form validation (before the form is sent to PHP)
 *   3. Show/hide field groups with radio buttons (data-show)
 *   4. Confirmation dialogs (data-confirm)
 *   5. Live price quotes from the server (data-quote, uses fetch + JSON)
 *   6. Restaurant order running total (data-price)
 *   7. Table search filter + clickable rows
 *   8. Auto-hiding messages and print button
 *
 * NOTE: JavaScript validation is for convenience only. PHP validates every
 * value again on the server, because users can turn JavaScript off.
 */
"use strict";

document.addEventListener("DOMContentLoaded", () => {
    setupNavToggle();
    setupValidation();
    setupToggles();
    setupConfirms();
    setupQuotes();
    setupOrderTotal();
    setupTableFilter();
    setupMisc();
});

// ============================================================================
// 1. MOBILE NAVIGATION TOGGLE
// ============================================================================
function setupNavToggle() {
    const button = document.querySelector(".nav-toggle");
    const nav = document.getElementById("main-nav");
    if (!button || !nav) return;
    button.addEventListener("click", () => {
        const open = nav.classList.toggle("open");
        button.setAttribute("aria-expanded", String(open));
    });
}

// ============================================================================
// 2. FORM VALIDATION
// ============================================================================
const PHONE_PATTERN = /^(\+254|0)\d{9}$/;   // same rule as PHP input_phone()

/** Return an error message for one field, or "" if it is valid. */
function fieldError(field) {
    const value = field.value.trim();
    if (field.required && value === "") return "This field is required.";
    if (value === "") return "";
    if (field.hasAttribute("data-phone") && !PHONE_PATTERN.test(value.replace(/\s/g, ""))) {
        return "Use a phone number like 0712345678 or +254712345678.";
    }
    if (field.type === "number") {
        const number = Number(value);
        if (Number.isNaN(number)) return "Enter a number.";
        if (field.min !== "" && number < Number(field.min)) return `Must be at least ${field.min}.`;
        if (field.max !== "" && number > Number(field.max)) return `Must be at most ${field.max}.`;
    }
    return "";
}

/** Show or clear the red message under a field. */
function showFieldError(field, message) {
    let note = field.parentElement.querySelector(".field-error");
    if (!note) {
        note = document.createElement("small");
        note.className = "field-error";
        field.parentElement.appendChild(note);
    }
    note.textContent = message;
    field.classList.toggle("invalid", message !== "");
    field.setAttribute("aria-invalid", String(message !== ""));
}

function setupValidation() {
    document.querySelectorAll("form.validate").forEach((form) => {
        // Check each field as soon as the user leaves it.
        form.addEventListener("focusout", (event) => {
            if (event.target.matches("input, select")) showFieldError(event.target, fieldError(event.target));
        });
        // Check everything before submitting; disabled (hidden) fields are skipped.
        form.addEventListener("submit", (event) => {
            let firstBad = null;
            form.querySelectorAll("input:not([type=hidden]):not(:disabled), select:not(:disabled)").forEach((field) => {
                const message = fieldError(field);
                showFieldError(field, message);
                if (message && !firstBad) firstBad = field;
            });
            // Restaurant orders need at least one dish.
            if (form.hasAttribute("data-order-form") && orderTotal(form) === 0) {
                alert("Add at least one dish to the order.");
                event.preventDefault();
                return;
            }
            if (firstBad) {
                event.preventDefault();
                firstBad.focus();
            }
        });
    });
}

// ============================================================================
// 3. RADIO BUTTONS THAT SHOW/HIDE FIELD GROUPS
//    <input type="radio" data-show="#day-fields"> shows that group and hides
//    the groups of the other radios in the same set. Hidden inputs are
//    disabled so they are neither validated nor sent to the server.
// ============================================================================
function setupToggles() {
    const radios = document.querySelectorAll("input[type=radio][data-show]");
    const apply = (name) => {
        document.querySelectorAll(`input[type=radio][name="${name}"][data-show]`).forEach((radio) => {
            const group = document.querySelector(radio.dataset.show);
            if (!group) return;
            group.hidden = !radio.checked;
            group.querySelectorAll("input, select").forEach((el) => { el.disabled = !radio.checked; });
        });
    };
    radios.forEach((radio) => radio.addEventListener("change", () => apply(radio.name)));
    new Set([...radios].map((r) => r.name)).forEach(apply);   // initial state
}

// ============================================================================
// 4. CONFIRMATION BEFORE IMPORTANT ACTIONS (check-out, payment ...)
// ============================================================================
function setupConfirms() {
    document.querySelectorAll("form[data-confirm]").forEach((form) => {
        form.addEventListener("submit", (event) => {
            if (!confirm(form.dataset.confirm)) event.preventDefault();
        });
    });
}

// ============================================================================
// 5. LIVE PRICE QUOTES
//    Sends the form's current choices to api/quote.php and shows the price
//    returned by the PHP pricing classes.
// ============================================================================
function setupQuotes() {
    document.querySelectorAll("form[data-quote]").forEach((form) => {
        const output = form.querySelector(".quote");
        const idField = form.querySelector("[data-quote-id]");
        let timer = null;

        const update = async () => {
            if (!idField.value) return;
            const params = new URLSearchParams({ kind: form.dataset.quote, id: idField.value });
            const value = (selector) => form.querySelector(selector)?.value || "";
            params.set("units", value("[data-quote-units]") || "1");
            params.set("km", value("[data-quote-km]") || "1");
            params.set("days", value("[data-quote-days]") || "1");
            params.set("passengers", value("[data-quote-passengers]") || "1");
            form.querySelectorAll("[data-quote-extra]:checked").forEach((box) => params.append("extras[]", box.value));

            // Capacity warning (halls and vehicles carry data-capacity on their <option>).
            const capacity = Number(idField.selectedOptions[0]?.dataset.capacity || 0);
            const people = Number(value("[data-attendees]") || value("[data-quote-passengers]") || 0);
            const warning = capacity && people > capacity ? ` \u26A0 Only ${capacity} fit - choose a bigger option.` : "";

            try {
                const response = await fetch(`api/quote.php?${params}`, { credentials: "same-origin" });
                const data = await response.json();
                if (!response.ok) throw new Error(data.error || "Quote failed");
                let text = `Price: ${data.formatted} (${data.with_vat} incl. VAT)`;
                // Conference catering is added here because it depends on the head count.
                const cateringBox = form.querySelector("[data-catering-box]");
                if (cateringBox?.checked && people) {
                    const catering = people * Number(form.dataset.catering);
                    text += ` + catering KES ${catering.toLocaleString("en-KE", { minimumFractionDigits: 2 })}`;
                }
                output.textContent = text + warning;
                output.classList.toggle("warn", warning !== "");
            } catch (error) {
                output.textContent = "Could not get a price: " + error.message;
            }
        };

        // Wait 250 ms after typing stops so we do not call the server on every key.
        form.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(update, 250); });
        form.addEventListener("change", update);
    });
}

// ============================================================================
// 6. RESTAURANT ORDER RUNNING TOTAL
// ============================================================================
function orderTotal(form) {
    let total = 0;
    form.querySelectorAll("input[data-price]").forEach((input) => {
        total += Number(input.dataset.price) * Math.max(0, Number(input.value) || 0);
    });
    return total;
}

function setupOrderTotal() {
    const form = document.querySelector("[data-order-form]");
    if (!form) return;
    const cell = form.querySelector("[data-order-total]");
    form.addEventListener("input", () => {
        cell.textContent = "KES " + orderTotal(form).toLocaleString("en-KE", { minimumFractionDigits: 2 });
    });
}

// ============================================================================
// 7. TABLE SEARCH + CLICKABLE ROWS
// ============================================================================
function setupTableFilter() {
    document.querySelectorAll("[data-table-filter]").forEach((input) => {
        const table = document.querySelector(input.dataset.tableFilter);
        if (!table) return;
        input.addEventListener("input", () => {
            const term = input.value.toLowerCase();
            table.querySelectorAll("tbody tr").forEach((row) => {
                row.hidden = !row.textContent.toLowerCase().includes(term);
            });
        });
    });
    document.querySelectorAll("tr[data-href]").forEach((row) => {
        row.addEventListener("click", (event) => {
            if (!event.target.closest("a, button")) window.location = row.dataset.href;
        });
    });
}

// ============================================================================
// 8. SMALL EXTRAS: auto-hide messages, print button
// ============================================================================
function setupMisc() {
    document.querySelectorAll("[data-autohide]").forEach((box) => {
        setTimeout(() => box.classList.add("fade"), 6000);
    });
    document.querySelectorAll("[data-print]").forEach((button) => {
        button.addEventListener("click", () => window.print());
    });
}
