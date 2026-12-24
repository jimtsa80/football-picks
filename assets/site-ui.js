/* Πάμε Κουβά AI — interactive UI (tabs, chart tip, filters, copy link) */
(function () {
  "use strict";

  function qs(sel, root) {
    return (root || document).querySelector(sel);
  }
  function qsa(sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  }

  /* —— Pick category tabs —— */
  function initPickTabs() {
    var tabs = qs(".pick-tabs");
    var board = qs("#picksBoard");
    if (!tabs || !board || tabs.hasAttribute("hidden")) return;
    var btns = qsa(".pick-tab", tabs);
    if (!btns.length) return;

    function syncEmptySections() {
      var tab = board.getAttribute("data-tab") || "all";
      qsa("section.sec, details.legacy", board).forEach(function (sec) {
        var cards = qsa("article.card", sec).filter(function (c) {
          if (c.classList.contains("empty")) return false;
          if (tab === "all") return true;
          var cats = (c.getAttribute("data-cat") || "").split(/\s+/);
          return cats.indexOf(tab) !== -1;
        });
        if (cards.length) sec.classList.remove("is-tab-empty");
        else sec.classList.add("is-tab-empty");
      });
    }

    function setTab(id) {
      board.setAttribute("data-tab", id || "all");
      btns.forEach(function (b) {
        b.setAttribute("aria-selected", b.getAttribute("data-tab") === (id || "all") ? "true" : "false");
      });
      syncEmptySections();
      try {
        sessionStorage.setItem("pk-pick-tab", id || "all");
      } catch (e) {}
    }

    btns.forEach(function (b) {
      b.addEventListener("click", function () {
        setTab(b.getAttribute("data-tab") || "all");
      });
    });

    var start = "all";
    try {
      var v = sessionStorage.getItem("pk-pick-tab");
      if (v && qs('.pick-tab[data-tab="' + v + '"]', tabs)) start = v;
    } catch (e) {}
    setTab(start);

    /* Re-assert after sort script rewrites board */
    var mo = new MutationObserver(function () {
      var cur = board.getAttribute("data-tab") || "all";
      board.setAttribute("data-tab", cur);
      syncEmptySections();
    });
    mo.observe(board, { childList: true });
  }

  /* —— Record recent-result filters —— */
  function initRecFilters() {
    var bar = qs(".rec-filters");
    var list = qs("ul.rec-list[data-rec-filterable]");
    if (!bar || !list) return;
    var btns = qsa(".rec-fbtn", bar);
    function apply(mode) {
      list.setAttribute("data-filter", mode || "all");
      btns.forEach(function (b) {
        b.setAttribute("aria-pressed", b.getAttribute("data-filter") === (mode || "all") ? "true" : "false");
      });
    }
    btns.forEach(function (b) {
      b.addEventListener("click", function () {
        apply(b.getAttribute("data-filter") || "all");
      });
    });
    apply("all");
  }

  /* —— Profit chart tooltip —— */
  function initChartTip() {
    var wrap = qs(".rec-chart");
    if (!wrap) return;
    var svg = qs("svg", wrap);
    if (!svg) return;
    var circles = qsa("circle[data-date]", svg);
    if (!circles.length) return;

    var tip = qs(".chart-tip", wrap);
    if (!tip) {
      tip = document.createElement("div");
      tip.className = "chart-tip";
      tip.setAttribute("role", "tooltip");
      tip.innerHTML = "<span class='d'></span><b class='u'></b>";
      wrap.appendChild(tip);
    }
    var tipD = qs(".d", tip);
    var tipU = qs(".u", tip);
    var active = null;

    function svgPoint(circ) {
      var cx = parseFloat(circ.getAttribute("cx")) || 0;
      var cy = parseFloat(circ.getAttribute("cy")) || 0;
      var vb = (svg.getAttribute("viewBox") || "0 0 390 300").split(/\s+/).map(Number);
      var rect = svg.getBoundingClientRect();
      var wrapRect = wrap.getBoundingClientRect();
      var x = rect.left - wrapRect.left + (cx / vb[2]) * rect.width;
      var y = rect.top - wrapRect.top + (cy / vb[3]) * rect.height;
      return { x: x, y: y };
    }

    function show(circ) {
      if (active) active.classList.remove("tip-active");
      active = circ;
      circ.classList.add("tip-active");
      var date = circ.getAttribute("data-date") || "";
      var units = circ.getAttribute("data-units") || "";
      if (tipD) tipD.textContent = date;
      if (tipU) tipU.textContent = units + " μονάδες";
      var pt = svgPoint(circ);
      tip.style.left = pt.x + "px";
      tip.style.top = pt.y + "px";
      tip.classList.add("is-on");
    }

    function hide() {
      if (active) active.classList.remove("tip-active");
      active = null;
      tip.classList.remove("is-on");
    }

    circles.forEach(function (c) {
      c.addEventListener("mouseenter", function () {
        show(c);
      });
      c.addEventListener("mouseleave", hide);
      c.addEventListener("focus", function () {
        show(c);
      });
      c.addEventListener("blur", hide);
      c.setAttribute("tabindex", "0");
      c.addEventListener(
        "click",
        function (e) {
          e.preventDefault();
          if (active === c && tip.classList.contains("is-on")) hide();
          else show(c);
        },
        { passive: false }
      );
      c.addEventListener(
        "touchstart",
        function (e) {
          e.preventDefault();
          if (active === c && tip.classList.contains("is-on")) hide();
          else show(c);
        },
        { passive: false }
      );
    });

    document.addEventListener("click", function (e) {
      if (!wrap.contains(e.target)) hide();
    });
  }

  /* —— Copy link —— */
  function initCopyLinks() {
    qsa(".share-copy").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var url = btn.getAttribute("data-url") || window.location.href;
        function done() {
          var prev = btn.textContent;
          btn.setAttribute("data-copied", "1");
          btn.textContent = "Αντιγράφηκε";
          setTimeout(function () {
            btn.removeAttribute("data-copied");
            btn.textContent = prev;
          }, 1600);
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(url).then(done).catch(function () {
            window.prompt("Αντιγραφή συνδέσμου:", url);
          });
        } else {
          window.prompt("Αντιγραφή συνδέσμου:", url);
        }
      });
    });
  }

  function boot() {
    initPickTabs();
    initRecFilters();
    initChartTip();
    initCopyLinks();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
