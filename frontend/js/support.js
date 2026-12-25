const SUPPORT_NAV = {
  admin: [
    ["Dashboard", "admin-dashboard.html"],
    ["Patients", "patients.html"],
    ["Doctors", "doctors.html"],
    ["Departments", "departments.html"],
    ["Reports", "reports.html"],
  ],
  patient: [
    ["Dashboard", "patient-dashboard.html"],
    ["Find Doctors", "doctors.html"],
    ["My Appointments", "appointments.html"],
    ["Medical Records", "medical-records.html"],
    ["Billing", "billing.html"],
  ],
};

async function initSupportPage() {
  const role = document.body.dataset.supportRole;
  const me = await apiRequest("/api/auth/me");

  if (!me.success) {
    window.location.href = "login.html";
    return;
  }
  if (me.data.role !== role) {
    window.location.href = role === "admin" ? "admin-dashboard.html" : "patient-dashboard.html";
    return;
  }

  document.getElementById("userName").textContent =
    me.data.role.charAt(0).toUpperCase() + me.data.role.slice(1);
  addSupportShortcut(role);

  const current = window.location.pathname.split("/").pop();
  const sidebar = document.getElementById("sidebar");
  sidebar.innerHTML =
    `<div class="brand-name"><img class="sidebar-logo" src="assets/hms-logo.svg" alt="">HMS<button class="sidebar-close" type="button" aria-label="Close menu">&times;</button></div>` +
    SUPPORT_NAV[role].map(([label, href]) =>
      `<a href="${href}" class="${href === current ? "active" : ""}">${label}</a>`
    ).join("");
  sidebar.querySelector(".sidebar-close").addEventListener("click", () => sidebar.classList.remove("open"));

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
}

initSupportPage();
