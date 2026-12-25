const form = document.getElementById("adminRegisterForm");
const alertBox = document.getElementById("alert");
const submitBtn = document.getElementById("registerBtn");

const fields = {
  full_name: document.getElementById("full_name"),
  email: document.getElementById("email"),
  phone: document.getElementById("phone"),
  password: document.getElementById("password"),
  confirm_password: document.getElementById("confirm_password"),
};

function fieldValue(name) {
  return fields[name].value.trim();
}

function setFieldError(name, message) {
  document.getElementById(name + "Error").textContent = message;
}

function validate() {
  let valid = true;
  Object.keys(fields).forEach((name) => setFieldError(name, ""));

  if (fieldValue("full_name").length < 2) {
    setFieldError("full_name", "Enter a name with at least 2 characters.");
    valid = false;
  }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(fieldValue("email"))) {
    setFieldError("email", "Enter a valid email address.");
    valid = false;
  }
  if (fieldValue("phone") && !/^[0-9+\-\s]{7,15}$/.test(fieldValue("phone"))) {
    setFieldError("phone", "Enter a valid phone number.");
    valid = false;
  }
  const password = fields.password.value;
  if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
    setFieldError("password", "Use at least 8 characters, including a letter and a digit.");
    valid = false;
  }
  if (fields.confirm_password.value !== password) {
    setFieldError("confirm_password", "Passwords do not match.");
    valid = false;
  }
  return valid;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(alertBox);
  if (!validate()) return;

  setLoading(submitBtn, true, "Create administrator account");
  const result = await apiRequest("/api/auth/admin/register", {
    method: "POST",
    body: {
      full_name: fieldValue("full_name"),
      email: fieldValue("email"),
      phone: fieldValue("phone"),
      password: fields.password.value,
    },
  });
  setLoading(submitBtn, false, "Create administrator account");

  if (result.success) {
    showAlert(alertBox, result.data.message, "success");
    form.reset();
  } else {
    showAlert(alertBox, result.error || "Admin registration failed.", "error");
  }
});

document.getElementById("logoutLink").addEventListener("click", async (event) => {
  event.preventDefault();
  await apiRequest("/api/auth/logout", { method: "POST" });
  window.location.href = "admin-login.html";
});

async function initAdminRegistration() {
  const me = await apiRequest("/api/auth/me");
  if (!me.success) {
    window.location.href = "admin-login.html";
    return;
  }
  if (me.data.role !== "admin") {
    const dashboards = {
      doctor: "doctor-dashboard.html",
      patient: "patient-dashboard.html",
      receptionist: "receptionist-dashboard.html",
    };
    window.location.href = dashboards[me.data.role] || "admin-login.html";
  }
}

initAdminRegistration();
