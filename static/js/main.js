/**
 * Lightweight UI helpers for Spendly.
 */
document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
        const message = form.getAttribute("data-confirm") || "Are you sure?";
        if (!window.confirm(message)) {
            event.preventDefault();
        }
    });
});
