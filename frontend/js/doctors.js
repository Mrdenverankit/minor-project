// Doctor management page. Admin can add, edit, and deactivate. Everyone else browses.
const ROLE_NAV = {
  admin: [["Dashboard", "admin-dashboard.html"], ["Patients", "patients.html"], ["Create Admin", "admin-register.html"], ["Doctors", "doctors.html"], ["Departments", "departments.html"], ["Appointments", "appointments.html"], ["Billing", "billing.html"], ["Laboratory", "laboratory.html"], ["Pharmacy", "pharmacy.html"], ["Emergency", "emergency.html"], ["Reports", "reports.html"]],
  receptionist: [["Dashboard", "receptionist-dashboard.html"], ["Patients", "patients.html"], ["Doctors", "doctors.html"], ["Appointments", "appointments.html"], ["Billing", "billing.html"], ["Emergency", "emergency.html"]],
  doctor: [["Dashboard", "doctor-dashboard.html"], ["Appointments", "appointments.html"], ["Patients", "patients.html"]],
  patient: [["Dashboard", "patient-dashboard.html"], ["Find Doctors", "doctors.html"], ["My Appointments", "appointments.html"], ["Medical Records", "medical-records.html"], ["Prescriptions", "prescriptions.html"], ["Billing", "billing.html"]],
};

const FIELDS = ["full_name", "phone", "department_id", "specialization", "qualifications",
  "experience_years", "consultation_fee"];

let role = null;
let editingId = null;
let searchTimer = null;
let doctorsCache = [];

const alertBox = document.getElementById("alert");
const formPanel = document.getElementById("formPanel");
const form = document.getElementById("doctorForm");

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

async function loadDepartments() {
  const res = await apiRequest("/api/departments");
  if (!res.success) return;
  const opts = res.data.map((d) => `<option value="${d.id}">${esc(d.name)}</option>`).join("");
  document.getElementById("department_id").innerHTML = `<option value="">Select</option>${opts}`;
  document.getElementById("deptFilter").insertAdjacentHTML("beforeend", opts);
}

function clearErrors() {
  document.querySelectorAll(".field-error").forEach((el) => (el.textContent = ""));
}

function openForm(doc = null) {
  editingId = doc ? doc.id : null;
  document.getElementById("formTitle").textContent = doc ? "Edit doctor" : "Add doctor";
  form.reset();
  clearErrors();
  // Login email and password are only set at creation time
  document.getElementById("email").disabled = !!doc;
  document.getElementById("pwWrap").style.display = doc ? "none" : "";
  if (doc) {
    FIELDS.forEach((f) => (document.getElementById(f).value = doc[f] ?? ""));
    document.getElementById("email").value = doc.email || "";
    document.getElementById("is_available").value = doc.is_available ? "1" : "0";
  }
  formPanel.classList.add("show");
  formPanel.scrollIntoView({ behavior: "smooth" });
}

function closeForm() {
  formPanel.classList.remove("show");
  editingId = null;
}

function renderCards(list) {
  const el = document.getElementById("cards");
  if (!list.length) {
    el.innerHTML = `<div class="empty">No doctors found.</div>`;
    return;
  }
  el.innerHTML = list.map((d) => `
    <div class="doc-card">
      <h3>${esc(d.full_name)}</h3>
      <div class="meta">${esc(d.specialization)} · ${esc(d.department)}</div>
      <div class="meta">${esc(d.qualifications)} · ${esc(d.experience_years)} yrs</div>
      <div class="fee">₹${Number(d.consultation_fee).toFixed(2)} consultation</div>
      ${d.is_available && d.account_active ? "" : `<div class="off">Not accepting appointments</div>`}
      ${role === "admin" ? `
        <div style="margin-top:10px">
          <button class="btn-link" data-edit="${d.id}">Edit</button>
          ${d.account_active ? `<button class="btn-danger" data-del="${d.id}">Deactivate</button>` : ""}
        </div>` : ""}
    </div>`).join("");
}

async function loadDoctors() {
  const q = document.getElementById("searchBox").value.trim();
  const dept = document.getElementById("deptFilter").value;
  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (dept) params.set("department_id", dept);
  const qs = params.toString();
  const res = await apiRequest("/api/doctors" + (qs ? "?" + qs : ""));
  if (!res.success) {
    document.getElementById("cards").innerHTML = `<div class="empty">${esc(res.error)}</div>`;
    return;
  }
  doctorsCache = res.data;
  renderCards(res.data);
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  hideAlert(alertBox);
  clearErrors();
  const saveBtn = document.getElementById("saveBtn");

  const body = {};
  FIELDS.forEach((f) => (body[f] = document.getElementById(f).value.trim()));
  body.is_available = document.getElementById("is_available").value === "1";
  if (!editingId) {
    body.email = document.getElementById("email").value.trim();
    body.password = document.getElementById("password").value;
  }

  setLoading(saveBtn, true, "Save");
  const res = await apiRequest(editingId ? "/api/doctors/" + editingId : "/api/doctors", {
    method: editingId ? "PUT" : "POST",
    body,
  });
  setLoading(saveBtn, false, "Save");

  if (res.success) {
    showAlert(alertBox, res.data.message, "success");
    closeForm();
    loadDoctors();
  } else {
    showAlert(alertBox, res.error, "error");
  }
});

document.getElementById("cards").addEventListener("click", async (e) => {
  const edit = e.target.closest("[data-edit]");
  const del = e.target.closest("[data-del]");
  if (edit) {
    const doc = doctorsCache.find((d) => String(d.id) === edit.dataset.edit);
    if (doc) openForm(doc);
  }
  if (del) {
    if (!confirm("Deactivate this doctor? They will no longer be able to log in.")) return;
    const res = await apiRequest("/api/doctors/" + del.dataset.del, { method: "DELETE" });
    showAlert(alertBox, res.success ? res.data.message : res.error, res.success ? "success" : "error");
    if (res.success) loadDoctors();
  }
});

document.getElementById("searchBox").addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadDoctors, 300);
});
document.getElementById("deptFilter").addEventListener("change", loadDoctors);
document.getElementById("addBtn").addEventListener("click", () => openForm());
document.getElementById("cancelBtn").addEventListener("click", closeForm);
document.getElementById("menuBtn").addEventListener("click", () => document.getElementById("sidebar").classList.toggle("open"));
document.getElementById("logoutBtn").addEventListener("click", async () => {
  await apiRequest("/api/auth/logout", { method: "POST" });
  location.href = "login.html";
});

async function init() {
  const me = await apiRequest("/api/auth/me");
  if (!me.success) return (location.href = "login.html");
  role = me.data.role;
  document.body.dataset.role = role;
  document.getElementById("userName").textContent = role.charAt(0).toUpperCase() + role.slice(1);
  renderNav();
  if (role === "admin") document.getElementById("addBtn").style.display = "";
  await loadDepartments();
  loadDoctors();
}

init();
