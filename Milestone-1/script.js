
/* SafeSight AI - Dashboard and FastAPI Integration */

const API_BASE = "http://127.0.0.1:8000";

const state = {
  connected: false,
  modelClasses: [],
  selectedFile: null,
  inspections: [],
  charts: {},
  isInspecting: false
};

const $ = (id) => document.getElementById(id);

const classOrder = ["helmet", "human", "no-helmet", "vest"];

const classLabels = {
  helmet: "Safety helmet",
  human: "Person",
  "no-helmet": "No helmet detected",
  vest: "Safety vest"
};

const classColors = {
  helmet: "#18a779",
  human: "#3478ed",
  "no-helmet": "#e84d55",
  vest: "#ed9b36"
};

function safeText(value) {
  return String(value ?? "");
}

function escapeHTML(value) {
  return safeText(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  })[character]);
}

function formatClass(name) {
  return classLabels[name] || name.replaceAll("_", " ");
}

function setText(id, value) {
  const element = $(id);
  if (element) element.textContent = value;
}

/* Backend connection */

async function checkBackend() {
  const status = $("backendStatus");
  const pill = $("connectionPill");
  const settings = $("settingsConnection");
  const modelStatus = $("modelStatus");
  const modelClasses = $("modelClasses");
  const dot = document.querySelector(".status-dot");

  try {
    const response = await fetch(`${API_BASE}/`, {
      method: "GET",
      cache: "no-store"
    });

    if (!response.ok) {
      throw new Error(`Backend returned HTTP ${response.status}`);
    }

    const data = await response.json();

    state.connected = data.ai_model_connected === true;
    state.modelClasses = Array.isArray(data.supported_classes)
      ? data.supported_classes
      : [];

    if (state.connected) {
      if (status) status.textContent = "AI backend connected";
      if (pill) {
        pill.textContent = "● AI Engine Online";
        pill.style.background = "#e8f8f1";
        pill.style.color = "#178d66";
      }
      if (settings) settings.textContent = "Connected";
      if (modelStatus) modelStatus.textContent = "Connected";
      if (modelClasses) {
        modelClasses.textContent =
          `${state.modelClasses.length} supported classes`;
      }
      if (dot) dot.style.background = "#13a779";
    } else {
      if (status) status.textContent = "Backend online; model unavailable";
      if (pill) pill.textContent = "● Model unavailable";
      if (settings) settings.textContent = "Model unavailable";
      if (modelStatus) modelStatus.textContent = "Unavailable";
      if (modelClasses) modelClasses.textContent = "Check model configuration";
      if (dot) dot.style.background = "#ed9b36";
    }

    if ($("inspectBtn")) {
      $("inspectBtn").disabled = !state.connected ||
        !state.selectedFile || state.isInspecting;
    }
  } catch (error) {
    state.connected = false;

    if (status) status.textContent = "Cannot connect to FastAPI";
    if (pill) {
      pill.textContent = "● Backend offline";
      pill.style.background = "#ffeded";
      pill.style.color = "#c93b44";
    }
    if (settings) settings.textContent = "Disconnected";
    if (modelStatus) modelStatus.textContent = "Offline";
    if (modelClasses) modelClasses.textContent = "Start FastAPI on port 8000";
    if (dot) dot.style.background = "#e84d55";

    if ($("inspectBtn")) {
      $("inspectBtn").disabled = true;
    }
  }
}

/* Navigation */

function showPage(pageName) {
  const pages = [
    "dashboard",
    "inspection",
    "history",
    "analytics",
    "reports",
    "settings"
  ];

  if (!pages.includes(pageName)) return;

  pages.forEach((name) => {
    const section = $(`${name}Page`);
    if (section) {
      section.classList.toggle("hidden", name !== pageName);
    }
  });

  document.querySelectorAll(".nav-item").forEach((button) => {
    button.classList.toggle(
      "active",
      button.dataset.page === pageName
    );
  });

  const titles = {
    dashboard: "Dashboard",
    inspection: "Analyze Media",
    history: "Analysis History",
    analytics: "Safety Analytics",
    reports: "Reports",
    settings: "Settings"
  };

  setText("pageTitle", titles[pageName] || "Dashboard");

  if (pageName === "analytics") {
    renderAnalytics();
  }

  if (pageName === "history") {
    renderHistory();
  }

  if (pageName === "dashboard") {
    renderDashboard();
  }
}

