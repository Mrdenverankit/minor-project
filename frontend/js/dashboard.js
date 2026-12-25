// Shared dashboard logic for all four roles.
// Each page sets <body data-role="..."> and loads this file.

const DASHBOARD_BY_ROLE = {
  admin: "admin-dashboard.html",
  doctor: "doctor-dashboard.html",
  patient: "patient-dashboard.html",
  receptionist: "receptionist-dashboard.html",
};

const ROLE_CONFIG = {
  admin: {
    title: "Admin Dashboard",
    nav: [
      ["Dashboard", "admin-dashboard.html"],
      ["Patients", "patients.html"],
      ["Create Admin", "admin-register.html"],
      ["Doctors", "doctors.html"],
      ["Departments", "departments.html"],
      ["Appointments", "appointments.html"],
      ["Billing", "billing.html"],
      ["Laboratory", "laboratory.html"],
      ["Pharmacy", "pharmacy.html"],
      ["Emergency", "emergency.html"],
      ["Reports", "reports.html"],
    ],
    cards: [
      { key: "total_patients", label: "Total Patients" },
      { key: "total_doctors", label: "Total Doctors" },
      { key: "total_appointments", label: "Total Appointments" },
      { key: "today_appointments", label: "Today's Appointments" },
      { key: "pending_appointments", label: "Pending Appointments" },
      { key: "total_revenue", label: "Total Revenue", money: true },
    ],
    lists: [
      {
        key: "recent_activity",
        title: "Recent Activity",
        columns: [
          { key: "created_at", label: "When" },
          { key: "full_name", label: "User" },
          { key: "action", label: "Action" },
          { key: "details", label: "Details" },
        ],
      },
    ],
  },
  doctor: {
    title: "Doctor Dashboard",
    nav: [
      ["Dashboard", "doctor-dashboard.html"],
      ["Checkup Queue", "checkups.html"],
      ["Appointments", "appointments.html"],
      ["Patients", "patients.html"],
      ["Medical Records", "medical-records.html"],
      ["Prescriptions", "prescriptions.html"],
      ["Laboratory", "laboratory.html"],
    ],
    cards: [
      { key: "today_appointments", label: "Today's Appointments" },
      { key: "total_patients", label: "My Patients" },
      { key: "pending_appointments", label: "Pending Requests" },
      { key: "completed_appointments", label: "Completed Visits" },
    ],
    lists: [
      {
        key: "today_appointments",
        title: "Today's Appointments",
        columns: [
          { key: "appointment_time", label: "Time" },
          { key: "appointment_code", label: "Code" },
          { key: "patient_name", label: "Patient" },
          { key: "reason", label: "Reason" },
          { key: "status", label: "Status" },
        ],
      },
    ],
  },
  patient: {
    title: "Patient Dashboard",
    nav: [
      ["Dashboard", "patient-dashboard.html"],
      ["Find Doctors", "doctors.html"],
      ["My Appointments", "appointments.html"],
      ["Medical Records", "medical-records.html"],
      ["Prescriptions", "prescriptions.html"],
      ["Billing", "billing.html"],
    ],
    cards: [
      { key: "upcoming_appointments", label: "Upcoming Appointments" },
      { key: "total_appointments", label: "Total Appointments" },
      { key: "prescriptions", label: "Prescriptions" },
      { key: "unpaid_amount", label: "Amount Due", money: true },
    ],
    lists: [
      {
        key: "upcoming_appointments",
        title: "Upcoming Appointments",
        columns: [
          { key: "appointment_date", label: "Date" },
          { key: "appointment_time", label: "Time" },
          { key: "doctor_name", label: "Doctor" },
          { key: "status", label: "Status" },
        ],
      },
    ],
  },
  receptionist: {
    title: "Receptionist Dashboard",
    nav: [
      ["Dashboard", "receptionist-dashboard.html"],
      ["Reception", "checkups.html"],
      ["Patients", "patients.html"],
      ["Appointments", "appointments.html"],
      ["Billing", "billing.html"],
      ["Emergency", "emergency.html"],
    ],
    cards: [
      { key: "today_appointments", label: "Today's Appointments" },
      { key: "pending_appointments", label: "Pending Requests" },
      { key: "patients_registered_today", label: "Registered Today" },
      { key: "unpaid_bills", label: "Unpaid Bills" },
    ],
    lists: [
      {
        key: "today_queue",
        title: "Today's Queue",
        columns: [
          { key: "appointment_time", label: "Time" },
          { key: "appointment_code", label: "Code" },
          { key: "patient_name", label: "Patient" },
          { key: "doctor_name", label: "Doctor" },
          { key: "complaint", label: "Health concern / complaint" },
          { key: "status", label: "Status" },
        ],
      },
    ],
  },
};

