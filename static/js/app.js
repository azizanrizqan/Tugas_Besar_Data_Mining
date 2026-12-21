(function () {
  "use strict";

  // ================= TOAST =================
  const toastEl = document.getElementById("toast");
  let toastTimer = null;

  function showToast(message) {
    if (!toastEl) return;
    toastEl.textContent = message;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      toastEl.classList.remove("show");
    }, 2400);
  }

  // ================= LOADING OVERLAY =================
  const loadingOverlay = document.getElementById("loading-overlay");
  const loadingText = document.getElementById("loading-text");

  function showLoading(message) {
    if (!loadingOverlay) return;
    if (loadingText && message) loadingText.textContent = message;
    loadingOverlay.classList.add("show");
  }

  document.querySelectorAll("form[data-loading]").forEach(function (form) {
    form.addEventListener("submit", function () {
      showLoading(form.dataset.loading || "Sebentar ya, sedang memuat...");
    });
  });

  // Sembunyikan overlay jika pengguna kembali lewat bfcache
  window.addEventListener("pageshow", function () {
    if (loadingOverlay) loadingOverlay.classList.remove("show");
  });

  // ================= FILTER DRAWER =================
  const drawer = document.getElementById("filter-drawer");
  const drawerBackdrop = document.getElementById("drawer-backdrop");
  const filterToggle = document.getElementById("filter-toggle");
  const filterClose = document.getElementById("filter-close");

  function setDrawerOpen(isOpen) {
    if (!drawer || !drawerBackdrop) return;
    drawer.classList.toggle("open", isOpen);
    drawerBackdrop.classList.toggle("open", isOpen);
    drawer.setAttribute("aria-hidden", isOpen ? "false" : "true");
    if (filterToggle) {
      filterToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
    }
    document.body.style.overflow = isOpen ? "hidden" : "";
  }

  if (filterToggle) {
    filterToggle.addEventListener("click", function () {
      setDrawerOpen(!drawer.classList.contains("open"));
    });
  }
  if (filterClose) {
    filterClose.addEventListener("click", function () {
      setDrawerOpen(false);
    });
  }
  if (drawerBackdrop) {
    drawerBackdrop.addEventListener("click", function () {
      setDrawerOpen(false);
    });
  }
  document.querySelectorAll("[data-open-drawer]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      setDrawerOpen(true);
    });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && drawer && drawer.classList.contains("open")) {
      setDrawerOpen(false);
    }
  });

  // ================= TABS =================
  const tabButtons = document.querySelectorAll(".tab-btn");
  const tabPanes = document.querySelectorAll(".tab-pane");
  const tabInputs = document.querySelectorAll(".js-tab-input");

  function activateTab(tabName) {
    tabButtons.forEach(function (btn) {
      const active = btn.dataset.tab === tabName;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    tabPanes.forEach(function (pane) {
      pane.classList.toggle("active", pane.id === "pane-" + tabName);
    });
    tabInputs.forEach(function (inp) {
      inp.value = tabName;
    });
    if (window.history && window.history.replaceState) {
      const url = new URL(window.location.href);
      url.searchParams.set("tab", tabName);
      window.history.replaceState(null, "", url.toString());
    }
  }

  tabButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      activateTab(btn.dataset.tab);
    });
  });

  // ================= BAR CHARTS =================
  document.querySelectorAll(".bar-fill[data-width]").forEach(function (el) {
    const width = parseFloat(el.dataset.width);
    if (!Number.isNaN(width)) {
      requestAnimationFrame(function () {
        el.style.width = Math.max(0, Math.min(100, width)) + "%";
      });
    }
  });

  // ================= SLIDER OUTPUTS =================
  document.querySelectorAll("input[type='range'][data-output]").forEach(function (slider) {
    const out = document.getElementById(slider.dataset.output);
    const decimals = parseInt(slider.dataset.decimals || "2", 10);
    if (!out) return;
    slider.addEventListener("input", function () {
      out.textContent = parseFloat(slider.value).toFixed(decimals);
    });
  });

  // ================= ALERT DISMISS =================
  document.querySelectorAll("[data-dismiss-alert]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const alert = btn.closest(".alert");
      if (alert) alert.remove();
    });
  });

  // ================= COPY TO CLIPBOARD =================
  document.querySelectorAll("[data-copy-target]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const target = document.getElementById(btn.dataset.copyTarget);
      if (!target) return;
      const text = "value" in target ? target.value : target.textContent;
      if (!text) return;

      const label = btn.dataset.copyLabel || "Disalin ke clipboard!";
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () {
          showToast(label);
        }).catch(function () {
          fallbackCopy(text, label);
        });
      } else {
        fallbackCopy(text, label);
      }
    });
  });

  function fallbackCopy(text, label) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      showToast(label);
    } catch (e) {
      showToast("Gagal menyalin teks.");
    }
    document.body.removeChild(ta);
  }

  // ================= FILTERABLE SELECT PICKER =================
  document.querySelectorAll("input[data-filter-select]").forEach(function (input) {
    const select = document.getElementById(input.dataset.filterSelect);
    if (!select) return;

    const allOptions = Array.from(select.options).map(function (opt) {
      return { value: opt.value, text: opt.text, selected: opt.selected };
    });

    input.addEventListener("input", function () {
      const q = input.value.trim().toLowerCase();
      const currentVal = select.value;
      select.innerHTML = "";
      let matched = 0;

      allOptions.forEach(function (item) {
        if (!q || item.text.toLowerCase().includes(q) || item.value.toLowerCase().includes(q)) {
          const opt = document.createElement("option");
          opt.value = item.value;
          opt.textContent = item.text;
          if (item.value === currentVal) opt.selected = true;
          select.appendChild(opt);
          matched += 1;
        }
      });

      if (matched === 0) {
        const empty = document.createElement("option");
        empty.value = currentVal;
        empty.textContent = "(Tidak ada dokumen cocok)";
        empty.disabled = true;
        select.appendChild(empty);
      }
    });
  });

  // ================= LIVE TABLE FILTERING =================
  document.querySelectorAll("input[data-filter-table]").forEach(function (input) {
    const table = document.getElementById(input.dataset.filterTable);
    if (!table || !table.tBodies.length) return;
    const tbody = table.tBodies[0];
    const countEl = input.dataset.countTarget
      ? document.getElementById(input.dataset.countTarget)
      : null;

    function updateFilter() {
      const q = input.value.trim().toLowerCase();
      const rows = Array.from(tbody.rows);
      let visible = 0;
      let dataRows = 0;

      rows.forEach(function (row) {
        if (row.dataset.emptyRow === "1") return;
        dataRows += 1;
        const match = !q || row.textContent.toLowerCase().includes(q);
        row.style.display = match ? "" : "none";
        if (match) visible += 1;
      });

      if (countEl) {
        countEl.textContent = q
          ? visible.toLocaleString("id-ID") + " dari " + dataRows.toLocaleString("id-ID")
          : dataRows.toLocaleString("id-ID") + " data";
      }
    }

    input.addEventListener("input", updateFilter);
    updateFilter();
  });

  // ================= TABLE SORTING =================
  document.querySelectorAll("table[data-sortable]").forEach(function (table) {
    if (!table.tHead || !table.tBodies.length) return;
    const tbody = table.tBodies[0];
    const headers = Array.from(table.tHead.rows[0].cells);

    headers.forEach(function (th, colIdx) {
      if (!th.classList.contains("sortable")) return;

      th.addEventListener("click", function () {
        const type = th.dataset.type || "text";
        const prevDir = th.dataset.dir;
        const nextDir = prevDir === "asc" ? "desc" : "asc";

        headers.forEach(function (h) {
          if (h !== th) delete h.dataset.dir;
        });
        th.dataset.dir = nextDir;

        const rows = Array.from(tbody.rows).filter(function (r) {
          return r.dataset.emptyRow !== "1";
        });

        rows.sort(function (a, b) {
          const cellA = a.cells[colIdx];
          const cellB = b.cells[colIdx];
          const rawA = (cellA && (cellA.dataset.sort ?? cellA.textContent) || "").trim();
          const rawB = (cellB && (cellB.dataset.sort ?? cellB.textContent) || "").trim();

          let cmp = 0;
          if (type === "num") {
            const numA = parseFloat(rawA.replace(/[^\d.-]/g, "")) || 0;
            const numB = parseFloat(rawB.replace(/[^\d.-]/g, "")) || 0;
            cmp = numA - numB;
          } else {
            cmp = rawA.localeCompare(rawB, "id", { sensitivity: "base" });
          }
          return nextDir === "asc" ? cmp : -cmp;
        });

        rows.forEach(function (r) {
          tbody.appendChild(r);
        });
      });
    });
  });

  // ================= QUERY SUGGESTION CHIPS =================
  const queryInput = document.getElementById("query");
  const queryForm = document.getElementById("bm25-form");
  document.querySelectorAll("[data-suggest-query]").forEach(function (chip) {
    chip.addEventListener("click", function () {
      if (!queryInput || !queryForm) return;
      queryInput.value = chip.dataset.suggestQuery;
      showLoading("Mencari dokumen...");
      queryForm.submit();
    });
  });

  // ================= SNIPPET HIGHLIGHT =================
  const snippetEl = document.getElementById("bm25-snippet");
  if (snippetEl && snippetEl.dataset.terms) {
    const rawTerms = snippetEl.dataset.terms
      .split(",")
      .map(function (t) { return t.trim(); })
      .filter(function (t) { return t.length >= 2; });
    if (rawTerms.length > 0) {
      const escaped = rawTerms.map(function (t) {
        return t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      });
      const re = new RegExp("\\b(" + escaped.join("|") + ")[a-z]*", "gi");
      const text = snippetEl.textContent;
      snippetEl.textContent = "";
      let lastIndex = 0;
      let match;
      while ((match = re.exec(text)) !== null) {
        if (match.index > lastIndex) {
          snippetEl.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
        }
        const mark = document.createElement("mark");
        mark.textContent = match[0];
        snippetEl.appendChild(mark);
        lastIndex = re.lastIndex;
      }
      if (lastIndex < text.length) {
        snippetEl.appendChild(document.createTextNode(text.slice(lastIndex)));
      }
    }
  }

  // ================= LIVE STEMMER TESTER (TAB 5) =================
  const stemForm = document.getElementById("stem-tester-form");
  const stemInput = document.getElementById("stem-tester-input");
  const stemResult = document.getElementById("stem-tester-result");

  if (stemForm && stemInput && stemResult) {
    stemForm.addEventListener("submit", function (e) {
      e.preventDefault();
      const text = stemInput.value.trim();
      if (!text) {
        stemResult.innerHTML = '<p class="muted">Ketik kata atau kalimat dulu ya.</p>';
        return;
      }

      stemResult.innerHTML = '<p class="muted">Memproses...</p>';
      fetch("/api/stem?text=" + encodeURIComponent(text))
        .then(function (resp) { return resp.json(); })
        .then(function (data) {
          if (!data.tokens || data.tokens.length === 0) {
            stemResult.innerHTML = '<p class="muted">Tidak ada kata yang bisa diproses.</p>';
            return;
          }

          const wrap = document.createElement("div");
          wrap.className = "table-wrap short";
          const table = document.createElement("table");
          table.innerHTML =
            "<thead><tr><th>Kata Asal</th><th>Kata Dasar</th><th>Status</th><th>Proses</th></tr></thead>";
          const tbody = document.createElement("tbody");

          data.tokens.forEach(function (item) {
            const tr = document.createElement("tr");

            const tdOrig = document.createElement("td");
            tdOrig.textContent = item.original;

            const tdStem = document.createElement("td");
            const code = document.createElement("code");
            code.textContent = item.is_stopword ? "—" : item.stemmed;
            tdStem.appendChild(code);

            const tdStatus = document.createElement("td");
            const badge = document.createElement("span");
            if (item.is_stopword) {
              badge.className = "badge badge-err";
              badge.textContent = "Dibuang";
            } else if (item.changed) {
              badge.className = "badge badge-ok";
              badge.textContent = "Berubah";
            } else {
              badge.className = "badge";
              badge.textContent = "Tetap";
            }
            tdStatus.appendChild(badge);

            const tdRules = document.createElement("td");
            tdRules.textContent = item.rules.join(" → ");

            tr.appendChild(tdOrig);
            tr.appendChild(tdStem);
            tr.appendChild(tdStatus);
            tr.appendChild(tdRules);
            tbody.appendChild(tr);
          });

          table.appendChild(tbody);
          wrap.appendChild(table);
          stemResult.innerHTML = "";
          stemResult.appendChild(wrap);
        })
        .catch(function () {
          stemResult.innerHTML = '<p class="muted">Gagal menghubungi server lokal.</p>';
        });
    });
  }
})();
