/* Lightweight guided tour (jQuery). Steps live in static/tour/tour_steps.json.
   State is kept in sessionStorage so the tour continues across pages and role switches. */
(function ($) {
  "use strict";
  const KEY = "demoTour";
  let data = null, $hole, $card, $block;

  function state() { try { return JSON.parse(sessionStorage.getItem(KEY)); } catch (e) { return null; } }
  function save(s) { s ? sessionStorage.setItem(KEY, JSON.stringify(s)) : sessionStorage.removeItem(KEY); }
  function load() { return data ? $.Deferred().resolve(data) : $.getJSON("/demo/tour.json").then((d) => (data = d)); }

  function samePage(url) {
    const a = new URL(url, location.origin);
    return a.pathname === location.pathname && (!a.search || a.search === location.search);
  }

  function clear() { $hole && $hole.remove(); $card && $card.remove(); $block && $block.remove(); $(window).off(".tour"); $(document).off("keydown.tour"); }

  function end() { save(null); clear(); toast("Tour closed. Start again any time from the Tour button."); }

  function go(tourKey, idx) {
    load().then(function () {
      const tour = data.tours[tourKey];
      if (!tour) return;
      if (idx < 0) idx = 0;
      if (idx >= tour.steps.length) { save(null); clear(); toast("Tour finished – thank you!"); return; }
      save({ tour: tourKey, i: idx });
      const st = tour.steps[idx];
      const role = st.role || null;
      const curRole = $("body").data("role");
      if (role && role !== curRole) { switchRole(role, st.url); return; }
      const onPage = st.match ? location.pathname.startsWith(st.match) : samePage(st.url);
      if (st.url && !onPage) { location.href = st.url; return; }
      render(tour, st, idx);
    });
  }

  function place(st) {
    const $el = st.selector ? $(st.selector).filter(":visible").first() : $();
    const card = $card[0];
    if ($el.length) {
      const el = $el[0];
      if (!st._scrolled) { el.scrollIntoView({ block: "center", behavior: "instant" }); st._scrolled = true; }
      const r = el.getBoundingClientRect(), pad = 6;
      $hole.show().css({ top: r.top - pad, left: r.left - pad, width: r.width + pad * 2, height: Math.min(r.height + pad * 2, window.innerHeight - 20) });
      const cw = card.offsetWidth, ch = card.offsetHeight;
      let top = r.bottom + 14, left = Math.min(Math.max(12, r.left), window.innerWidth - cw - 12);
      if (top + ch > window.innerHeight - 10) top = r.top - ch - 14;
      if (top < 66) { top = Math.min(window.innerHeight - ch - 12, Math.max(66, r.top + 20)); left = Math.min(window.innerWidth - cw - 12, r.right + 14 > window.innerWidth - cw ? 12 : r.right + 14); }
      $card.css({ top: top, left: left });
    } else {
      $hole.show().css({ top: window.innerHeight / 2, left: window.innerWidth / 2, width: 0, height: 0 });
      $card.css({ top: Math.max(80, window.innerHeight / 2 - card.offsetHeight / 2), left: Math.max(12, window.innerWidth / 2 - card.offsetWidth / 2) });
    }
  }

  function render(tour, st, idx) {
    clear();
    if (st.action) runAction(st.action);
    $block = $('<div class="tour-block"></div>').appendTo("body");
    $hole = $('<div class="tour-hole"></div>').appendTo("body");
    const n = tour.steps.length;
    const dots = tour.steps.map((_, k) => `<i class="${k === idx ? "on" : k < idx ? "done" : ""}"></i>`).join("");
    $card = $(`<div class="tour-card" role="dialog" aria-live="polite">
        <div class="d-flex justify-content-between align-items-center"><span class="count">${esc(tour.title)} · Step ${idx + 1} of ${n}</span>
        <button class="btn-close btn-sm" aria-label="Close tour"></button></div>
        <h5 class="mt-1">${esc(st.title)}</h5><div>${esc(st.text)}</div>
        <div class="tour-dots">${dots}</div>
        <div class="d-flex gap-2 justify-content-between">
          <button class="btn btn-sm btn-link text-muted px-0 t-skip">Skip tour</button>
          <div class="d-flex gap-2"><button class="btn btn-sm btn-outline-secondary t-back" ${idx === 0 ? "disabled" : ""}>Back</button>
          <button class="btn btn-sm btn-brand t-next">${idx === n - 1 ? "Finish" : "Next"}</button></div></div></div>`).appendTo("body");
    $card.find(".t-next").on("click", () => go(state().tour, idx + 1)).trigger("focus");
    $card.find(".t-back").on("click", () => go(state().tour, idx - 1));
    $card.find(".t-skip, .btn-close").on("click", end);
    const doPlace = () => place(st);
    st._scrolled = false;
    setTimeout(doPlace, st.action ? 450 : 60);
    setTimeout(doPlace, st.action ? 1200 : 500);  // re-measure after late layout (charts, chat replies)
    $(window).on("resize.tour scroll.tour", doPlace);
    $(document).on("keydown.tour", function (e) {
      if (!state()) return;
      if (e.key === "ArrowRight") go(state().tour, idx + 1);
      if (e.key === "ArrowLeft" && idx) go(state().tour, idx - 1);
      if (e.key === "Escape") end();
    });
  }

  function runAction(a) {
    if (a.startsWith("click:")) $(a.slice(6)).first().trigger("click");
    if (a.startsWith("say:") && window.waChat) window.waChat.send(a.slice(4));
    if (a.startsWith("sayweb:") && window.siteChat) { $("#chatPanel").addClass("open"); window.siteChat.send(a.slice(7)); }
    if (a === "explain-on") { $("#explainToggle").prop("checked", true).trigger("change"); }
  }

  window.startTour = function (key) { $(document).off("keydown.tour"); go(key || "main", 0); };

  $(function () {
    $(document).on("click", "[data-tour]", function (e) { e.preventDefault(); startTour($(this).data("tour")); });
    const s = state();
    if (s) setTimeout(() => go(s.tour, s.i), 300);
  });
})(jQuery);