// Prevents injected HTML from database values or user input.
function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]
  ));
}

function formatValue(value, money) {
  if (value === null || value === undefined || value === "") return "-";
  if (money) {
    return "₹" + Number(value).toLocaleString("en-IN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }
  return String(value);
}

function renderNav(role) {
  const cfg = ROLE_CONFIG[role];
  const current = window.location.pathname.split("/").pop();
  const sidebar = document.getElementById("sidebar");
  sidebar.innerHTML =
    `<div class="brand-name"><img class="sidebar-logo" src="assets/hms-logo.svg" alt="">HMS<button class="sidebar-close" type="button" aria-label="Close menu">&times;</button></div>` +
    cfg.nav.map(([label, href]) =>
      `<a href="${escapeHtml(href)}" class="${href === current ? "active" : ""}">${escapeHtml(label)}</a>`
    ).join("");
  sidebar.querySelector(".sidebar-close").addEventListener("click", () => sidebar.classList.remove("open"));
}

function renderCards(role, stats) {
  document.getElementById("cards").innerHTML = ROLE_CONFIG[role].cards.map((card) => `
    <div class="stat-card">
      <div class="stat-label">${escapeHtml(card.label)}</div>
      <div class="stat-value">${escapeHtml(formatValue(stats[card.key], card.money))}</div>
    </div>`).join("");
}

function renderLists(role, lists) {
  document.getElementById("lists").innerHTML = ROLE_CONFIG[role].lists.map((list) => {
    const rows = lists[list.key] || [];
    const body = rows.length === 0
      ? `<div class="empty">No records to show yet.</div>`
      : `<div class="table-wrap"><table>
          <thead><tr>${list.columns.map((c) => `<th>${escapeHtml(c.label)}</th>`).join("")}</tr></thead>
          <tbody>${rows.map((row) =>
            `<tr>${list.columns.map((c) => `<td>${escapeHtml(formatValue(row[c.key]))}</td>`).join("")}</tr>`
          ).join("")}</tbody>
        </table></div>`;
    return `<section class="panel"><h2 class="panel-title">${escapeHtml(list.title)}</h2>${body}</section>`;
  }).join("");
}

async function loadSummary(role) {
  const loading = document.getElementById("loading");
  const alertBox = document.getElementById("alert");
  const result = await apiRequest("/api/dashboard/summary");
  loading.style.display = "none";

  if (!result.success) {
    showAlert(alertBox, result.error || "Could not load dashboard data.", "error");
    return;
  }
  renderCards(role, result.data.stats);
  renderLists(role, result.data.lists);
}

async function initDashboard() {
  const role = document.body.dataset.role;
  const me = await apiRequest("/api/auth/me");

  if (!me.success) {
    window.location.href = "login.html";
    return;
  }
  if (me.data.role !== role) {
    window.location.href = DASHBOARD_BY_ROLE[me.data.role] || "login.html";
    return;
  }

  const cfg = ROLE_CONFIG[role];
  document.title = cfg.title + " | Healthcare Management System";
  document.getElementById("pageTitle").textContent = cfg.title;
  document.getElementById("userName").textContent = me.data.role.charAt(0).toUpperCase() + me.data.role.slice(1);
  renderNav(role);
  if (role === "admin" || role === "patient") addSupportShortcut(role);

  const sidebar = document.getElementById("sidebar");
  document.getElementById("menuBtn").addEventListener("click", () => {
    sidebar.classList.toggle("open");
  });
  document.addEventListener("click", (event) => {
    if (window.innerWidth <= 900 && sidebar.classList.contains("open") &&
        !sidebar.contains(event.target) && !event.target.closest(".menu-btn")) {
      sidebar.classList.remove("open");
    }
  });

  document.getElementById("logoutBtn").addEventListener("click", async () => {
    await apiRequest("/api/auth/logout", { method: "POST" });
    window.location.href = "login.html";
  });

  await loadSummary(role);
}

initDashboard();
