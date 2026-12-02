/* Small helpers for the pages (owner: Abenov Altair, week 14 - new front).
   No inline scripts in the templates: everything is here, the HTML only has data-* attributes.
   Every page also works without JavaScript - this only makes it more comfortable. */
document.addEventListener("DOMContentLoaded", () => {
  // <form data-confirm="Cancel order #5?"> asks before sending
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (!window.confirm(form.dataset.confirm)) e.preventDefault();
    });
  });

  // <form data-once>: the button is blocked after the first click (the server also checks the order token)
  document.querySelectorAll("form[data-once]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (e.defaultPrevented) return;
      setTimeout(() => form.querySelectorAll("button[type=submit]").forEach((b) => { b.disabled = true; }), 0);
    });
  });

  // live total: <input data-price="12000" data-total="#total">; the server calculates the total again
  // week 14 (Aigerim): data-tiers="1:12000,10:11400,50:10800" - wholesale price for the quantity
  const money = (n) => n.toLocaleString("ru-RU").replace(/\u00a0/g, " ") + " ₸";
  document.querySelectorAll("input[data-price]").forEach((input) => {
    const target = document.querySelector(input.dataset.total);
    if (!target) return;
    const tiers = (input.dataset.tiers || "").split(",").filter(Boolean).map((t) => t.split(":").map(Number));
    const priceFor = (n) => {
      let price = Number(input.dataset.price);
      tiers.forEach(([from, unit]) => { if (n >= from) price = unit; });
      return price;
    };
    const update = () => {
      const n = parseInt(input.value, 10);
      target.textContent = money(Number.isInteger(n) && n > 0 ? n * priceFor(n) : 0);
    };
    input.addEventListener("input", update);
    update();
  });

  // "Show passwords"
  const show = document.getElementById("show-pw");
  if (show) {
    show.addEventListener("change", () => {
      document.querySelectorAll("input[data-password]").forEach((i) => { i.type = show.checked ? "text" : "password"; });
    });
  }

  // registration: company fields only for a company account
  const company = document.querySelector("[data-company-fields]");
  if (company) {
    const radios = document.querySelectorAll("input[name=account_type]");
    const sync = () => {
      const isCompany = document.querySelector("input[name=account_type]:checked")?.value === "company";
      company.hidden = !isCompany;
    };
    radios.forEach((r) => r.addEventListener("change", sync));
    sync();
  }

  // filters on a phone: the button opens and closes the side panel
  document.querySelectorAll("[data-toggle]").forEach((btn) => {
    const panel = document.querySelector(btn.dataset.toggle);
    btn.addEventListener("click", () => panel && panel.classList.toggle("is-open"));
  });

  // PC builder power meter: widths come from data-* (no inline styles)
  document.querySelectorAll("[data-width]").forEach((el) => { el.style.width = el.dataset.width + "%"; });
  document.querySelectorAll("[data-left]").forEach((el) => { el.style.left = el.dataset.left + "%"; });

  // week 14 (Ramazan): "Print / PDF" button on the documents page
  document.querySelectorAll("[data-print]").forEach((btn) => btn.addEventListener("click", () => window.print()));

  // the user menu closes on a click outside of it
  document.addEventListener("click", (e) => {
    document.querySelectorAll("details.umenu[open]").forEach((d) => { if (!d.contains(e.target)) d.open = false; });
  });
});
