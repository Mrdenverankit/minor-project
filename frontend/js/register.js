// Registration page logic: validates every field in the browser, then calls the API.
// The backend repeats all checks, so this is only for faster feedback.
const form = document.getElementById("registerForm");
const alertBox = document.getElementById("alert");
const submitBtn = document.getElementById("registerBtn");

const fields = {
  full_name: document.getElementById("full_name"),
  gender: document.getElementById("gender"),
  date_of_birth: document.getElementById("date_of_birth"),
  email: document.getElementById("email"),
  phone: document.getElementById("phone"),
  password: document.getElementById("password"),
  confirm_password: document.getElementById("confirm_password"),
};

function setFieldError(name, message) {
  document.getElementById(name + "Error").textContent = message;
}

function validate() {
  let ok = true;
  Object.keys(fields).forEach((name) => setFieldError(name, ""));

  const v = (name) => fields[name].value.trim();

  if (v("full_name").length < 2) {
    setFieldError("full_name", "Enter your full name.");
    ok = false;
  }
  if (!v("gender")) {
    setFieldError("gender", "Select a gender.");
    ok = false;
  }
  if (!v("date_of_birth")) {
    setFieldError("date_of_birth", "Enter your date of birth.");
    ok = false;
  }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v("email"))) {
    setFieldError("email", "Enter a valid email address.");
    ok = false;
  }
  if (!/^[0-9+\-\s]{7,15}$/.test(v("phone"))) {
    setFieldError("phone", "Enter a valid phone number.");
    ok = false;
  }
  const pw = fields.password.value;
  if (pw.length < 8 || !/[A-Za-z]/.test(pw) || !/\d/.test(pw)) {
    setFieldError("password", "At least 8 characters, with a letter and a digit.");
    ok = false;
  }
  if (fields.confirm_password.value !== pw) {
    setFieldError("confirm_password", "Passwords do not match.");
    ok = false;
  }
  return ok;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(alertBox);
  if (!validate()) return;

  setLoading(submitBtn, true, "Create account");
  const result = await apiRequest("/api/auth/register", {
    method: "POST",
    body: {
      full_name: fields.full_name.value.trim(),
      gender: fields.gender.value,
      date_of_birth: fields.date_of_birth.value,
      email: fields.email.value.trim(),
      phone: fields.phone.value.trim(),
      password: fields.password.value,
    },
  });

  if (result.success) {
    showAlert(alertBox, "Account created. Redirecting to login...", "success");
    setTimeout(() => { window.location.href = "login.html"; }, 1200);
  } else {
    showAlert(alertBox, result.error || "Registration failed.", "error");
    setLoading(submitBtn, false, "Create account");
  }
});