document.querySelectorAll(".nav-item").forEach((button) => {
  button.addEventListener("click", () => {
    showPage(button.dataset.page);
  });
});

$("newAnalysisBtn")?.addEventListener("click", () => {
  showPage("inspection");
});

$("viewHistoryBtn")?.addEventListener("click", () => {
  showPage("history");
});

/* Image selection and preview */

$("imageInput")?.addEventListener("change", (event) => {
  const file = event.target.files?.[0];

  if (!file) return;

  const validTypes = ["image/jpeg", "image/png", "image/webp"];

  if (!validTypes.includes(file.type)) {
    setText("inspectionMessage", "Please select a JPG, PNG or WEBP image.");
    event.target.value = "";
    return;
  }

  if (file.size > 10 * 1024 * 1024) {
    setText("inspectionMessage", "Image must be smaller than 10 MB.");
    event.target.value = "";
    return;
  }

  state.selectedFile = file;

  $("imagePreview").src = URL.createObjectURL(file);
  $("previewContainer").classList.remove("hidden");
  $("inspectBtn").disabled = !state.connected || state.isInspecting;

  setText("inspectionMessage", "Image ready for AI inspection.");
  setText("resultSummary", "Click Run AI Inspection to analyze this image.");
  $("detectionList").replaceChildren();
});

$("removeImageBtn")?.addEventListener("click", clearSelectedImage);

function clearSelectedImage() {
  state.selectedFile = null;

  if ($("imagePreview").src.startsWith("blob:")) {
    URL.revokeObjectURL($("imagePreview").src);
  }

  $("imagePreview").removeAttribute("src");
  $("previewContainer").classList.add("hidden");
  $("imageInput").value = "";
  $("inspectBtn").disabled = !state.connected || state.isInspecting;

  setText("inspectionMessage", "Select an image to begin.");
  setText("resultSummary", "No inspection performed yet.");
  $("detectionList").replaceChildren();
}

/* AI image inspection */

$("inspectBtn")?.addEventListener("click", inspectImage);

async function inspectImage() {
  if (!state.selectedFile || state.isInspecting) return;

  if (!state.connected) {
    setText("inspectionMessage", "Backend is offline. Start FastAPI first.");
    await checkBackend();
    return;
  }

  state.isInspecting = true;
  $("inspectBtn").disabled = true;
  $("inspectBtn").textContent = "Analyzing image...";
  setText("inspectionMessage", "Sending image to the AI model...");

  try {
    const formData = new FormData();
    formData.append("file", state.selectedFile);

    const response = await fetch(`${API_BASE}/inspect`, {
      method: "POST",
      body: formData
    });

    const responseText = await response.text();

    let data;
    try {
      data = JSON.parse(responseText);
    } catch {
      throw new Error(
        `Backend returned an unexpected response (HTTP ${response.status}).`
      );
    }

    if (!response.ok) {
      throw new Error(
        data.detail || data.message || `Inspection failed (${response.status}).`
      );
    }

    /*
      Expected response:
      {
        "detection_status": "evaluated",
        "detections": [
          {
            "class_name": "helmet",
            "confidence": 0.92,
            "bbox": [x1, y1, x2, y2]
          }
        ]
      }
    */

    const rawDetections = Array.isArray(data.detections)
      ? data.detections
      : [];

    const detections = rawDetections.map((item) => ({
      class_name: safeText(item.class_name || item.label || "unknown")
        .toLowerCase(),
      confidence: Number(item.confidence ?? 0),
      bbox: item.bbox ?? null
    }));

    const inspection = {
      id: Date.now(),
      filename: state.selectedFile.name,
      time: new Date().toLocaleString(),
      detections,
      status: safeText(data.detection_status || "evaluated"),
      message: safeText(data.message || "")
    };

    state.inspections.unshift(inspection);

    displayDetections(inspection);
    renderDashboard();
    renderHistory();
    renderAnalytics();

    setText(
      "inspectionMessage",
      `Inspection completed. ${detections.length} detection(s) returned by the model.`
    );
  } catch (error) {
    setText("inspectionMessage", `Inspection failed: ${error.message}`);
    setText("resultSummary", error.message);
    $("detectionList").replaceChildren();
  } finally {
    state.isInspecting = false;
    $("inspectBtn").textContent = "Run AI Inspection";
    $("inspectBtn").disabled = !state.connected || !state.selectedFile;
  }
}

