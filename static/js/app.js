/* Shared demo behaviour: AJAX + CSRF, toasts, role switch, explain mode, locked features, WhatsApp previews, chat widget. */
(function ($) {
  "use strict";
  function getCookie(name) {
    const m = document.cookie.match("(^|;)\\s*" + name + "\\s*=\\s*([^;]+)");
    return m ? decodeURIComponent(m.pop()) : "";
  }
  $.ajaxSetup({
    headers: { "X-Requested-With": "XMLHttpRequest" },
    beforeSend: function (xhr, s) { if (!/^(GET|HEAD|OPTIONS)$/i.test(s.type)) xhr.setRequestHeader("X-CSRFToken", getCookie("csrftoken")); }
  });

  const esc = (s) => $("<div>").text(s == null ? "" : String(s)).html();
  window.esc = esc;

  window.toast = function (msg, isErr) {
    let wrap = $(".toast-wrap");
    if (!wrap.length) wrap = $('<div class="toast-wrap" role="status" aria-live="polite"></div>').appendTo("body");
    const t = $('<div class="toast-msg"></div>').toggleClass("err", !!isErr).text(msg).appendTo(wrap);
    setTimeout(() => t.fadeOut(300, () => t.remove()), isErr ? 5000 : 3200);
  };

  window.ajaxError = function (xhr) {
    let m = "Something went wrong. Please try again.";
    const j = xhr.responseJSON;
    if (j) {
      if (j.error) m = j.error;
      else if (j.errors) m = Object.entries(j.errors).map(([k, v]) => (k === "__all__" ? "" : k + ": ") + v.join(" ")).join(" | ");
    }
    toast(m, true);
  };

  /* WhatsApp preview modal */
  window.showWA = function (title, message, waLink) {
    const $m = $("#waModal");
    $m.find(".modal-title").text(title || "WhatsApp preview");
    $m.find(".wa-bubble").text(message);
    $m.find(".wa-open").attr("href", waLink || "#").toggle(!!waLink);
    bootstrap.Modal.getOrCreateInstance($m[0]).show();
  };

  /* Generic AJAX forms: <form class="ajax-form" data-reload="1"> */
  $(document).on("submit", "form.ajax-form", function (e) {
    e.preventDefault();
    const $f = $(this), fd = new FormData(this), $b = $f.find("[type=submit]").prop("disabled", true);
    $.ajax({ url: $f.attr("action"), type: "POST", data: fd, processData: false, contentType: false })
      .done(function (r) {
        if (r.message) toast(r.message);
        if (r.preview) showWA("Message to patient (preview)", r.preview, r.wa);
        $f.trigger("ajax:done", [r]);
        if ($f.data("reload")) setTimeout(() => location.reload(), r.preview ? 2500 : 600);
        if ($f.data("reset")) $f[0].reset();
        if (r.url && $f.data("follow")) location.href = r.url;
      })
      .fail(ajaxError).always(() => $b.prop("disabled", false));
  });

  /* Role switcher */
  window.switchRole = function (role, next) {
    const f = $("<form method='post'></form>").attr("action", "/demo/role/" + role + "/");
    f.append($("<input type='hidden' name='csrfmiddlewaretoken'>").val(getCookie("csrftoken")));
    if (next) f.append($("<input type='hidden' name='next'>").val(next));
    f.appendTo("body").trigger("submit");
  };
  $(document).on("click", "[data-role-switch]", function (e) {
    e.preventDefault();
    switchRole($(this).data("role-switch"), $(this).data("next") || $(this).attr("href") !== "#" && $(this).attr("href") || "");
  });

  /* Explain mode */
  function setExplain(on) {
    $("body").toggleClass("explain-on", on);
    $("#explainToggle").prop("checked", on);
    localStorage.setItem("explain", on ? "1" : "0");
  }
  $(document).on("change", "#explainToggle", function () { setExplain(this.checked); if (this.checked) toast("Explain mode on: tap the yellow 'i' badges."); });

  /* Locked features */
  $(document).on("click", "[data-locked]", function (e) {
    e.preventDefault();
    const $m = $("#lockedModal"), $t = $(this);
    $m.find(".modal-title").text($t.data("title"));
    $m.find(".locked-text").text($t.data("text"));
    $m.data("feature", $t.data("locked"));
    bootstrap.Modal.getOrCreateInstance($m[0]).show();
  });
  $(document).on("click", "#lockedInterest", function () {
    $.post("/demo/interest/", { feature: $("#lockedModal").data("feature") }).done(function (r) {
      toast("Thanks! Interest noted.");
      window.open(r.wa, "_blank", "noopener");
    }).fail(ajaxError);
  });

  /* Demo-only buttons */
  $(document).on("click", "[data-demo-msg]", function (e) { e.preventDefault(); toast($(this).data("demo-msg")); });

  /* Chat (website widget + simulator share this) */
  window.Chat = function ($root, channel) {
    const $body = $root.find(".wa-body"), $in = $root.find("input[name=text]");
    function add(text, who, extra) {
      const $b = $('<div class="wa-bubble"></div>').addClass(who === "user" ? "" : "in").text(text);
      if (extra && extra.flag) $b.addClass("flag-" + extra.flag);
      if (extra && extra.sources && extra.sources.length) $b.append($('<div class="src"></div>').text("Source: " + extra.sources.join(" · ")));
      $body.append($b);
      $body.scrollTop($body[0].scrollHeight);
    }
    function send(text) {
      if (!text.trim()) return;
      add(text, "user");
      $in.val("");
      const $typing = $('<div class="wa-bubble in text-muted">typing…</div>').appendTo($body);
      $.post("/assistant/send/", { text: text, channel: channel }).done(function (r) {
        $typing.remove();
        add(r.text, "bot", r);
        if (r.flag === "booking" && /Booked!/.test(r.text)) toast("Booking created – visible on the Front desk OPD board.");
        if (r.flag === "handover" || r.flag === "emergency") toast("A CRM lead was created for the front desk.");
      }).fail(function (x) { $typing.remove(); ajaxError(x); });
    }
    $root.find("form").on("submit", function (e) { e.preventDefault(); send($in.val()); });
    $root.on("click", "[data-say]", function () { send($(this).data("say")); });
    $root.find("[data-chat-reset]").on("click", function () {
      $.post("/assistant/reset/", { channel: channel }).done(() => { $body.find(".wa-bubble").not(".welcome").remove(); toast("New chat started."); });
    });
    return { send: send };
  };

  $(function () {
    setExplain(localStorage.getItem("explain") === "1");
    document.querySelectorAll('[data-bs-toggle="tooltip"]').forEach((el) => new bootstrap.Tooltip(el));
    const $w = $("#chatPanel");
    if ($w.length) {
      window.siteChat = Chat($w, "web");
      $("#chatFab").on("click", () => $w.toggleClass("open"));
      $w.find(".btn-close").on("click", () => $w.removeClass("open"));
    }
    // Show the reset spinner
    $("#resetForm").on("submit", function () { $(this).find("button").prop("disabled", true).html('<span class="spinner-border spinner-border-sm"></span> Resetting…'); });
  });
})(jQuery);
