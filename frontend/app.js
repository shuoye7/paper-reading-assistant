/* 文献阅读与整理助手前端逻辑
 * 分区：api / state / render / evidence-drawer / events / mock
 * 安全：所有动态文本均使用 textContent / createElement，禁止 innerHTML 注入。
 */
(function () {
  "use strict";

  var API_BASE = "";
  var REQUEST_TIMEOUT = 8000;

  var state = {
    papers: [],
    mode: "offline",
    mock: false,
    tab: "qa",
    evidence: {},
    currentEvidence: null,
    lastFocus: null
  };

  /* ============ api ============ */
  var api = {
    request: function (path, options) {
      var controller = new AbortController();
      var timer = setTimeout(function () { controller.abort(); }, REQUEST_TIMEOUT);
      var opts = Object.assign(
        { headers: { "Content-Type": "application/json" }, signal: controller.signal },
        options || {}
      );
      return fetch(API_BASE + path, opts)
        .then(function (resp) {
          return resp.text().then(function (text) {
            var payload = {};
            if (text) {
              try { payload = JSON.parse(text); }
              catch (e) { throw new Error("响应不是合法 JSON"); }
            }
            return payload;
          });
        })
        .finally(function () { clearTimeout(timer); });
    },
    get: function (path) { return this.request(path, { method: "GET" }); },
    post: function (path, body) {
      return this.request(path, { method: "POST", body: JSON.stringify(body || {}) });
    }
  };

  /* ============ render helpers ============ */
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function byId(id) { return document.getElementById(id); }

  function setMode(mode) {
    state.mode = mode;
    var badge = byId("mode-badge");
    badge.textContent = mode;
    badge.className = "badge";
    if (mode === "online") badge.classList.add("online");
    if (mode === "mock") badge.classList.add("mock");
  }

  function setTrace(traceId) {
    byId("trace-badge").textContent = "trace: " + (traceId || "-");
  }

  function showError(msg) {
    var bar = byId("error-bar");
    bar.textContent = msg;
    bar.classList.remove("hidden");
  }

  function clearError() {
    var bar = byId("error-bar");
    bar.textContent = "";
    bar.classList.add("hidden");
  }

  /* ============ dashboard ============ */
  function setStat(id, value) {
    var node = byId(id);
    if (!node) return;
    if (value === undefined || value === null || value === "") {
      node.textContent = "--";
    } else {
      node.textContent = String(value);
    }
  }

  function applyHealth(health) {
    var h = health || {};
    setMode(h.mode || "offline");
    setStat("stat-papers", h.paper_count);
    setStat("stat-pages", h.page_count);
    setStat("stat-chunks", h.chunk_count);
    setStat("stat-traces", h.trace_count);
    setStat("stat-mode", h.mode);
    setStat("stat-mcp", h.mcp_tool);
    byId("health").textContent = "索引：" + (h.index_loaded ? "已加载" : "未加载");
  }

  function setDashboardUnavailable() {
    ["stat-papers", "stat-pages", "stat-chunks", "stat-traces", "stat-mode", "stat-mcp"].forEach(function (id) {
      setStat(id, null);
    });
  }

  function renderPaperList(papers) {
    var ul = byId("paper-list");
    ul.textContent = "";
    papers.forEach(function (p) {
      var li = el("li");
      if (!p.indexed) li.classList.add("unindexed");
      var head = el("div");
      head.appendChild(el("span", "pid", (p.paper_id || "").toUpperCase() + " "));
      head.appendChild(el("span", "pid", p.title || ""));
      li.appendChild(head);
      li.appendChild(el("div", "pmeta", (p.year || "?") + " · " + (p.chunk_count || 0) + " chunks"));
      ul.appendChild(li);
    });
  }

  function populateSelectors(papers) {
    var cardSel = byId("card-paper");
    var metaSel = byId("meta-paper");
    var qaGroup = byId("qa-papers");
    var cmpGroup = byId("compare-papers");
    cardSel.textContent = "";
    qaGroup.textContent = "";
    cmpGroup.textContent = "";

    while (metaSel.options.length > 1) metaSel.remove(1);

    papers.forEach(function (p) {
      var label = (p.paper_id || "").toUpperCase();
      var opt = el("option", null, label + " · " + (p.title || ""));
      opt.value = p.paper_id;
      cardSel.appendChild(opt);

      var metaOpt = el("option", null, label);
      metaOpt.value = p.paper_id;
      metaSel.appendChild(metaOpt);

      qaGroup.appendChild(makeCheckbox("qa-papers", p.paper_id, label));
      cmpGroup.appendChild(makeCheckbox("compare-papers", p.paper_id, label));
    });
  }

  function makeCheckbox(groupId, value, label) {
    var wrap = el("label");
    var input = document.createElement("input");
    input.type = "checkbox";
    input.value = value;
    input.setAttribute("data-group", groupId);
    wrap.appendChild(input);
    wrap.appendChild(document.createTextNode(" " + label));
    return wrap;
  }

  function selectedValues(groupId) {
    var nodes = document.querySelectorAll('input[type="checkbox"][data-group="' + groupId + '"]');
    var out = [];
    nodes.forEach(function (n) { if (n.checked) out.push(n.value); });
    return out;
  }

  /* ============ evidence index & drawer ============ */
  function buildEvidenceIndex(data, hits) {
    state.evidence = {};
    var scoreMap = {};
    (hits || []).forEach(function (hit) {
      if (hit && hit.chunk_id) {
        var s = hit.score;
        if (scoreMap[hit.chunk_id] === undefined || s > scoreMap[hit.chunk_id]) {
          scoreMap[hit.chunk_id] = s;
        }
      }
    });

    function add(c) {
      if (!c || !c.chunk_id) return;
      var rec = state.evidence[c.chunk_id];
      if (!rec) {
        rec = {
          paper_id: c.paper_id,
          paper_name: c.paper_name,
          page: c.page,
          chunk_id: c.chunk_id,
          snippet: c.snippet || "",
          score: null
        };
        state.evidence[c.chunk_id] = rec;
      }
      if (!rec.snippet && c.snippet) rec.snippet = c.snippet;
      if (scoreMap[c.chunk_id] !== undefined) rec.score = scoreMap[c.chunk_id];
    }

    if (!data) return;
    if (Array.isArray(data.citations)) data.citations.forEach(add);
    if (data.evidence && typeof data.evidence === "object") {
      Object.keys(data.evidence).forEach(function (k) {
        (data.evidence[k] || []).forEach(add);
      });
    }
    if (Array.isArray(data.cells)) {
      data.cells.forEach(function (row) {
        (row || []).forEach(function (cell) {
          if (cell && cell.source) add(cell.source);
        });
      });
    }
  }

  function citeBtn(c) {
    var name = c.paper_name || (c.paper_id ? String(c.paper_id).toUpperCase() : "论文");
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "cite-btn";
    btn.textContent = name + " · 第 " + c.page + " 页 · " + (c.chunk_id || "");
    btn.setAttribute("aria-label", "查看引用证据：" + name + " 第 " + c.page + " 页 " + (c.chunk_id || ""));
    btn.addEventListener("click", function () { openEvidence(c, btn); });
    return btn;
  }

  function openEvidence(c, trigger) {
    var rec = state.evidence[c.chunk_id] || c;
    state.currentEvidence = rec;
    state.lastFocus = trigger || null;

    var paperText = rec.paper_name
      ? rec.paper_name + (rec.paper_id ? "（" + rec.paper_id + "）" : "")
      : (rec.paper_id || "-");
    byId("drawer-paper").textContent = paperText;
    byId("drawer-page").textContent = rec.page !== undefined && rec.page !== null ? "第 " + rec.page + " 页" : "-";
    byId("drawer-chunk").textContent = rec.chunk_id || "-";
    byId("drawer-score").textContent = rec.score !== undefined && rec.score !== null ? String(rec.score) : "—";
    byId("drawer-snippet").textContent = rec.snippet || "（无可用片段）";
    byId("drawer-copied").classList.add("hidden");

    byId("evidence-overlay").classList.remove("hidden");
    var drawer = byId("evidence-drawer");
    drawer.classList.remove("hidden");
    drawer.classList.add("open");
    drawer.setAttribute("aria-hidden", "false");
    document.body.classList.add("drawer-open");
    byId("drawer-close").focus();
  }

  function closeEvidence() {
    var drawer = byId("evidence-drawer");
    byId("evidence-overlay").classList.add("hidden");
    drawer.classList.add("hidden");
    drawer.classList.remove("open");
    drawer.setAttribute("aria-hidden", "true");
    document.body.classList.remove("drawer-open");
    if (state.lastFocus && typeof state.lastFocus.focus === "function") {
      state.lastFocus.focus();
    }
    state.lastFocus = null;
  }

  function fallbackCopy(text) {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); } catch (e) { /* ignore */ }
    document.body.removeChild(ta);
  }

  function copyCurrentCitation() {
    var rec = state.currentEvidence;
    if (!rec) return;
    var name = rec.paper_name || (rec.paper_id ? String(rec.paper_id).toUpperCase() : "论文");
    var text = name + ", p." + rec.page + ", " + rec.chunk_id;
    var done = function () { byId("drawer-copied").classList.remove("hidden"); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () { fallbackCopy(text); done(); });
    } else {
      fallbackCopy(text);
      done();
    }
  }

  function bindDrawer() {
    byId("drawer-close").addEventListener("click", closeEvidence);
    byId("evidence-overlay").addEventListener("click", closeEvidence);
    byId("drawer-copy").addEventListener("click", copyCurrentCitation);
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && !byId("evidence-drawer").classList.contains("hidden")) {
        closeEvidence();
      }
    });
  }

  /* ============ capability render ============ */
  function renderQA(data) {
    var box = byId("qa-result");
    box.textContent = "";
    if (!data) return;
    box.appendChild(el("div", "answer-text", data.answer || "无答案"));
    var cits = data.citations || [];
    if (!cits.length) {
      box.appendChild(el("p", "hint", "未找到明确依据"));
      return;
    }
    var ul = el("ul", "citation-list");
    cits.forEach(function (c) {
      var li = el("li");
      li.appendChild(citeBtn(c));
      ul.appendChild(li);
    });
    box.appendChild(ul);
  }

  var CARD_FIELDS = [
    ["research_question", "研究问题"],
    ["method", "方法"],
    ["data", "数据"],
    ["main_findings", "主要结论"],
    ["limitations", "局限"]
  ];

  function renderCard(data) {
    var box = byId("card-result");
    box.textContent = "";
    if (!data) return;
    var grid = el("div", "card-grid");
    CARD_FIELDS.forEach(function (pair) {
      var key = pair[0];
      var label = pair[1];
      var field = el("div", "card-field");
      field.appendChild(el("h3", null, label));
      field.appendChild(el("p", null, data[key] || "原文未明确说明"));
      var evs = (data.evidence && data.evidence[key]) || [];
      if (evs.length) {
        var ev = el("div", "ev");
        evs.forEach(function (e) { ev.appendChild(citeBtn(e)); });
        field.appendChild(ev);
      }
      grid.appendChild(field);
    });
    box.appendChild(grid);
  }

  function renderCompare(data) {
    var box = byId("compare-result");
    box.textContent = "";
    if (!data) return;
    var scroll = el("div", "table-scroll");
    var table = el("table", "compare");
    var thead = el("thead");
    var hr = el("tr");
    hr.appendChild(el("th", null, "维度"));
    (data.papers || []).forEach(function (pid) {
      hr.appendChild(el("th", null, (pid || "").toUpperCase()));
    });
    thead.appendChild(hr);
    table.appendChild(thead);

    var tbody = el("tbody");
    (data.dimensions || []).forEach(function (dim, di) {
      var tr = el("tr");
      tr.appendChild(el("th", null, dim));
      (data.papers || []).forEach(function (pid, pi) {
        var td = el("td");
        var cell = (data.cells && data.cells[di] && data.cells[di][pi]) || {};
        td.appendChild(el("span", "cell-text", cell.text || "未找到依据"));
        if (cell.source) {
          var wrap = el("span", "cell-src-wrap");
          wrap.appendChild(citeBtn(cell.source));
          td.appendChild(wrap);
        }
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    scroll.appendChild(table);
    box.appendChild(scroll);
  }

  function renderMetadata(data) {
    var box = byId("meta-result");
    box.textContent = "";
    if (!data) return;
    var items = Array.isArray(data) ? data : (data.items || []);
    var ul = el("ul", "meta-list");
    items.forEach(function (m) {
      var li = el("li");
      li.appendChild(el("div", "meta-title", m.title || m.paper_id));
      var rows = [
        "作者：" + ((m.authors || []).join(", ") || "-"),
        "年份：" + (m.year || "-"),
        "出版物：" + (m.venue || "-"),
        "arXiv：" + (m.arxiv_id || "-"),
        "PDF：" + (m.pdf_path || "-")
      ];
      rows.forEach(function (r) { li.appendChild(el("div", "meta-row", r)); });
      ul.appendChild(li);
    });
    box.appendChild(ul);
  }

  /* ============ envelope handling ============ */
  function handleEnvelope(res, renderFn, resultId) {
    if (!res) { showError("空响应"); return; }
    setTrace(res.trace_id);
    if (res.ok) {
      clearError();
      buildEvidenceIndex(res.data, res.retrieval_hits || []);
      renderFn(res.data);
    } else {
      var err = res.error || {};
      showError((err.code ? err.code + "：" : "") + (err.message || "处理失败"));
      var box = byId(resultId);
      if (box) box.textContent = "";
    }
  }

  /* ============ events ============ */
  function bindTabs() {
    var tabs = byId("tabs");
    tabs.addEventListener("click", function (ev) {
      var btn = ev.target.closest(".tab");
      if (!btn) return;
      var tab = btn.getAttribute("data-tab");
      state.tab = tab;
      document.querySelectorAll(".tab").forEach(function (t) {
        t.classList.toggle("active", t === btn);
      });
      document.querySelectorAll(".panel").forEach(function (p) {
        p.classList.toggle("active", p.id === "panel-" + tab);
      });
    });
  }

  function withBusy(buttonId, task) {
    var btn = byId(buttonId);
    var original = btn.textContent;
    btn.disabled = true;
    btn.textContent = "处理中…";
    return task().finally(function () {
      btn.disabled = false;
      btn.textContent = original;
    });
  }

  function bindActions() {
    byId("qa-submit").addEventListener("click", function () {
      clearError();
      var query = byId("qa-query").value.trim();
      if (!query) { showError("问题不能为空"); return; }
      var paperIds = selectedValues("qa-papers");
      withBusy("qa-submit", function () {
        var task;
        if (state.mock) task = Promise.resolve(window.MOCK.qa);
        else task = api.post("/api/qa", { query: query, paper_ids: paperIds });
        return task.then(function (res) { handleEnvelope(res, renderQA, "qa-result"); })
          .catch(function (e) { showError("请求失败：" + e.message); });
      });
    });

    byId("card-submit").addEventListener("click", function () {
      clearError();
      var paperId = byId("card-paper").value;
      if (!paperId) { showError("请选择论文"); return; }
      withBusy("card-submit", function () {
        var task;
        if (state.mock) task = Promise.resolve(window.MOCK.card);
        else task = api.post("/api/card", { paper_id: paperId });
        return task.then(function (res) { handleEnvelope(res, renderCard, "card-result"); })
          .catch(function (e) { showError("请求失败：" + e.message); });
      });
    });

    byId("compare-submit").addEventListener("click", function () {
      clearError();
      var ids = selectedValues("compare-papers");
      if (ids.length < 2 || ids.length > 5) { showError("请选择 2–5 篇论文"); return; }
      withBusy("compare-submit", function () {
        var task;
        if (state.mock) task = Promise.resolve(window.MOCK.compare);
        else task = api.post("/api/compare", { paper_ids: ids });
        return task.then(function (res) { handleEnvelope(res, renderCompare, "compare-result"); })
          .catch(function (e) { showError("请求失败：" + e.message); });
      });
    });

    byId("meta-submit").addEventListener("click", function () {
      clearError();
      var pid = byId("meta-paper").value;
      withBusy("meta-submit", function () {
        var task;
        if (state.mock) task = Promise.resolve(window.MOCK.metadata);
        else task = api.get("/api/metadata" + (pid ? "?paper_id=" + encodeURIComponent(pid) : ""));
        return task.then(function (res) { handleEnvelope(res, renderMetadata, "meta-result"); })
          .catch(function (e) { showError("请求失败：" + e.message); });
      });
    });

    byId("mock-toggle").addEventListener("change", function (ev) {
      if (ev.target.checked) {
        enableMock();
      } else {
        state.mock = false;
        setMode("offline");
        loadFromBackend();
      }
    });
  }

  /* ============ mock ============ */
  function applyPapers(papers) {
    state.papers = papers || [];
    renderPaperList(state.papers);
    populateSelectors(state.papers);
  }

  function enableMock() {
    state.mock = true;
    setMode("mock");
    applyHealth(window.MOCK.health);
    applyPapers(window.MOCK.papers);
  }

  /* ============ init ============ */
  function loadFromBackend() {
    return api.get("/api/health")
      .then(function (h) {
        if (h && h.ok) applyHealth(h.data);
        else setDashboardUnavailable();
        return api.get("/api/papers");
      })
      .then(function (p) {
        if (p && p.ok) {
          state.mock = false;
          applyPapers(p.data);
        } else {
          throw new Error("论文列表获取失败");
        }
      })
      .catch(function () {
        setDashboardUnavailable();
        enableMock();
        showError("后端不可达，已切换到 mock 演示数据");
      });
  }

  function init() {
    bindTabs();
    bindActions();
    bindDrawer();
    var params = new URLSearchParams(window.location.search);
    if (params.get("mock") === "1") {
      byId("mock-toggle").checked = true;
      enableMock();
    } else {
      loadFromBackend();
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();