/* Display model output */

function displayDetections(inspection) {
  const detections = inspection.detections;
  const container = $("detectionList");

  container.replaceChildren();

  setText(
    "resultSummary",
    `${inspection.filename}: ${detections.length} object(s) detected.`
  );

  if (detections.length === 0) {
    const message = document.createElement("p");
    message.className = "muted";
    message.textContent =
      "The model returned no detections. This does not guarantee that the image is PPE compliant.";
    container.appendChild(message);
    return;
  }

  detections.forEach((detection) => {
    const row = document.createElement("div");
    row.className = "detection-item";

    const details = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = formatClass(detection.class_name);

    const confidence = document.createElement("small");
    confidence.textContent =
      `Confidence: ${(detection.confidence * 100).toFixed(1)}%`;

    details.append(title, confidence);

    const badge = document.createElement("span");
    badge.className = "confidence-badge";
    badge.textContent = `${(detection.confidence * 100).toFixed(1)}%`;

    row.append(details, badge);
    container.appendChild(row);
  });
}

/* Count only actual model detections */

function countClasses() {
  const counts = {
    helmet: 0,
    human: 0,
    "no-helmet": 0,
    vest: 0
  };

  state.inspections.forEach((inspection) => {
    inspection.detections.forEach((detection) => {
      if (Object.hasOwn(counts, detection.class_name)) {
        counts[detection.class_name] += 1;
      }
    });
  });

  return counts;
}

function renderDashboard() {
  const counts = countClasses();
  const total = state.inspections.reduce(
    (sum, inspection) => sum + inspection.detections.length,
    0
  );

  setText("totalAnalyses", state.inspections.length);
  setText("imagesAnalyzed", state.inspections.length);
  setText("totalDetections", total);
  setText("ppeViolations", counts["no-helmet"]);

  renderRecent();
  renderCharts(counts);
}

function renderRecent() {
  const tbody = $("recentTable");
  if (!tbody) return;

  tbody.replaceChildren();

  if (state.inspections.length === 0) {
    tbody.innerHTML =
      '<tr><td colspan="4" class="empty-state">No inspections yet. Analyze an image to get started.</td></tr>';
    return;
  }

  state.inspections.slice(0, 5).forEach((inspection) => {
    const tr = document.createElement("tr");

    const values = [
      inspection.filename,
      inspection.time,
      String(inspection.detections.length),
      inspection.status
    ];

    values.forEach((value) => {
      const td = document.createElement("td");
      td.textContent = value;
      tr.appendChild(td);
    });

    tbody.appendChild(tr);
  });
}

function renderHistory() {
  const tbody = $("historyTable");
  if (!tbody) return;

  tbody.replaceChildren();

  if (state.inspections.length === 0) {
    tbody.innerHTML =
      '<tr><td colspan="5" class="empty-state">No analysis history yet.</td></tr>';
    return;
  }

  state.inspections.forEach((inspection) => {
    const violations = inspection.detections.filter(
      (d) => d.class_name === "no-helmet"
    ).length;

    const tr = document.createElement("tr");

    [
      inspection.filename,
      inspection.time,
      String(inspection.detections.length),
      String(violations),
      inspection.status
    ].forEach((value) => {
      const td = document.createElement("td");
      td.textContent = value;
      tr.appendChild(td);
    });

    tbody.appendChild(tr);
  });
}

