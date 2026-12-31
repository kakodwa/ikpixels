/* ==========================================================================
   IKPixels Investment — Single shared JavaScript file
   --------------------------------------------------------------------------
   Every page loads ONLY this script (with `defer`). Each feature below is a
   small, self-contained initialiser that exits quietly when its markup is not
   present on the current page, so the same bundle safely serves the whole site.

   Contents
   01. Helpers
   02. Header: mobile navigation, sticky shadow, dropdown menus
   03. Announcement ticker
   04. Scroll-reveal animation
   05. Hosting packages: monthly / annual billing switch
   06. Pricing page: quotation estimator
   07. Projects page: category filter
   08. Password reveal buttons
   09. Hosting order form: live total
   10. DNS manager: show MX priority field only for MX records
   11. Destructive-action confirmation & print buttons
   12. Dashboard sidebar: highlight the section in view
   13. Admin console: charts (Chart.js is lazy-loaded from a CDN)
   ========================================================================== */

(function () {
  "use strict";

  /* ======================================================================
     01. HELPERS
     ====================================================================== */

  // Tell CSS that JavaScript is available (enables the reveal animation).
  document.documentElement.classList.add("js");

  // Run an initialiser without letting one failure break the others.
  function safely(initialiser) {
    try {
      initialiser();
    } catch (error) {
      console.error("[IKPixels] Initialiser failed:", error);
    }
  }

  // Shorthand query helpers.
  function $(selector, scope) {
    return (scope || document).querySelector(selector);
  }

  function $$(selector, scope) {
    return Array.prototype.slice.call((scope || document).querySelectorAll(selector));
  }

  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ======================================================================
     02. HEADER: MOBILE NAVIGATION, STICKY SHADOW, DROPDOWN MENUS
     ====================================================================== */
  function initHeader() {
    const header = $("[data-header]");
    if (!header) return;

    const navToggle = $("[data-nav-toggle]", header);

    /* --- Mobile drawer (shown below 1120px, see styles.css) --- */
    function setDrawer(open) {
      header.classList.toggle("is-open", open);
      document.body.classList.toggle("nav-open", open);
      if (navToggle) navToggle.setAttribute("aria-expanded", open ? "true" : "false");
    }

    if (navToggle) {
      navToggle.addEventListener("click", function () {
        setDrawer(!header.classList.contains("is-open"));
      });
    }

    // Close the drawer when resizing back to desktop widths.
    window.addEventListener("resize", function () {
      if (window.innerWidth > 1120 && header.classList.contains("is-open")) setDrawer(false);
    });

    /* --- Dropdown menus (navigation "Hosting"/"Company" + account menu) --- */
    const menus = $$("[data-menu]", header);

    function closeAllMenus(except) {
      menus.forEach(function (menu) {
        if (menu === except) return;
        menu.classList.remove("is-open");
        const trigger = $("[data-menu-trigger]", menu);
        if (trigger) trigger.setAttribute("aria-expanded", "false");
      });
    }

    menus.forEach(function (menu) {
      const trigger = $("[data-menu-trigger]", menu);
      if (!trigger) return;

      trigger.addEventListener("click", function (event) {
        event.stopPropagation();
        const willOpen = !menu.classList.contains("is-open");
        closeAllMenus(menu);
        menu.classList.toggle("is-open", willOpen);
        trigger.setAttribute("aria-expanded", willOpen ? "true" : "false");
      });

      // Choosing a link closes the menu (useful inside the mobile drawer).
      $$("a", menu).forEach(function (link) {
        link.addEventListener("click", function () {
          closeAllMenus();
          if (window.innerWidth <= 1120 && menu.closest(".main-nav")) setDrawer(false);
        });
      });
    });

    // Clicking anywhere outside a menu closes it.
    document.addEventListener("click", function () {
      closeAllMenus();
    });

    // Escape closes menus (and returns focus to the triggering button).
    document.addEventListener("keydown", function (event) {
      if (event.key !== "Escape") return;
      const openMenu = $("[data-menu].is-open", header);
      closeAllMenus();
      if (openMenu) {
        const trigger = $("[data-menu-trigger]", openMenu);
        if (trigger) trigger.focus();
      }
      if (header.classList.contains("is-open")) setDrawer(false);
    });

    /* --- Elevation once the page has scrolled --- */
    function updateShadow() {
      header.classList.toggle("is-scrolled", window.scrollY > 4);
    }
    updateShadow();
    window.addEventListener("scroll", updateShadow, { passive: true });
  }

  /* ======================================================================
     03. ANNOUNCEMENT TICKER
     Rotates promo slides, pauses on hover/focus, and remembers dismissal for
     the browser session so visitors are not nagged on every page.
     ====================================================================== */
  function initTicker() {
    const ticker = $("[data-ticker]");
    if (!ticker) return;

    const storageKey = "ikpixels_ticker_dismissed";

    // Already dismissed this session? Hide it before first paint work.
    try {
      if (window.sessionStorage.getItem(storageKey) === "1") {
        ticker.hidden = true;
        return;
      }
    } catch (error) {
      /* sessionStorage can be blocked; ignore and continue. */
    }

    const slides = $$("[data-ticker-slide]", ticker);
    const dots = $$("[data-ticker-dot]", ticker);
    const closeBtn = $("[data-ticker-close]", ticker);
    let current = 0;
    let timer = null;

    function show(index) {
      current = (index + slides.length) % slides.length;
      slides.forEach(function (slide, i) {
        slide.classList.toggle("is-active", i === current);
      });
      dots.forEach(function (dot, i) {
        dot.classList.toggle("is-active", i === current);
        dot.setAttribute("aria-current", i === current ? "true" : "false");
      });
    }

    function start() {
      stop();
      if (slides.length < 2 || prefersReducedMotion) return;
      timer = window.setInterval(function () {
        show(current + 1);
      }, 5000);
    }

    function stop() {
      if (timer) window.clearInterval(timer);
      timer = null;
    }

    dots.forEach(function (dot) {
      dot.addEventListener("click", function () {
        show(Number(dot.dataset.tickerDot));
        start();
      });
    });

    // Pause while the visitor reads or tabs through the banner.
    ticker.addEventListener("mouseenter", stop);
    ticker.addEventListener("mouseleave", start);
    ticker.addEventListener("focusin", stop);
    ticker.addEventListener("focusout", start);

    if (closeBtn) {
      closeBtn.addEventListener("click", function () {
        ticker.hidden = true;
        stop();
        try {
          window.sessionStorage.setItem(storageKey, "1");
        } catch (error) {
          /* ignore */
        }
      });
    }

    show(0);
    start();
  }

  /* ======================================================================
     04. SCROLL-REVEAL ANIMATION
     Adds .is-revealed to [data-reveal] elements as they enter the viewport.
     ====================================================================== */
  function initReveal() {
    const items = $$("[data-reveal]");
    if (!items.length) return;

    // No observer support or motion is unwanted: show everything immediately.
    if (!("IntersectionObserver" in window) || prefersReducedMotion) {
      items.forEach(function (item) {
        item.classList.add("is-revealed");
      });
      return;
    }

    const observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-revealed");
          observer.unobserve(entry.target);
        });
      },
      { rootMargin: "0px 0px -8% 0px", threshold: 0.08 }
    );

    items.forEach(function (item) {
      observer.observe(item);
    });
  }

  /* ======================================================================
     05. HOSTING PACKAGES: MONTHLY / ANNUAL BILLING SWITCH
     The switch is a pair of real radio inputs; this only mirrors the checked
     value onto the .plans container (CSS shows the matching price block).
     ====================================================================== */
  function initBillingSwitch() {
    const plans = $("[data-plans]");
    const inputs = $$('input[name="billing-view"]');
    if (!plans || !inputs.length) return;

    function apply(value) {
      plans.dataset.billing = value === "monthly" ? "monthly" : "annual";
    }

    inputs.forEach(function (input) {
      input.addEventListener("change", function () {
        if (input.checked) apply(input.value);
      });
    });

    const checked = inputs.filter(function (input) {
      return input.checked;
    })[0];
    apply(checked ? checked.value : "annual");
  }

  /* ======================================================================
     06. PRICING PAGE: QUOTATION ESTIMATOR
     Mirrors the indicative pricing matrix published on the pricing page.
     ====================================================================== */
  function initEstimator() {
    const typeEl = $("#est-type");
    const complexityEl = $("#est-complexity");
    const hostingEl = $("#est-hosting");
    const domainEl = $("#est-domain");
    if (!typeEl || !complexityEl || !hostingEl || !domainEl) return;

    const outDev = $("#out-dev");
    const outHost = $("#out-hosting");
    const outDom = $("#out-domain");
    const outCta = $("#out-cta");

    // Indicative one-time development fee (MWK) by project type and complexity.
    const matrix = {
      starter: { basic: 150000, standard: 200000, advanced: 250000 },
      business: { basic: 300000, standard: 450000, advanced: 600000 },
      system: { basic: 700000, standard: 1200000, advanced: 2000000 },
      mobile: { basic: 1500000, standard: 2800000, advanced: 5000000 },
    };

    const hostingLabels = {
      starter: "K10,000 / month",
      professional: "K30,000 / month (est.)",
      custom: "Custom quotation",
    };

    function formatMwk(amount) {
      return amount.toLocaleString("en-US");
    }

    function update() {
      const type = typeEl.value;
      const complexity = complexityEl.value;
      const hosting = hostingEl.value;
      const amount = matrix[type][complexity];

      // Range-topping combinations are advertised with a "plus".
      const suffix = complexity === "advanced" && (type === "system" || type === "mobile") ? "+ MWK" : " MWK";

      outDev.textContent = formatMwk(amount) + suffix;
      outHost.textContent = hostingLabels[hosting];
      outDom.textContent = domainEl.checked ? "Separately priced (Annual)" : "Client owns domain";

      // Pre-fill the enquiry subject so the contact form arrives with context.
      if (outCta) {
        const typeText = typeEl.options[typeEl.selectedIndex].text.split("(")[0].trim();
        const summary = [
          "Quotation Request:",
          typeText + " (" + complexity.toUpperCase() + ")",
          "— Est. Dev: " + formatMwk(amount) + " MWK |",
          "Hosting: " + hostingLabels[hosting],
        ].join(" ");
        const base = outCta.dataset.contactUrl || outCta.getAttribute("href").split("?")[0];
        outCta.href = base + "?subject=" + encodeURIComponent(summary);
      }
    }

    [typeEl, complexityEl, hostingEl, domainEl].forEach(function (el) {
      el.addEventListener("change", update);
    });
    update();
  }

  /* ======================================================================
     07. PROJECTS PAGE: CATEGORY FILTER
     ====================================================================== */
  function initProjectFilter() {
    const filterBar = $("[data-filter-bar]");
    if (!filterBar) return;

    const buttons = $$("[data-filter]", filterBar);
    const cards = $$("[data-category]");
    const emptyNote = $("[data-filter-empty]");

    function applyFilter(value) {
      let visible = 0;

      buttons.forEach(function (button) {
        const active = button.dataset.filter === value;
        button.classList.toggle("is-active", active);
        button.setAttribute("aria-pressed", active ? "true" : "false");
      });

      cards.forEach(function (card) {
        const match = value === "all" || card.dataset.category === value;
        card.classList.toggle("is-hidden", !match);
        if (match) visible += 1;
      });

      if (emptyNote) emptyNote.hidden = visible > 0;
    }

    buttons.forEach(function (button) {
      button.addEventListener("click", function () {
        applyFilter(button.dataset.filter);
      });
    });

    // Reflect the initially active button in aria-pressed.
    const initial = buttons.filter(function (b) {
      return b.classList.contains("is-active");
    })[0];
    if (initial) applyFilter(initial.dataset.filter);
  }

  /* ======================================================================
     08. PASSWORD REVEAL BUTTONS
     Markup: <button data-password-toggle="#id_password"> ... </button>
     ====================================================================== */
  function initPasswordToggles() {
    $$("[data-password-toggle]").forEach(function (button) {
      const input = $(button.dataset.passwordToggle);
      if (!input) return;

      button.addEventListener("click", function () {
        const reveal = input.type === "password";
        input.type = reveal ? "text" : "password";
        button.classList.toggle("is-visible", reveal);
        button.setAttribute("aria-pressed", reveal ? "true" : "false");
        button.setAttribute("aria-label", reveal ? "Hide password" : "Show password");
        input.focus();
      });
    });
  }

  /* ======================================================================
     09. HOSTING ORDER FORM: LIVE TOTAL
     The form carries both prices as data attributes; the summary panel and
     the submit label update with the selected billing cycle.
     ====================================================================== */
  function initOrderSummary() {
    const form = $("[data-order-form]");
    if (!form) return;

    const totalEl = $("#orderTotal");
    const cycleRadios = $$('input[name="billing_cycle"]', form);
    if (!totalEl || !cycleRadios.length) return;

    function update() {
      const checked = cycleRadios.filter(function (r) {
        return r.checked;
      })[0];
      const cycle = checked ? checked.value : "monthly";
      totalEl.textContent = "MK " + form.dataset[cycle];
      totalEl.dataset.cycle = cycle;
    }

    cycleRadios.forEach(function (radio) {
      radio.addEventListener("change", update);
    });
    update();
  }

  /* ======================================================================
     10. DNS MANAGER: MX PRIORITY FIELD
     The priority input only makes sense for MX records.
     ====================================================================== */
  function initDnsForm() {
    const form = $("[data-dns-form]");
    if (!form) return;

    const typeSelect = $('select[name="type"]', form);
    const mxField = $("[data-mx-field]", form);
    if (!typeSelect || !mxField) return;

    function sync() {
      const isMx = typeSelect.value === "MX";
      mxField.hidden = !isMx;
      // Disable rather than just hide so hidden inputs are never submitted.
      $$("input", mxField).forEach(function (input) {
        input.disabled = !isMx;
      });
    }

    typeSelect.addEventListener("change", sync);
    sync();
  }

  /* ======================================================================
     11. DESTRUCTIVE-ACTION CONFIRMATION & PRINT BUTTONS
     Markup: <form data-confirm="Delete this DNS record?">  /  <button data-print>
     ====================================================================== */
  function initConfirmAndPrint() {
    $$("form[data-confirm]").forEach(function (form) {
      form.addEventListener("submit", function (event) {
        if (!window.confirm(form.dataset.confirm)) event.preventDefault();
      });
    });

    $$("[data-print]").forEach(function (button) {
      button.addEventListener("click", function () {
        window.print();
      });
    });
  }

  /* ======================================================================
     12. DASHBOARD SIDEBAR: HIGHLIGHT THE SECTION IN VIEW
     ====================================================================== */
  function initDashboardNav() {
    const nav = $("[data-dash-nav]");
    if (!nav || !("IntersectionObserver" in window)) return;

    const links = $$('a[href^="#"]', nav);
    const sections = links
      .map(function (link) {
        return document.getElementById(link.getAttribute("href").slice(1));
      })
      .filter(Boolean);

    if (!sections.length) return;

    function setActive(id) {
      links.forEach(function (link) {
        const active = link.getAttribute("href") === "#" + id;
        link.classList.toggle("is-active", active);
        if (active) {
          link.setAttribute("aria-current", "true");
        } else {
          link.removeAttribute("aria-current");
        }
      });
    }

    const observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) setActive(entry.target.id);
        });
      },
      { rootMargin: "-30% 0px -60% 0px", threshold: 0 }
    );

    sections.forEach(function (section) {
      observer.observe(section);
    });

    // Clicking a link highlights it immediately (before smooth scroll ends).
    links.forEach(function (link) {
      link.addEventListener("click", function () {
        setActive(link.getAttribute("href").slice(1));
      });
    });
  }

  /* ======================================================================
     13. ADMIN CONSOLE: CHARTS
     Chart.js is only fetched when the admin dashboard data block exists, so
     public pages never pay for it. The JSON comes from {{ ik_charts|json_script }}.
     ====================================================================== */
  function loadChartJs() {
    if (window.Chart) return Promise.resolve(window.Chart);

    return new Promise(function (resolve, reject) {
      const script = document.createElement("script");
      script.src = "https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js";
      script.async = true;
      script.onload = function () {
        resolve(window.Chart);
      };
      script.onerror = function () {
        reject(new Error("Chart.js could not be loaded"));
      };
      document.head.appendChild(script);
    });
  }

  function initAdminCharts() {
    const dataEl = document.getElementById("ik-charts-data");
    if (!dataEl) return;

    const canvases = {
      revenue: document.getElementById("revenueChart"),
      invoices: document.getElementById("invoiceStatusChart"),
      hosting: document.getElementById("hostingStatusChart"),
      enquiries: document.getElementById("enquiryStatusChart"),
    };
    if (!canvases.revenue || !canvases.invoices || !canvases.hosting || !canvases.enquiries) return;

    const data = JSON.parse(dataEl.textContent);

    // Read palette from CSS tokens so charts follow the design system.
    const styles = getComputedStyle(document.documentElement);
    const token = function (name, fallback) {
      return (styles.getPropertyValue(name) || fallback).trim();
    };
    const colors = {
      signal: token("--signal", "#f26606"),
      signalSoft: token("--signal-soft", "#ff7a1f"),
      ink: token("--ink-900", "#0b1a2a"),
      inkSoft: token("--ink-700", "#1c3a56"),
      muted: token("--muted", "#5b6d82"),
      ok: token("--ok", "#0e7d57"),
      bad: token("--bad", "#b83a2c"),
      line: token("--line", "#d9e2eb"),
    };

    loadChartJs()
      .then(function (Chart) {
        Chart.defaults.font.family = '"Inter", system-ui, sans-serif';
        Chart.defaults.color = colors.muted;

        const grid = { color: colors.line, drawTicks: false };

        // 1. Monthly revenue — vertical bars
        new Chart(canvases.revenue, {
          type: "bar",
          data: {
            labels: data.revenue.labels,
            datasets: [
              {
                label: "Revenue (MWK)",
                data: data.revenue.values,
                backgroundColor: colors.signal,
                hoverBackgroundColor: colors.signalSoft,
                borderRadius: 6,
                maxBarThickness: 42,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { beginAtZero: true, grid: grid, border: { display: false } }, x: { grid: { display: false } } },
          },
        });

        // 2. Invoice status — doughnut
        new Chart(canvases.invoices, {
          type: "doughnut",
          data: {
            labels: data.invoices.labels,
            datasets: [
              {
                data: data.invoices.values,
                backgroundColor: [colors.ok, colors.signal, colors.bad, colors.muted],
                borderWidth: 2,
                borderColor: "#ffffff",
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "62%",
            plugins: { legend: { position: "bottom", labels: { boxWidth: 12, usePointStyle: true } } },
          },
        });

        // 3. Hosting accounts by status — doughnut
        new Chart(canvases.hosting, {
          type: "doughnut",
          data: {
            labels: data.hosting.labels,
            datasets: [
              {
                data: data.hosting.values,
                backgroundColor: [colors.ok, colors.signalSoft, colors.bad, "#94a3b8", colors.inkSoft],
                borderWidth: 2,
                borderColor: "#ffffff",
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "62%",
            plugins: { legend: { position: "bottom", labels: { boxWidth: 12, usePointStyle: true } } },
          },
        });

        // 4. Enquiry pipeline — horizontal bars
        new Chart(canvases.enquiries, {
          type: "bar",
          data: {
            labels: data.enquiries.labels,
            datasets: [
              {
                label: "Enquiries",
                data: data.enquiries.values,
                backgroundColor: colors.ink,
                hoverBackgroundColor: colors.signal,
                borderRadius: 6,
                maxBarThickness: 26,
              },
            ],
          },
          options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
              x: { beginAtZero: true, ticks: { precision: 0 }, grid: grid, border: { display: false } },
              y: { grid: { display: false } },
            },
          },
        });
      })
      .catch(function (error) {
        console.warn("[IKPixels] Admin charts unavailable:", error.message);
      });
  }

  /* ======================================================================
     BOOTSTRAP
     Deferred scripts run after the DOM is parsed, so initialisers can run
     immediately.
     ====================================================================== */
  safely(initHeader);
  safely(initTicker);
  safely(initReveal);
  safely(initBillingSwitch);
  safely(initEstimator);
  safely(initProjectFilter);
  safely(initPasswordToggles);
  safely(initOrderSummary);
  safely(initDnsForm);
  safely(initConfirmAndPrint);
  safely(initDashboardNav);
  safely(initAdminCharts);
})();
