// Patient management page: list, search, register, edit, and (admin) remove.
const ROLE_NAV = {
  admin: [["Dashboard", "admin-dashboard.html"], ["Patients", "patients.html"], ["Create Admin", "admin-register.html"], ["Doctors", "doctors.html"], ["Departments", "departments.html"], ["Appointments", "appointments.html"], ["Billing", "billing.html"], ["Laboratory", "laboratory.html"], ["Pharmacy", "pharmacy.html"], ["Emergency", "emergency.html"], ["Reports", "reports.html"]],
  receptionist: [["Dashboard", "receptionist-dashboard.html"], ["Reception", "checkups.html"], ["Patients", "patients.html"], ["Appointments", "appointments.html"], ["Billing", "billing.html"], ["Emergency", "emergency.html"]],
  doctor: [["Dashboard", "doctor-dashboard.html"], ["Checkup Queue", "checkups.html"], ["Patients", "patients.html"], ["Appointments", "appointments.html"], ["Medical Records", "medical-records.html"], ["Prescriptions", "prescriptions.html"]],
};

const FIELDS = ["full_name", "gender", "date_of_birth", "phone", "email", "blood_group",
  "emergency_contact_name", "emergency_contact_phone", "address", "medical_history"];

let role = null;
let editingId = null;
let searchTimer = null;

const alertBox = document.getElementById("alert");
const rowsEl = document.getElementById("rows");
const formPanel = document.getElementById("formPanel");
const form = document.getElementById("patientForm");
const statusFilter = document.getElementById("statusFilter");
const detailsPanel = document.getElementById("detailsPanel");
const detailsGrid = document.getElementById("detailsGrid");

const DETAIL_FIELDS = [
  ["patient_code", "Patient code"],
  ["full_name", "Full name"],
  ["gender", "Gender"],
  ["date_of_birth", "Date of birth"],
  ["phone", "Phone"],
  ["email", "Email"],
  ["blood_group", "Blood group"],
  ["address", "Address"],
  ["emergency_contact_name", "Emergency contact"],
  ["emergency_contact_phone", "Emergency contact phone"],
  ["medical_history", "Medical history"],
  ["is_active", "Record status"],
];

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function renderNav() {
  const current = location.pathname.split("/").pop();
  const sidebar = document.getElementById("sidebar");
  sidebar.innerHTML =
    '<div class="brand-name"><img class="sidebar-logo" src="assets/hms-logo.svg" alt="">HMS<button class="sidebar-close" type="button" aria-label="Close menu">&times;</button></div>' +
    ROLE_NAV[role].map(([label, href]) =>
      `<a href="${href}" class="${href === current ? "active" : ""}">${esc(label)}</a>`).join("");
  sidebar.querySelector(".sidebar-close").addEventListener("click", () => sidebar.classList.remove("open"));
  document.addEventListener("click", (event) => {
    if (window.innerWidth <= 900 && sidebar.classList.contains("open") &&
        !sidebar.contains(event.target) && !event.target.closest(".menu-btn")) {
      sidebar.classList.remove("open");
    }
  });
}

function clearErrors() {
  document.querySelectorAll(".field-error").forEach((el) => (el.textContent = ""));
}

function fieldValues() {
  const out = {};
  FIELDS.forEach((f) => (out[f] = document.getElementById(f).value.trim()));
  return out;
}

function openForm(patient = null) {
  editingId = patient ? patient.id : null;
  document.getElementById("formTitle").textContent = patient ? "Edit patient" : "Register patient";
  form.reset();
  clearErrors();
  FIELDS.forEach((f) => {
    const el = document.getElementById(f);
    el.value = patient && patient[f] ? patient[f] : "";
  });
  formPanel.classList.add("show");
  formPanel.scrollIntoView({ behavior: "smooth" });
}

function closeForm() {
  formPanel.classList.remove("show");
  editingId = null;
}