function renderAnalytics() {
  const counts = countClasses();

  setText("helmetCount", counts.helmet);
  setText("vestCount", counts.vest);
  setText("humanCount", counts.human);
  setText("noHelmetCount", counts["no-helmet"]);

  if (typeof Chart !== "undefined" && $("analyticsChart")) {
    createOrUpdateChart(
      "analytics",
      $("analyticsChart"),
      "bar",
      counts
    );
  }
}

/* Charts */

function createOrUpdateChart(key, canvas, type, counts) {
  if (typeof Chart === "undefined" || !canvas) return;

  const labels = classOrder.map(formatClass);
  const values = classOrder.map((name) => counts[name] || 0);
  const colors = classOrder.map((name) => classColors[name]);

  if (state.charts[key]) {
    state.charts[key].destroy();
  }

  const isDoughnut = type === "doughnut";

  state.charts[key] = new Chart(canvas, {
    type: isDoughnut ? "doughnut" : "bar",
    data: {
      labels,
      datasets: [{
        label: "Detections",
        data: values,
        backgroundColor: colors,
        borderRadius: isDoughnut ? 0 : 5,
        borderWidth: 0,
        hoverOffset: isDoughnut ? 5 : 0
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: isDoughnut,
          position: "bottom",
          labels: {
            usePointStyle: true,
            padding: 16,
            font: { size: 10 }
          }
        },
        tooltip: {
          callbacks: {
            label: (context) => `${context.label}: ${context.raw}`
          }
        }
      },
      scales: isDoughnut ? {} : {
        x: {
          grid: { display: false },
          ticks: { font: { size: 10 } }
        },
        y: {
          beginAtZero: true,
          ticks: { precision: 0 },
          grid: { color: "#edf1f6" }
        }
      }
    }
  });
}

function renderCharts(counts) {
  if (typeof Chart === "undefined") return;

  if ($("categoryChart")) {
    createOrUpdateChart("category", $("categoryChart"), "bar", counts);
  }

  if ($("distributionChart")) {
    createOrUpdateChart(
      "distribution",
      $("distributionChart"),
      "doughnut",
      counts
    );
  }
}

/* CSV report export */

$("exportBtn")?.addEventListener("click", () => {
  if (state.inspections.length === 0) {
    setText("reportMessage", "No inspection data to export yet.");
    return;
  }

  const rows = [
    ["Filename", "Date and Time", "Total Detections", "No-Helmet Detections", "Status"]
  ];

  state.inspections.forEach((inspection) => {
    const violations = inspection.detections.filter(
      (d) => d.class_name === "no-helmet"
    ).length;

    rows.push([
      inspection.filename,
      inspection.time,
      inspection.detections.length,
      violations,
      inspection.status
    ]);
  });

  const csv = rows.map((row) =>
    row.map((value) => {
      const text = safeText(value).replace(/"/g, '""');
      return `"${text}"`;
    }).join(",")
  ).join("\r\n");

  const blob = new Blob(["\uFEFF", csv], {
    type: "text/csv;charset=utf-8;"
  });

  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "SafeSight_AI_Inspection_Report.csv";
  link.click();

  URL.revokeObjectURL(url);
  setText("reportMessage", "CSV report downloaded successfully.");
});

/* Refresh backend connection */

$("recheckBtn")?.addEventListener("click", checkBackend);

/* Initialize dashboard */

async function initializeDashboard() {
  renderDashboard();
  renderHistory();
  renderAnalytics();
  await checkBackend();
}

initializeDashboard();
setInterval(checkBackend, 15000);
