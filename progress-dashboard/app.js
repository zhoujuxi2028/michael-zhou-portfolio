(function () {
  "use strict";

  const fatal = document.getElementById("fatalError");
  function fail(message) {
    if (fatal) {
      fatal.hidden = false;
      fatal.textContent = message;
    }
  }

  const data = window.__PROGRESS_DATA__;
  if (!data) {
    fail("未找到快照数据（data.js）。请先运行 python3 progress-dashboard/scripts/generate_data.py 生成数据。");
    return;
  }

  const TOTAL = data.totals.requirements;
  const projectsByPrefix = new Map(data.facets.projects.map((p) => [p.prefix, p]));
  const state = {
    q: "",
    project: "",
    status: "",
    type: "",
    priority: "",
    from: "",
    to: "",
  };
  const reduceMotion =
    window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function $(id) {
    return document.getElementById(id);
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function safeScroll(node) {
    node.scrollIntoView({
      behavior: reduceMotion ? "auto" : "smooth",
      block: "start",
    });
  }

  /* ---------- Header & source strip ---------- */

  $("metaGenerated").textContent = data.generatedAt;
  $("metaTotal").textContent = TOTAL + " 条";
  $("metaSources").textContent = data.sources.length + " 组";

  const strip = $("sourceStrip");
  data.sources.forEach((source) => {
    const chip = el("a", "source-chip");
    chip.href = "#source-" + source.id;
    chip.title = source.asOf;
    chip.append(el("span", "", source.name));
    strip.append(chip);
  });

  /* ---------- KPI grid ---------- */

  const t = data.totals;
  const coveredPrefixes = new Set();
  data.projects.forEach((p) =>
    p.prefixes.forEach((x) => coveredPrefixes.add(x.prefix))
  );
  const otherPrefixes = data.facets.projects.filter(
    (p) => !coveredPrefixes.has(p.prefix)
  );

  const plainOk = t.statusCounts["✅"] || 0;
  const verifiedOk = t.statusCounts["✅ Verified"] || 0;
  const stage5Ok = Object.keys(t.statusCounts)
    .filter((k) => k.indexOf("Stage 5") !== -1)
    .reduce((sum, k) => sum + t.statusCounts[k], 0);
  const statusCovered = Object.values(t.statusCounts).reduce((a, b) => a + b, 0);

  const kpis = [
    {
      label: "需求条目 · 去重合并",
      value: String(t.requirements),
      note: "台账 " + t.registerClosed + " 条 + 索引独有 " + t.indexOnly + " 条",
    },
    {
      label: "已关闭 · 台账章节",
      value: String(t.registerClosed),
      note:
        "活跃 " + t.active + " · 延期 " + t.deferred + " · 废弃 " + t.dropped + "（台账原文）",
    },
    {
      label: "项目 / 前缀",
      value: String(t.prefixCount),
      note:
        t.subprojects +
        " 个子项目卡片 + " +
        otherPrefixes.length +
        " 个其他前缀（" +
        otherPrefixes.map((p) => p.prefix).join("、") +
        "）",
    },
    {
      label: "关闭日期覆盖",
      value: t.dated + " / " + t.registerClosed,
      note: "台账内 " + t.missingDate + " 条日期为 “—”，未补齐",
    },
    {
      label: "索引逐条状态",
      value: statusCovered + " / " + TOTAL,
      note:
        "照录索引原文：✅ " +
        plainOk +
        " · Verified " +
        verifiedOk +
        " · Stage 5 PR " +
        stage5Ok +
        " 条",
    },
  ];

  const kpiGrid = $("kpiGrid");
  kpis.forEach((kpi) => {
    const card = el("article", "kpi-card");
    card.append(
      el("p", "kpi-label", kpi.label),
      el("p", "kpi-value", kpi.value),
      el("p", "kpi-note", kpi.note)
    );
    kpiGrid.append(card);
  });

  const flagLine = $("flagLine");
  if (data.discrepancies.length) {
    flagLine.hidden = false;
    flagLine.append(
      el("span", "flag-tag", "口径差异"),
      el(
        "span",
        "",
        "已标注 " + data.discrepancies.length + " 条口径差异与说明，未推断或补写状态。"
      )
    );
    const link = el("a", "", "查看口径差异 ↓");
    link.href = "#notes";
    flagLine.append(link);
  }

  /* ---------- Filters ---------- */

  const controls = {
    q: $("fKeyword"),
    project: $("fProject"),
    status: $("fStatus"),
    type: $("fType"),
    priority: $("fPriority"),
    from: $("fFrom"),
    to: $("fTo"),
  };

  function fillSelect(select, placeholder, items) {
    select.replaceChildren();
    const all = el("option", "", placeholder);
    all.value = "";
    select.append(all);
    items.forEach((item) => {
      const option = el("option", "", item.label);
      option.value = item.value;
      select.append(option);
    });
  }

  fillSelect(
    controls.project,
    "全部项目（" + TOTAL + "）",
    data.facets.projects.map((p) => ({
      value: p.prefix,
      label: p.prefix + " · " + p.label + "（" + p.count + "）",
    }))
  );
  fillSelect(
    controls.status,
    "全部状态（" + TOTAL + "）",
    data.facets.statuses.map((s) => ({
      value: s.value,
      label: s.value + "（" + s.count + "）",
    }))
  );
  fillSelect(
    controls.type,
    "全部类型（" + TOTAL + "）",
    data.facets.types.map((s) => ({
      value: s.value,
      label: s.value + "（" + s.count + "）",
    }))
  );
  fillSelect(
    controls.priority,
    "全部优先级（" + TOTAL + "）",
    data.facets.priorities.map((s) => ({
      value: s.value,
      label: s.value + "（" + s.count + "）",
    }))
  );

  const dateHint = $("dateHint");
  const defaultDateHint =
    "日期筛选仅对有日期的 " +
    t.dated +
    " 条生效；" +
    t.missingDate +
    " 条关闭日期为 “—” 的条目不参与日期匹配。";
  const activeDateHint =
    "日期筛选生效中：仅匹配有日期的 " +
    t.dated +
    " 条；" +
    t.missingDate +
    " 条关闭日期为 “—” 的条目已排除。";
  dateHint.textContent = defaultDateHint;

  function matches(item) {
    if (state.project && item.prefix !== state.project) return false;
    if (state.status && item.status !== state.status) return false;
    if (state.type && item.type !== state.type) return false;
    if (state.priority && item.priority !== state.priority) return false;
    if (state.q.trim()) {
      const q = state.q.trim().toLowerCase();
      const hay = [
        item.id,
        item.title,
        item.pr,
        item.oldId || "",
        item.prefix,
      ]
        .join(" ")
        .toLowerCase();
      if (hay.indexOf(q) === -1) return false;
    }
    if (state.from || state.to) {
      if (!item.closeDate) return false;
      if (state.from && item.closeDate < state.from) return false;
      if (state.to && item.closeDate > state.to) return false;
    }
    return true;
  }

  /* ---------- Requirement table ---------- */

  const reqBody = $("reqBody");
  const reqTable = $("reqTable");
  const emptyState = $("emptyState");
  const resultCount = $("resultCount");

  function priorityClass(value) {
    if (value === "P1") return "pri-p1";
    if (value === "P2") return "pri-p2";
    if (value === "P3") return "pri-p3";
    return "pri-none";
  }

  function makeCell(label, className, builder) {
    const td = document.createElement("td");
    if (className) td.className = className;
    td.dataset.label = label;
    const body = el("div", "cell-body");
    builder(body);
    td.append(body);
    return td;
  }

  function buildRow(item) {
    const tr = document.createElement("tr");

    tr.append(
      makeCell("编号", "cell-id", (body) => {
        body.append(el("code", "req-id", item.id));
        if (item.oldId) {
          body.append(el("span", "old-id", "旧编号 " + item.oldId));
        }
        const multi = item.sources.length > 1;
        const badge = el(
          "span",
          "src-badge" + (multi ? "" : " index-only"),
          multi ? "台账 + 索引" : "仅索引"
        );
        badge.title = "来源：" + item.sources.join(" + ");
        body.append(badge);
      })
    );

    tr.append(
      makeCell("标题摘要", "cell-title", (body) => {
        body.append(el("span", "", item.title));
      })
    );

    tr.append(
      makeCell("项目", "cell-project", (body) => {
        const meta = projectsByPrefix.get(item.prefix);
        body.append(el("span", "prefix-code", item.prefix));
        body.append(
          el("span", "project-name", meta ? meta.label : item.scope)
        );
      })
    );

    tr.append(
      makeCell("类型", "cell-type", (body) => {
        body.append(el("span", "pill", item.type));
      })
    );

    tr.append(
      makeCell("优先级", "cell-priority", (body) => {
        body.append(
          el("span", "pill " + priorityClass(item.priority), item.priority)
        );
      })
    );

    tr.append(
      makeCell("状态", "cell-status", (body) => {
        body.append(el("span", "", item.status));
      })
    );

    tr.append(
      makeCell("关闭日期", "cell-date", (body) => {
        const missing = !item.closeDate;
        body.append(
          el(
            "span",
            missing ? "missing" : "",
            missing ? item.closeDateRaw : item.closeDate
          )
        );
      })
    );

    tr.append(
      makeCell("关联 PR / Commit", "cell-pr", (body) => {
        const missing = item.pr === "—";
        body.append(el("span", missing ? "missing" : "", item.pr));
      })
    );

    return tr;
  }

  function render() {
    const shown = data.requirements.filter(matches);
    const fragment = document.createDocumentFragment();
    shown.forEach((item) => fragment.append(buildRow(item)));
    reqBody.replaceChildren(fragment);

    resultCount.textContent = "显示 " + shown.length + " / " + TOTAL + " 条";

    const dateActive = Boolean(state.from || state.to);
    dateHint.classList.toggle("active", dateActive);
    dateHint.textContent = dateActive ? activeDateHint : defaultDateHint;

    const empty = shown.length === 0;
    emptyState.hidden = !empty;
    reqTable.hidden = empty;
  }

  const form = $("filterForm");
  form.addEventListener("submit", (event) => event.preventDefault());

  controls.q.addEventListener("input", () => {
    state.q = controls.q.value;
    render();
  });

  ["project", "status", "type", "priority", "from", "to"].forEach((key) => {
    controls[key].addEventListener("change", () => {
      state[key] = controls[key].value;
      render();
    });
  });

  function resetAll() {
    Object.keys(state).forEach((key) => {
      state[key] = "";
    });
    Object.keys(controls).forEach((key) => {
      controls[key].value = "";
    });
    render();
  }

  $("resetFilters").addEventListener("click", resetAll);
  $("emptyReset").addEventListener("click", () => {
    resetAll();
    controls.q.focus();
  });

  /* ---------- Projects ---------- */

  const projectGrid = $("projectGrid");
  data.projects.forEach((project) => {
    const card = el("article", "project-card");
    card.append(el("h3", "", project.name));
    card.append(el("p", "project-summary", project.summary));
    if (project.note) {
      card.append(el("p", "project-note", project.note));
    }
    const actions = el("div", "project-actions");
    project.prefixes.forEach((info) => {
      const btn = el("button", "prefix-btn");
      btn.type = "button";
      btn.append(
        el("span", "", info.prefix),
        el("span", "count", info.count + " 条需求 →")
      );
      btn.setAttribute(
        "aria-label",
        "按前缀 " + info.prefix + " 筛选需求（" + info.count + " 条）"
      );
      btn.addEventListener("click", () => {
        state.project = info.prefix;
        controls.project.value = info.prefix;
        render();
        safeScroll($("requirements"));
      });
      actions.append(btn);
    });
    card.append(actions);
    projectGrid.append(card);
  });

  const projectFootnote = $("projectFootnote");
  const othersText = otherPrefixes
    .map((p) => p.prefix + " · " + p.label + "（" + p.count + " 条）")
    .join("、");
  projectFootnote.textContent =
    "另有 " +
    (othersText || "无") +
    " 不在 MODULE-MAPS 子项目表中；可在「需求台账」按项目筛选查看。子项目摘要均照录模块地图原文。";

  /* ---------- Roadmap & learning ---------- */

  const roadmap = data.roadmap;
  const roadmapPanel = $("roadmap");

  function buildMiniTable(tableData) {
    const wrap = el("div", "versions-wrap");
    const table = el("table", "mini-table");
    const thead = document.createElement("thead");
    const headRow = document.createElement("tr");
    tableData.columns.forEach((column) => {
      headRow.append(el("th", "", column));
    });
    thead.append(headRow);
    table.append(thead);

    const tbody = document.createElement("tbody");
    tableData.rows.forEach((row) => {
      const tr = document.createElement("tr");
      row.forEach((cell) => {
        tr.append(el("td", "", cell));
      });
      tbody.append(tr);
    });
    table.append(tbody);
    wrap.append(table);
    return wrap;
  }

  const roadmapHead = el("div", "panel-head");
  roadmapHead.append(el("h3", "panel-title", roadmap.title));
  roadmapHead.append(el("p", "panel-meta", "来源：" + roadmap.source));
  roadmapPanel.append(roadmapHead);
  roadmapPanel.append(el("p", "roadmap-intro", roadmap.intro));
  roadmapPanel.append(buildMiniTable(roadmap.versions));

  const batches = el("details", "batches");
  batches.append(
    el(
      "summary",
      "",
      "V1.0 实施顺序（" + roadmap.batches.rows.length + " 个批次，展开查看）"
    )
  );
  batches.append(buildMiniTable(roadmap.batches));
  roadmapPanel.append(batches);

  if (roadmap.conclusions.length) {
    const list = el("div", "conclusions");
    roadmap.conclusions.forEach((conclusion) => {
      const article = el("article", "conclusion");
      const meta = el("div", "conclusion-meta");
      meta.append(
        el("span", "concl-version", conclusion.version + " 实施结论"),
        el("span", "concl-date", conclusion.meta)
      );
      article.append(meta, el("p", "conclusion-text", conclusion.text));
      list.append(article);
    });
    roadmapPanel.append(list);
  }

  const cisp = data.learning.cisp;
  const cispRoot = $("cisp");
  const cispHead = el("div", "panel-head");
  cispHead.append(el("h3", "panel-title", cisp.title));
  cispHead.append(
    el("p", "panel-meta", "来源：" + cisp.source + " · 截至 " + cisp.asOf)
  );
  cispRoot.append(cispHead);
  cispRoot.append(el("p", "roadmap-intro", cisp.intro));
  cisp.excerpts.forEach((excerpt) => {
    if (!excerpt.text) return;
    const box = el("div", "excerpt");
    box.append(el("p", "excerpt-label", excerpt.label));
    box.append(el("p", "", excerpt.text));
    cispRoot.append(box);
  });
  const dailyLine = el("p", "snapshot-line");
  dailyLine.append(
    el("strong", "", "每日离线自测："),
    document.createTextNode(cisp.daily.text)
  );
  cispRoot.append(dailyLine);

  const copilot = data.learning.copilot;
  const copilotRoot = $("copilot");
  const copilotHead = el("div", "panel-head");
  copilotHead.append(el("h3", "panel-title", copilot.title));
  copilotHead.append(
    el("p", "panel-meta", "来源：" + copilot.source + " · 最后更新 " + copilot.asOf)
  );
  copilotRoot.append(copilotHead);

  const copilotTable = el("table", "copilot-table");
  const copilotThead = document.createElement("thead");
  const copilotHeadRow = document.createElement("tr");
  ["Phase", "模块", "状态"].forEach((label) => {
    copilotHeadRow.append(el("th", "", label));
  });
  copilotThead.append(copilotHeadRow);
  copilotTable.append(copilotThead);
  const copilotBody = document.createElement("tbody");
  copilot.rows.forEach((row) => {
    const tr = document.createElement("tr");
    tr.append(
      el("td", "", row.phase),
      el("td", "", row.module),
      el("td", "", row.status)
    );
    copilotBody.append(tr);
  });
  copilotTable.append(copilotBody);
  const copilotWrap = el("div", "table-scroll");
  copilotWrap.append(copilotTable);
  copilotRoot.append(copilotWrap);
  copilotRoot.append(
    el(
      "p",
      "snapshot-line",
      "本表照录 docs/README.md 的「当前进度」；与需求索引记录不一致之处已列入下方「口径差异与来源说明」。"
    )
  );

  /* ---------- Discrepancies & sources ---------- */

  const notesGrid = $("notesGrid");
  data.discrepancies.forEach((item) => {
    const card = el("article", "note-card");
    const head = el("div", "note-head");
    head.append(el("span", "note-tag", item.tag));
    head.append(el("h3", "note-title", item.title));
    card.append(head);
    card.append(el("p", "note-detail", item.detail));
    card.append(
      el("p", "note-sources", "来源：" + item.sources.join(" · "))
    );
    notesGrid.append(card);
  });

  $("generatedNote").textContent =
    "快照生成日期 " +
    data.generatedAt +
    "；重新生成：python3 progress-dashboard/scripts/generate_data.py";

  const sourceList = $("sourceList");
  data.sources.forEach((source) => {
    const li = el("li", "source-item");
    li.id = "source-" + source.id;
    const left = el("div");
    left.append(el("h3", "", source.name));
    left.append(el("p", "source-asof", source.asOf));
    const body = el("div", "source-body");
    body.append(el("code", "source-path", source.path));
    body.append(el("p", "source-note", source.note));
    li.append(left, body);
    sourceList.append(li);
  });

  render();
})();