async function loadPatients() {
  const q = document.getElementById("searchBox").value.trim();
  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (role === "admin") params.set("status", statusFilter.value);
  const endpoint = role === "admin" ? "/api/patients/admin" : "/api/patients";
  const query = params.toString();
  const res = await apiRequest(endpoint + (query ? "?" + query : ""));
  if (!res.success) {
    rowsEl.innerHTML = `<tr><td colspan="${role === "admin" ? 8 : 7}" class="empty">${esc(res.error)}</td></tr>`;
    return;
  }
  if (!res.data.length) {
    rowsEl.innerHTML = `<tr><td colspan="${role === "admin" ? 8 : 7}" class="empty">No patients found.</td></tr>`;
    return;
  }
  rowsEl.innerHTML = res.data.map((p) => `
    <tr>
      <td>${esc(p.patient_code)}</td>
      <td>${esc(p.full_name)}</td>
      <td>${esc(p.gender)}</td>
      <td>${esc(p.date_of_birth)}</td>
      <td>${esc(p.phone)}</td>
      <td>${esc(p.blood_group || "-")}</td>
      ${role === "admin" ? `<td>${p.is_active ? "Active" : "Archived"}</td>` : ""}
      <td>
        ${role === "admin" ? `<button class="btn-link" data-view="${p.id}">Details</button>` : ""}
        ${p.is_active === 0 && role === "admin"
          ? `<button class="btn-link" data-restore="${p.id}">Restore</button>`
          : `<button class="btn-link" data-edit="${p.id}">Edit</button>`}
        ${role === "admin" && p.is_active !== 0 ? `<button class="btn-danger" data-del="${p.id}">Archive</button>` : ""}
      </td>
    </tr>`).join("");
}

async function viewPatient(id) {
  const res = await apiRequest("/api/patients/" + id);
  if (!res.success) return showAlert(alertBox, res.error, "error");
  const patient = res.data;
  document.getElementById("detailsTitle").textContent = `Patient details: ${patient.full_name}`;
  detailsGrid.innerHTML = DETAIL_FIELDS.map(([key, label]) => {
    const value = key === "is_active"
      ? (patient[key] ? "Active" : "Archived")
      : (patient[key] || "-");
    return `<div><dt>${esc(label)}</dt><dd>${esc(value)}</dd></div>`;
  }).join("");
  detailsPanel.classList.add("show");
  detailsPanel.scrollIntoView({ behavior: "smooth" });
}

async function editPatient(id) {
  const res = await apiRequest("/api/patients/" + id);
  if (!res.success) return showAlert(alertBox, res.error, "error");
  openForm(res.data);
}

async function removePatient(id) {
  if (!confirm("Archive this patient from active records? Their history is kept.")) return;
  const res = await apiRequest("/api/patients/" + id, { method: "DELETE" });
  showAlert(alertBox, res.success ? res.data.message : res.error, res.success ? "success" : "error");
  if (res.success) loadPatients();
}

async function restorePatient(id) {
  const res = await apiRequest("/api/patients/" + id + "/restore", { method: "POST" });
  showAlert(alertBox, res.success ? res.data.message : res.error, res.success ? "success" : "error");
  if (res.success) loadPatients();
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  hideAlert(alertBox);
  clearErrors();
  const body = fieldValues();
  const saveBtn = document.getElementById("saveBtn");
  setLoading(saveBtn, true, "Save");
  const path = editingId ? "/api/patients/" + editingId : "/api/patients";
  const res = await apiRequest(path, { method: editingId ? "PUT" : "POST", body });
  setLoading(saveBtn, false, "Save");

  if (res.success) {
    showAlert(alertBox, res.data.message, "success");
    closeForm();
    loadPatients();
  } else {
    showAlert(alertBox, res.error, "error");
  }
});

rowsEl.addEventListener("click", (e) => {
  const edit = e.target.closest("[data-edit]");
  const del = e.target.closest("[data-del]");
  const view = e.target.closest("[data-view]");
  const restore = e.target.closest("[data-restore]");
  if (edit) editPatient(edit.dataset.edit);
  if (del) removePatient(del.dataset.del);
  if (view) viewPatient(view.dataset.view);
  if (restore) restorePatient(restore.dataset.restore);
});

document.getElementById("searchBox").addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadPatients, 300);
});
statusFilter.addEventListener("change", loadPatients);
document.getElementById("addBtn").addEventListener("click", () => openForm());
document.getElementById("cancelBtn").addEventListener("click", closeForm);
document.getElementById("closeDetailsBtn").addEventListener("click", () => detailsPanel.classList.remove("show"));
document.getElementById("menuBtn").addEventListener("click", () => document.getElementById("sidebar").classList.toggle("open"));
document.getElementById("logoutBtn").addEventListener("click", async () => {
  await apiRequest("/api/auth/logout", { method: "POST" });
  location.href = "login.html";
});

async function init() {
  const me = await apiRequest("/api/auth/me");
  if (!me.success) return (location.href = "login.html");
  role = me.data.role;
  if (role === "patient") return (location.href = "patient-dashboard.html");
  document.body.dataset.role = role;
  document.getElementById("userName").textContent = role.charAt(0).toUpperCase() + role.slice(1);
  renderNav();
  if (role !== "doctor") document.getElementById("addBtn").style.display = "";
  if (role === "admin") {
    statusFilter.style.display = "";
    document.getElementById("statusHeading").style.display = "";
  }
  if (role === "doctor") document.querySelector(".toolbar").style.display = "";
  loadPatients();
}

init();
