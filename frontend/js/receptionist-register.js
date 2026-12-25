const form = document.getElementById("receptionistRegisterForm");
const alertBox = document.getElementById("alert");
const submitBtn = document.getElementById("receptionistRegisterBtn");
const fields = {
  full_name: document.getElementById("full_name"),
  email: document.getElementById("email"),
  phone: document.getElementById("phone"),
  password: document.getElementById("password"),
  confirm_password: document.getElementById("confirm_password"),
};

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(alertBox);
  Object.keys(fields).forEach((name) => {
    const error = document.getElementById(name + "Error");
    if (error) error.textContent = "";
  });

  let valid = true;
  if (fields.full_name.value.trim().length < 2) {
    document.getElementById("full_nameError").textContent = "Enter your full name.";
    valid = false;
  }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(fields.email.value.trim())) {
    document.getElementById("emailError").textContent = "Enter a valid email.";
    valid = false;
  }
  if (!/^[0-9+\-\s]{7,15}$/.test(fields.phone.value.trim())) {
    document.getElementById("phoneError").textContent = "Enter a valid phone number.";
    valid = false;
  }
  const password = fields.password.value;
  if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
    document.getElementById("passwordError").textContent = "Use at least 8 characters with a letter and digit.";
    valid = false;
  }
  if (fields.confirm_password.value !== password) {
    document.getElementById("confirm_passwordError").textContent = "Passwords do not match.";
    valid = false;
  }
  if (!valid) return;

  setLoading(submitBtn, true, "Create receptionist account");
  const result = await apiRequest("/api/auth/receptionist/register", {
    method: "POST",
    body: {
      full_name: fields.full_name.value.trim(),
      email: fields.email.value.trim(),
      phone: fields.phone.value.trim(),
      password,
    },
  });
  setLoading(submitBtn, false, "Create receptionist account");

  if (result.success) {
    showAlert(alertBox, "Receptionist account created. Redirecting to sign in...", "success");
    setTimeout(() => { window.location.href = "receptionist-login.html"; }, 1200);
  } else {
    showAlert(alertBox, result.error || "Receptionist registration failed.", "error");
  }
});
