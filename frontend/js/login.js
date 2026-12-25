// Login page logic: validates input, calls the login API, and redirects by role.
const DASHBOARD_BY_ROLE = {
  admin: "admin-dashboard.html",
  doctor: "doctor-dashboard.html",
  patient: "patient-dashboard.html",
  receptionist: "receptionist-dashboard.html",
};

const form = document.getElementById("loginForm");
const alertBox = document.getElementById("alert");
const submitBtn = document.getElementById("loginBtn");
const emailInput = document.getElementById("email");
const passwordInput = document.getElementById("password");
const emailError = document.getElementById("emailError");
const passwordError = document.getElementById("passwordError");
const loginRole = document.body.dataset.loginRole || "staff";
const adminLogin = loginRole === "admin";

function validate() {
  let ok = true;
  emailError.textContent = "";
  passwordError.textContent = "";

  const email = emailInput.value.trim();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    emailError.textContent = "Enter a valid email address.";
    ok = false;
  }
  if (passwordInput.value.length === 0) {
    passwordError.textContent = "Password is required.";
    ok = false;
  }
  return ok;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(alertBox);
  if (!validate()) return;

  setLoading(submitBtn, true, "Log in");
  const loginEndpoint = {
    admin: "/api/auth/admin/login",
    doctor: "/api/auth/doctor/login",
    receptionist: "/api/auth/receptionist/login",
    staff: "/api/auth/login",
  }[loginRole];
  const result = await apiRequest(loginEndpoint, {
    method: "POST",
    body: { email: emailInput.value.trim(), password: passwordInput.value },
  });

  if (result.success) {
    showAlert(alertBox, "Login successful. Redirecting...", "success");
    const target = DASHBOARD_BY_ROLE[result.data.role] || "index.html";
    setTimeout(() => { window.location.href = target; }, 600);
  } else {
    showAlert(alertBox, result.error || "Login failed.", "error");
    setLoading(submitBtn, false, "Log in");
  }
});

document.getElementById("forgotLink").addEventListener("click", async (event) => {
  event.preventDefault();
  const email = emailInput.value.trim();
  if (!email) {
    showAlert(alertBox, "Enter your email above, then click Forgot password again.", "error");
    return;
  }
  const result = await apiRequest("/api/auth/forgot-password", { method: "POST", body: { email } });
  if (result.success) {
    let msg = result.data.message;
    if (result.data.demo_reset_token) {
      msg += " Demo token: " + result.data.demo_reset_token;
    }
    showAlert(alertBox, msg, "success");
  } else {
    showAlert(alertBox, result.error || "Request failed.", "error");
  }
});
