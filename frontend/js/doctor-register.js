const form = document.getElementById("doctorRegisterForm");
const alertBox = document.getElementById("alert");
const submitBtn = document.getElementById("doctorRegisterBtn");
const ids = ["full_name", "email", "phone", "department_id", "specialization", "qualifications", "experience_years", "consultation_fee", "password", "confirm_password"];
const fields = Object.fromEntries(ids.map((id) => [id, document.getElementById(id)]));

async function loadDepartments() {
  const result = await apiRequest("/api/departments/public");
  if (!result.success) {
    showAlert(alertBox, result.error || "Could not load departments.", "error");
    return;
  }
  fields.department_id.innerHTML = '<option value="">Select department</option>' +
    result.data.map((department) => `<option value="${department.id}">${department.name}</option>`).join("");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(alertBox);
  ids.forEach((id) => {
    const error = document.getElementById(id + "Error");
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
  if (!fields.department_id.value) {
    document.getElementById("department_idError").textContent = "Select a department.";
    valid = false;
  }
  if (!fields.specialization.value.trim()) {
    document.getElementById("specializationError").textContent = "Enter specialization.";
    valid = false;
  }
  if (!fields.qualifications.value.trim()) {
    document.getElementById("qualificationsError").textContent = "Enter qualifications.";
    valid = false;
  }
  if (fields.experience_years.value === "" || Number(fields.experience_years.value) < 0) {
    document.getElementById("experience_yearsError").textContent = "Enter valid experience.";
    valid = false;
  }
  if (fields.consultation_fee.value === "" || Number(fields.consultation_fee.value) < 0) {
    document.getElementById("consultation_feeError").textContent = "Enter a valid fee.";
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

  setLoading(submitBtn, true, "Create doctor account");
  const result = await apiRequest("/api/auth/doctor/register", {
    method: "POST",
    body: {
      full_name: fields.full_name.value.trim(),
      email: fields.email.value.trim(),
      phone: fields.phone.value.trim(),
      department_id: Number(fields.department_id.value),
      specialization: fields.specialization.value.trim(),
      qualifications: fields.qualifications.value.trim(),
      experience_years: Number(fields.experience_years.value),
      consultation_fee: Number(fields.consultation_fee.value),
      password,
    },
  });
  setLoading(submitBtn, false, "Create doctor account");

  if (result.success) {
    showAlert(alertBox, "Doctor account created. Redirecting to sign in...", "success");
    setTimeout(() => { window.location.href = "doctor-login.html"; }, 1200);
  } else {
    showAlert(alertBox, result.error || "Doctor registration failed.", "error");
  }
});

loadDepartments();
