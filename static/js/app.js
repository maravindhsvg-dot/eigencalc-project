/**
 * Eigenvalue and Eigenvector Calculator — Frontend Controller
 */

(() => {
  "use strict";

  const MIN_SIZE = 2;
  const MAX_SIZE = 20;
  const TEAM_STORAGE_KEY = "eigen_calc_team_names_v1";
  const DEFAULT_TEAM_NAMES = [
    "Team Member 1",
    "Team Member 2",
    "Team Member 3",
    "Team Member 4",
  ];

  // Curated example matrices per size (cycles on repeated clicks)
  const EXAMPLES = {
    2: [
      {
        label: "2×2 Real Distinct Eigenvalues (λ = 5, 2)",
        matrix: [
          [4, 1],
          [2, 3],
        ],
      },
      {
        label: "2×2 Symmetric Matrix (λ = 5, 1)",
        matrix: [
          [3, 2],
          [2, 3],
        ],
      },
      {
        label: "2×2 Rotation Matrix (Complex λ = ±i)",
        matrix: [
          [0, -1],
          [1, 0],
        ],
      },
    ],
    3: [
      {
        label: "3×3 Integer Eigenvalues (λ = 6, 3, 2)",
        matrix: [
          [6, -1, 0],
          [0, 3, 2],
          [0, 0, 2],
        ],
      },
      {
        label: "3×3 Symmetric Matrix",
        matrix: [
          [4, 1, -1],
          [1, 3, 1],
          [-1, 1, 2],
        ],
      },
      {
        label: "3×3 Coupled System",
        matrix: [
          [2, 0, 1],
          [-1, 4, -1],
          [-1, 2, 0],
        ],
      },
    ],
    4: [
      {
        label: "4×4 Symmetric Tridiagonal Matrix",
        matrix: [
          [4, -1, 0, 0],
          [-1, 4, -1, 0],
          [0, -1, 4, -1],
          [0, 0, -1, 4],
        ],
      },
      {
        label: "4×4 Block-Coupled Matrix",
        matrix: [
          [5, 1, 0, 2],
          [1, 4, 1, 0],
          [0, 1, 3, 1],
          [2, 0, 1, 6],
        ],
      },
    ],
    5: [
      {
        label: "5×5 Symmetric Banded Matrix",
        matrix: [
          [5, 1, 0, 0, 0],
          [1, 4, 1, 0, 0],
          [0, 1, 3, 1, 0],
          [0, 0, 1, 4, 1],
          [0, 0, 0, 1, 5],
        ],
      },
      {
        label: "5×5 Upper-Coupled Matrix",
        matrix: [
          [6, 2, 0, 0, 1],
          [0, 4, 1, 0, 0],
          [0, 0, 3, 2, 0],
          [0, 0, 0, 2, 1],
          [1, 0, 0, 0, 5],
        ],
      },
    ],
  };

  let currentSize = 2;
  const exampleCycleIndex = {};

  // DOM Elements
  const navToggle = document.getElementById("navToggle");
  const navLinks = document.getElementById("navLinks");
  const sizeButtons = document.querySelectorAll(".size-btn");
  const customSizeInput = document.getElementById("customSizeInput");
  const applySizeBtn = document.getElementById("applySizeBtn");
  const matrixDimensionBadge = document.getElementById("matrixDimensionBadge");
  const exampleHintBadge = document.getElementById("exampleHintBadge");
  const matrixGrid = document.getElementById("matrixGrid");

  const errorAlert = document.getElementById("errorAlert");
  const errorMessage = document.getElementById("errorMessage");
  const dismissErrorBtn = document.getElementById("dismissErrorBtn");

  const calculateBtn = document.getElementById("calculateBtn");
  const calcSpinner = document.getElementById("calcSpinner");
  const calcBtnText = document.getElementById("calcBtnText");
  const exampleBtn = document.getElementById("exampleBtn");
  const clearBtn = document.getElementById("clearBtn");

  const resultsSection = document.getElementById("resultsSection");
  const metricsGrid = document.getElementById("metricsGrid");
  const charEqDisplay = document.getElementById("charEqDisplay");
  const copyCharEqBtn = document.getElementById("copyCharEqBtn");
  const eigenCountBadge = document.getElementById("eigenCountBadge");
  const eigenPairsGrid = document.getElementById("eigenPairsGrid");
  const stepsContainer = document.getElementById("stepsContainer");

  const teamCards = document.querySelectorAll(".team-card");
  const teamSaveStatus = document.getElementById("teamSaveStatus");
  const resetTeamBtn = document.getElementById("resetTeamBtn");

  /* ------------------------------------------------------------------------
     Utility Helpers
     ------------------------------------------------------------------------ */

  function showError(message, invalidCells = []) {
    clearCellHighlights();
    errorMessage.textContent = message;
    errorAlert.classList.remove("hidden");

    if (Array.isArray(invalidCells) && invalidCells.length > 0) {
      invalidCells.forEach(({ row, col }) => {
        const input = matrixGrid.querySelector(
          `.matrix-cell[data-row="${row}"][data-col="${col}"]`
        );
        if (input) {
          input.classList.add("invalid");
        }
      });
      const first = invalidCells[0];
      const firstInput = matrixGrid.querySelector(
        `.matrix-cell[data-row="${first.row}"][data-col="${first.col}"]`
      );
      if (firstInput) {
        firstInput.focus();
      }
    }
  }

  function hideError() {
    errorAlert.classList.add("hidden");
    errorMessage.textContent = "";
    clearCellHighlights();
  }

  function clearCellHighlights() {
    matrixGrid.querySelectorAll(".matrix-cell.invalid").forEach((el) => {
      el.classList.remove("invalid");
    });
  }

  function setLoading(isLoading) {
    calculateBtn.disabled = isLoading;
    calcSpinner.classList.toggle("hidden", !isLoading);
    calcBtnText.textContent = isLoading
      ? "Calculating..."
      : "Calculate Eigenvalues and Eigenvectors";
  }

  function buildDynamicExample(n) {
    // Generate a well-conditioned symmetric banded matrix for n >= 6
    const mat = [];
    for (let i = 0; i < n; i += 1) {
      const row = [];
      for (let j = 0; j < n; j += 1) {
        if (i === j) {
          row.push(n + 2 - Math.abs(i - Math.floor(n / 2)));
        } else if (Math.abs(i - j) === 1) {
          row.push(-1);
        } else {
          row.push(0);
        }
      }
      mat.push(row);
    }
    return {
      label: `${n}×${n} Symmetric Tridiagonal Matrix`,
      matrix: mat,
    };
  }

  function getMatrixValuesSnapshot() {
    const snapshot = {};
    matrixGrid.querySelectorAll(".matrix-cell").forEach((cell) => {
      snapshot[`${cell.dataset.row},${cell.dataset.col}`] = cell.value;
    });
    return snapshot;
  }

  /* ------------------------------------------------------------------------
     Matrix Grid Rendering & Interaction
     ------------------------------------------------------------------------ */

  function renderMatrixGrid(size, initialValues = null, preserveExisting = false) {
    const previous = preserveExisting ? getMatrixValuesSnapshot() : {};
    currentSize = size;

    customSizeInput.value = String(size);
    matrixDimensionBadge.textContent = `Active Matrix: ${size} × ${size}`;

    sizeButtons.forEach((btn) => {
      btn.classList.toggle("active", Number(btn.dataset.size) === size);
    });

    matrixGrid.innerHTML = "";
    matrixGrid.style.gridTemplateColumns = `repeat(${size}, auto)`;

    const isCompact = size >= 6;

    for (let r = 0; r < size; r += 1) {
      for (let c = 0; c < size; c += 1) {
        const input = document.createElement("input");
        input.type = "text";
        input.inputMode = "decimal";
        input.autocomplete = "off";
        input.className = isCompact ? "matrix-cell compact" : "matrix-cell";
        input.dataset.row = String(r);
        input.dataset.col = String(c);
        input.placeholder = `a${r + 1}${c + 1}`;
        input.setAttribute("aria-label", `Matrix row ${r + 1} column ${c + 1}`);

        if (initialValues && initialValues[r] && initialValues[r][c] !== undefined) {
          input.value = String(initialValues[r][c]);
        } else if (preserveExisting && previous[`${r},${c}`] !== undefined) {
          input.value = previous[`${r},${c}`];
        }

        input.addEventListener("input", () => {
          input.classList.remove("invalid");
          if (!errorAlert.classList.contains("hidden")) {
            hideError();
          }
        });

        input.addEventListener("keydown", (event) => handleCellKeydown(event, r, c));
        matrixGrid.appendChild(input);
      }
    }
  }

  function handleCellKeydown(event, row, col) {
    let targetRow = row;
    let targetCol = col;

    if (event.key === "ArrowUp") {
      targetRow = Math.max(0, row - 1);
    } else if (event.key === "ArrowDown") {
      targetRow = Math.min(currentSize - 1, row + 1);
    } else if (event.key === "ArrowLeft" && event.target.selectionStart === 0) {
      targetCol = Math.max(0, col - 1);
    } else if (
      event.key === "ArrowRight" &&
      event.target.selectionEnd === event.target.value.length
    ) {
      targetCol = Math.min(currentSize - 1, col + 1);
    } else if (event.key === "Enter") {
      event.preventDefault();
      calculateEigen();
      return;
    } else {
      return;
    }

    if (targetRow !== row || targetCol !== col) {
      event.preventDefault();
      const next = matrixGrid.querySelector(
        `.matrix-cell[data-row="${targetRow}"][data-col="${targetCol}"]`
      );
      if (next) {
        next.focus();
        next.select();
      }
    }
  }

  function applyMatrixSize(rawSize, preserve = true) {
    const parsed = Number.parseInt(String(rawSize).trim(), 10);
    if (!Number.isInteger(parsed) || parsed < MIN_SIZE || parsed > MAX_SIZE) {
      showError(
        `Please enter a whole matrix size between ${MIN_SIZE} and ${MAX_SIZE} (e.g., 2, 3, 4, 5, or 8).`
      );
      customSizeInput.focus();
      return;
    }

    hideError();
    renderMatrixGrid(parsed, null, preserve);
    exampleHintBadge.textContent = "Tip: Use arrow keys to move between cells";
  }

  function loadExampleMatrix() {
    hideError();
    const list = EXAMPLES[currentSize];
    let picked;
    if (list && list.length > 0) {
      const idx = exampleCycleIndex[currentSize] || 0;
      picked = list[idx % list.length];
      exampleCycleIndex[currentSize] = (idx + 1) % list.length;
    } else {
      picked = buildDynamicExample(currentSize);
    }

    renderMatrixGrid(currentSize, picked.matrix, false);
    exampleHintBadge.textContent = `Loaded: ${picked.label}`;
  }

  function clearMatrix() {
    hideError();
    matrixGrid.querySelectorAll(".matrix-cell").forEach((cell) => {
      cell.value = "";
    });
    resultsSection.classList.add("hidden");
    exampleHintBadge.textContent = "Matrix cleared — enter values or load an example";
    const firstCell = matrixGrid.querySelector('.matrix-cell[data-row="0"][data-col="0"]');
    if (firstCell) {
      firstCell.focus();
    }
  }

  /* ------------------------------------------------------------------------
     Validation & Backend API Call
     ------------------------------------------------------------------------ */

  function collectAndValidateMatrix() {
    const matrix = Array.from({ length: currentSize }, () =>
      new Array(currentSize).fill(0)
    );
    const invalidCells = [];
    let firstEmpty = null;
    let firstNonNumeric = null;

    matrixGrid.querySelectorAll(".matrix-cell").forEach((cell) => {
      const r = Number(cell.dataset.row);
      const c = Number(cell.dataset.col);
      const raw = cell.value.trim();

      if (raw === "") {
        invalidCells.push({ row: r, col: c, reason: "empty" });
        if (!firstEmpty) firstEmpty = { row: r, col: c };
        return;
      }

      const num = Number(raw);
      if (!Number.isFinite(num)) {
        invalidCells.push({ row: r, col: c, reason: "non-numeric" });
        if (!firstNonNumeric) firstNonNumeric = { row: r, col: c };
        return;
      }

      matrix[r][c] = num;
    });

    if (invalidCells.length > 0) {
      const count = invalidCells.length;
      if (firstNonNumeric) {
        return {
          matrix: null,
          invalidCells,
          error: `Please enter valid finite numbers in all cells (check row ${firstNonNumeric.row + 1}, column ${firstNonNumeric.col + 1}).`,
        };
      }
      return {
        matrix: null,
        invalidCells,
        error: `Please fill in all matrix entries (${count} empty cell${count > 1 ? "s" : ""}, starting at row ${firstEmpty.row + 1}, column ${firstEmpty.col + 1}). Click "Example Matrix" to auto-fill.`,
      };
    }

    return { matrix, invalidCells: [], error: null };
  }

  async function calculateEigen() {
    hideError();
    const { matrix, invalidCells, error } = collectAndValidateMatrix();
    if (error) {
      showError(error, invalidCells);
      return;
    }

    setLoading(true);
    try {
      const response = await fetch("/api/calculate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ matrix }),
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        showError(
          data.error || "Unable to compute eigenvalues for this matrix.",
          data.invalid_cells || []
        );
        return;
      }

      renderResults(data);
    } catch (_err) {
      showError(
        "Could not reach the Flask backend server. Please verify the server is running and try again."
      );
    } finally {
      setLoading(false);
    }
  }

  /* ------------------------------------------------------------------------
     Results Rendering
     ------------------------------------------------------------------------ */

  function createMetricCard(label, value, subtext = "") {
    const card = document.createElement("div");
    card.className = "metric-card";

    const lbl = document.createElement("span");
    lbl.className = "metric-label";
    lbl.textContent = label;

    const val = document.createElement("span");
    val.className = "metric-value";
    val.textContent = value;

    card.appendChild(lbl);
    card.appendChild(val);

    if (subtext) {
      const sub = document.createElement("span");
      sub.className = "metric-sub";
      sub.textContent = subtext;
      card.appendChild(sub);
    }
    return card;
  }

  function copyTextWithFeedback(button, text) {
    if (!navigator.clipboard) return;
    navigator.clipboard.writeText(text).then(() => {
      const original = button.textContent;
      button.textContent = "Copied!";
      setTimeout(() => {
        button.textContent = original;
      }, 1400);
    });
  }

  function renderResults(data) {
    const { size, properties, characteristic_equation: charEq, pairs, steps } = data;

    // 1. Summary Metrics
    metricsGrid.innerHTML = "";
    metricsGrid.appendChild(
      createMetricCard(
        "Trace tr(A)",
        properties.trace_formatted,
        "Sum of eigenvalues"
      )
    );
    metricsGrid.appendChild(
      createMetricCard(
        "Determinant det(A)",
        properties.determinant_formatted,
        "Product of eigenvalues"
      )
    );
    metricsGrid.appendChild(
      createMetricCard(
        "Spectral Radius ρ(A)",
        properties.spectral_radius_formatted,
        "max |λᵢ|"
      )
    );
    metricsGrid.appendChild(
      createMetricCard(
        "Matrix Profile",
        `${size}×${size} · Rank ${properties.rank}`,
        `${properties.is_symmetric ? "Symmetric" : "General"} · ${
          properties.has_complex ? "Complex Roots" : "All Real"
        }`
      )
    );

    // 2. Characteristic Equation
    charEqDisplay.textContent = charEq;

    // 3. Eigenvalue & Eigenvector Pair Cards
    eigenCountBadge.textContent = `${pairs.length} Eigenpair${pairs.length > 1 ? "s" : ""}`;
    eigenPairsGrid.innerHTML = "";

    pairs.forEach((pair, idx) => {
      const card = document.createElement("article");
      card.className = "eigen-pair-card";
      card.style.animationDelay = `${Math.min(idx * 60, 300)}ms`;

      // Top row
      const top = document.createElement("div");
      top.className = "pair-top";

      const badge = document.createElement("span");
      badge.className = "pair-index";
      badge.textContent = `Pair #${pair.index}`;

      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "copy-mini-btn";
      copyBtn.textContent = "Copy";
      const vectorString = `[${pair.eigenvector.map((v) => v.formatted).join(", ")}]ᵀ`;
      copyBtn.addEventListener("click", () => {
        copyTextWithFeedback(
          copyBtn,
          `λ${pair.index} = ${pair.eigenvalue.formatted}, v${pair.index} = ${vectorString}`
        );
      });

      top.appendChild(badge);
      top.appendChild(copyBtn);

      // Eigenvalue box
      const valBox = document.createElement("div");
      valBox.className = "eigenvalue-box";
      const valLabel = document.createElement("span");
      valLabel.className = "sub-label";
      valLabel.textContent = `Eigenvalue λ${pair.index}`;
      const valText = document.createElement("div");
      valText.className = "val";
      valText.textContent = pair.eigenvalue.formatted;
      valBox.appendChild(valLabel);
      valBox.appendChild(valText);

      // Eigenvector box
      const vecBox = document.createElement("div");
      vecBox.className = "eigenvector-box";
      const vecLabel = document.createElement("span");
      vecLabel.className = "sub-label";
      vecLabel.textContent = `Unit Eigenvector v${pair.index}`;

      const vecDisplay = document.createElement("div");
      vecDisplay.className = "vector-display";

      const leftBr = document.createElement("span");
      leftBr.className = "vector-bracket left";
      const rightBr = document.createElement("span");
      rightBr.className = "vector-bracket right";

      const entriesCol = document.createElement("div");
      entriesCol.className = "vector-entries";
      pair.eigenvector.forEach((component) => {
        const rowEl = document.createElement("span");
        rowEl.textContent = component.formatted;
        entriesCol.appendChild(rowEl);
      });

      vecDisplay.appendChild(leftBr);
      vecDisplay.appendChild(entriesCol);
      vecDisplay.appendChild(rightBr);
      vecBox.appendChild(vecLabel);
      vecBox.appendChild(vecDisplay);

      // Footer residual
      const footer = document.createElement("div");
      footer.className = "pair-footer";
      const resLabel = document.createElement("span");
      resLabel.textContent = `‖Av${pair.index} - λ${pair.index}v${pair.index}‖₂`;
      const resValue = document.createElement("span");
      resValue.className = pair.residual < 1e-6 ? "residual-ok" : "";
      resValue.textContent = pair.residual_formatted;
      footer.appendChild(resLabel);
      footer.appendChild(resValue);

      card.appendChild(top);
      card.appendChild(valBox);
      card.appendChild(vecBox);
      card.appendChild(footer);
      eigenPairsGrid.appendChild(card);
    });

    // 4. Calculation Steps
    stepsContainer.innerHTML = "";
    steps.forEach((step) => {
      const stepCard = document.createElement("article");
      stepCard.className = "step-card";

      const stepTop = document.createElement("div");
      stepTop.className = "step-card-top";

      const stepBadge = document.createElement("span");
      stepBadge.className = "step-badge";
      stepBadge.textContent = `Step ${step.step}`;

      const titleEl = document.createElement("h4");
      titleEl.textContent = step.title;

      stepTop.appendChild(stepBadge);
      stepTop.appendChild(titleEl);

      const descEl = document.createElement("p");
      descEl.textContent = step.description;

      const mathPre = document.createElement("pre");
      mathPre.className = "step-math";
      mathPre.textContent = step.math;

      stepCard.appendChild(stepTop);
      stepCard.appendChild(descEl);
      stepCard.appendChild(mathPre);
      stepsContainer.appendChild(stepCard);
    });

    resultsSection.classList.remove("hidden");
    resultsSection.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  /* ------------------------------------------------------------------------
     Editable Team Members (Persisted in localStorage)
     ------------------------------------------------------------------------ */

  function computeInitials(name, fallbackIdx) {
    const cleaned = name.trim();
    if (!cleaned || /^Team Member \d+$/i.test(cleaned)) {
      return `M${fallbackIdx + 1}`;
    }
    const parts = cleaned.split(/\s+/).filter(Boolean);
    if (parts.length === 1) {
      return parts[0].slice(0, 2).toUpperCase();
    }
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  function loadTeamNames() {
    let saved = DEFAULT_TEAM_NAMES.slice();
    try {
      const raw = localStorage.getItem(TEAM_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed) && parsed.length === 4) {
          saved = parsed.map((name, i) =>
            typeof name === "string" && name.trim() ? name.trim() : DEFAULT_TEAM_NAMES[i]
          );
        }
      }
    } catch (_e) {
      // Ignore localStorage read errors
    }

    teamCards.forEach((card, idx) => {
      const input = card.querySelector(".team-name-input");
      const avatar = card.querySelector(".avatar-ring");
      if (input) {
        input.value = saved[idx];
      }
      if (avatar) {
        avatar.textContent = computeInitials(saved[idx], idx);
      }
    });
  }

  function saveTeamNames() {
    const names = Array.from(teamCards).map((card, idx) => {
      const input = card.querySelector(".team-name-input");
      const avatar = card.querySelector(".avatar-ring");
      const val = input && input.value.trim() ? input.value.trim() : DEFAULT_TEAM_NAMES[idx];
      if (avatar) {
        avatar.textContent = computeInitials(val, idx);
      }
      return val;
    });

    try {
      localStorage.setItem(TEAM_STORAGE_KEY, JSON.stringify(names));
      teamSaveStatus.textContent = "Saved automatically";
    } catch (_e) {
      teamSaveStatus.textContent = "Edited in session";
    }
  }

  function initTeamSection() {
    loadTeamNames();

    teamCards.forEach((card, idx) => {
      const input = card.querySelector(".team-name-input");
      if (!input) return;

      input.addEventListener("input", () => {
        teamSaveStatus.textContent = "Saving...";
        saveTeamNames();
      });

      input.addEventListener("blur", () => {
        if (!input.value.trim()) {
          input.value = DEFAULT_TEAM_NAMES[idx];
        }
        saveTeamNames();
      });

      input.addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
          input.blur();
        }
      });
    });

    resetTeamBtn.addEventListener("click", () => {
      teamCards.forEach((card, idx) => {
        const input = card.querySelector(".team-name-input");
        if (input) {
          input.value = DEFAULT_TEAM_NAMES[idx];
        }
      });
      saveTeamNames();
      teamSaveStatus.textContent = "Reset to default names";
    });
  }

  /* ------------------------------------------------------------------------
     Event Listeners & Initialization
     ------------------------------------------------------------------------ */

  function initEvents() {
    navToggle.addEventListener("click", () => {
      const isOpen = navLinks.classList.toggle("open");
      navToggle.setAttribute("aria-expanded", String(isOpen));
    });

    navLinks.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => {
        navLinks.classList.remove("open");
        navToggle.setAttribute("aria-expanded", "false");
      });
    });

    sizeButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        applyMatrixSize(Number(btn.dataset.size), true);
      });
    });

    applySizeBtn.addEventListener("click", () => {
      applyMatrixSize(customSizeInput.value, true);
    });

    customSizeInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        applyMatrixSize(customSizeInput.value, true);
      }
    });

    calculateBtn.addEventListener("click", calculateEigen);
    exampleBtn.addEventListener("click", loadExampleMatrix);
    clearBtn.addEventListener("click", clearMatrix);
    dismissErrorBtn.addEventListener("click", hideError);

    copyCharEqBtn.addEventListener("click", () => {
      copyTextWithFeedback(copyCharEqBtn, charEqDisplay.textContent || "");
    });
  }

  function init() {
    initEvents();
    initTeamSection();
    // Pre-populate the default 2x2 example matrix so users can test immediately
    loadExampleMatrix();
  }

  init();
})();
