const MODULES = {
  departments: { title: "Departments", endpoint: "/api/departments", columns: [["name", "Department"], ["description", "About"]] },
  appointments: {
    title: "Appointments", endpoint: "/api/appointments",
    columns: [["appointment_code", "Code"], ["appointment_date", "Date"], ["appointment_time", "Time"], ["patient_name", "Patient"], ["doctor_name", "Doctor"], ["reason", "Reason"], ["status", "Status"]],
  },
  "medical-records": {
    title: "Medical Records", endpoint: "/api/medical-records",
    columns: [["visit_date", "Visit date"], ["patient_name", "Patient"], ["doctor_name", "Doctor"], ["diagnosis", "Diagnosis"], ["treatment", "Treatment"], ["prescribed_medicines", "Prescribed medicines"], ["notes", "Notes"]],
  },
  checkups: {
    title: "Reception | Patient Checkup", endpoint: "/api/checkups",
    columns: [["created_at", "Checked in"], ["patient_code", "Patient ID"], ["patient_name", "Patient"], ["doctor_name", "Doctor"], ["temperature_c", "Temp. °C"], ["systolic_bp", "Systolic"], ["diastolic_bp", "Diastolic"], ["pulse_bpm", "Pulse"], ["weight_kg", "Weight kg"], ["complaint", "Reason for visit"], ["reception_notes", "Reception notes"], ["prescribed_medicines", "Suggested medicines"], ["status", "Status"]],
  },
  laboratory: {
    title: "Laboratory", endpoint: "/api/laboratory",
    columns: [["requested_at", "Requested"], ["patient_name", "Patient"], ["doctor_name", "Doctor"], ["test_name", "Test"], ["price", "Price"], ["status", "Status"], ["result_summary", "Result"]],
  },
  pharmacy: {
    title: "Pharmacy & Inventory", endpoint: "/api/pharmacy",
    columns: [["name", "Medicine"], ["category", "Category"], ["unit_price", "Price"], ["stock", "In stock"], ["next_expiry", "Next expiry"]],
  },
  prescriptions: {
    title: "Prescriptions", endpoint: "/api/prescriptions",
    columns: [["prescription_code", "Code"], ["issued_date", "Issued"], ["patient_name", "Patient"], ["doctor_name", "Doctor"], ["medicines", "Medicines"], ["instructions", "Instructions"]],
  },
  billing: {
    title: "Billing", endpoint: "/api/billing",
    columns: [["bill_number", "Bill"], ["created_at", "Date"], ["patient_name", "Patient"], ["item_details", "Items / medicines"], ["total_amount", "Total"], ["paid_amount", "Paid"], ["payment_modes", "Payment mode(s)"], ["status", "Status"]],
  },
  emergency: {
    title: "Emergency Cases", endpoint: "/api/emergency",
    columns: [["case_number", "Case"], ["arrived_at", "Arrived"], ["patient_name", "Patient"], ["priority", "Priority"], ["complaint", "Complaint"], ["doctor_name", "Doctor"], ["status", "Status"]],
  },
};

const NAV = {
  admin: [["Dashboard", "admin-dashboard.html"], ["Patients", "patients.html"], ["Create Admin", "admin-register.html"], ["Doctors", "doctors.html"], ["Departments", "departments.html"], ["Appointments", "appointments.html"], ["Billing", "billing.html"], ["Laboratory", "laboratory.html"], ["Pharmacy", "pharmacy.html"], ["Emergency", "emergency.html"], ["Reports", "reports.html"]],
  receptionist: [["Dashboard", "receptionist-dashboard.html"], ["Reception", "checkups.html"], ["Patients", "patients.html"], ["Doctors", "doctors.html"], ["Departments", "departments.html"], ["Appointments", "appointments.html"], ["Billing", "billing.html"], ["Laboratory", "laboratory.html"], ["Pharmacy", "pharmacy.html"], ["Emergency", "emergency.html"]],
  doctor: [["Dashboard", "doctor-dashboard.html"], ["Checkup Queue", "checkups.html"], ["Appointments", "appointments.html"], ["Patients", "patients.html"], ["Departments", "departments.html"], ["Medical Records", "medical-records.html"], ["Prescriptions", "prescriptions.html"], ["Laboratory", "laboratory.html"], ["Pharmacy", "pharmacy.html"], ["Billing", "billing.html"]],
  patient: [["Dashboard", "patient-dashboard.html"], ["Find Doctors", "doctors.html"], ["Departments", "departments.html"], ["My Appointments", "appointments.html"], ["Medical Records", "medical-records.html"], ["Prescriptions", "prescriptions.html"], ["Billing", "billing.html"], ["Pharmacy", "pharmacy.html"]],
};

const ROLES = {
  departments: ["admin", "receptionist", "doctor", "patient"],
  appointments: ["admin", "receptionist", "doctor", "patient"],
  "medical-records": ["admin", "receptionist", "doctor", "patient"],
  checkups: ["receptionist", "doctor"],
  laboratory: ["admin", "receptionist", "doctor", "patient"],
  pharmacy: ["admin", "receptionist", "doctor", "patient"],
  prescriptions: ["admin", "receptionist", "doctor", "patient"],
  billing: ["admin", "receptionist", "doctor", "patient"],
  emergency: ["admin", "receptionist", "doctor"],
  reports: ["admin", "receptionist"],
};

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
}

function field(name, label, type = "text", required = false, options = null, full = false, attributes = "") {
  const cls = full ? ' class="full"' : "";
  const req = required ? " required" : "";
  if (options) {
    return `<div${cls}><label for="${name}">${esc(label)}${required ? " *" : ""}</label><select id="${name}" name="${name}"${req}><option value="">Select</option>${options.map((item) => `<option value="${esc(item.value)}">${esc(item.label)}</option>`).join("")}</select></div>`;
  }
  if (type === "textarea") {
    return `<div${cls}><label for="${name}">${esc(label)}${required ? " *" : ""}</label><textarea id="${name}" name="${name}"${req}></textarea></div>`;
  }
  return `<div${cls}><label for="${name}">${esc(label)}${required ? " *" : ""}</label><input id="${name}" name="${name}" type="${type}"${req}${attributes ? " " + attributes : ""}></div>`;
}

function inputOptions(rows, key, label) {
  return rows.map((row) => ({ value: row[key], label: row[label] }));
}

function patientPicker(label, required = true) {
  return `<div class="patient-picker">
    <label for="patientSearch">${esc(label)}${required ? " *" : ""}</label>
    <input id="patientSearch" type="search" list="patientSuggestions" autocomplete="off"
      placeholder="Choose patient by name, patient code, and phone" ${required ? 'data-patient-required="true" required' : ""}>
    <datalist id="patientSuggestions"></datalist>
    <input id="patient_id" name="patient_id" type="hidden">
    <small class="inline-note">Choose the matching patient code and phone to avoid selecting another patient with the same name.</small>
  </div>`;
}

function patientSuggestionLabel(patient) {
  return [patient.full_name, patient.patient_code, patient.phone || "No phone on file"]
    .filter(Boolean)
    .join(" — ");
}

function renderPatientSuggestions(rows) {
  const suggestions = document.getElementById("patientSuggestions");
  if (!suggestions) return;
  suggestions.replaceChildren();
  for (const patient of rows) {
    const option = document.createElement("option");
    option.value = patientSuggestionLabel(patient);
    suggestions.appendChild(option);
  }
}

function selectPatientSuggestion(patient) {
  const patientId = document.getElementById("patient_id");
  if (!patientId) return;
  patientId.value = patient ? String(patient.id) : "";
  patientId.dispatchEvent(new Event("change", { bubbles: true }));
  if (patient && moduleName === "emergency") {
    document.getElementById("patient_name").value = patient.full_name || "";
    document.getElementById("contact_phone").value = patient.phone || "";
    if (patient.gender) document.getElementById("gender").value = patient.gender;
    if (patient.date_of_birth) {
      const birthDate = new Date(`${patient.date_of_birth}T00:00:00`);
      if (!Number.isNaN(birthDate.getTime())) {
        const now = new Date();
        let age = now.getFullYear() - birthDate.getFullYear();
        if (now < new Date(now.getFullYear(), birthDate.getMonth(), birthDate.getDate())) age -= 1;
        document.getElementById("age").value = String(age);
      }
    }
  }
}

function setupPatientPicker() {
  const search = document.getElementById("patientSearch");
  if (!search) return;
  renderPatientSuggestions(patientCatalog);
  search.addEventListener("input", () => {
    const sequence = ++patientSearchSequence;
    clearTimeout(patientSearchTimer);
    const matched = patientCatalog.find(
      (patient) => patientSuggestionLabel(patient) === search.value
    );
    selectPatientSuggestion(matched);
    if (matched) return;

    const term = search.value.trim();
    if (term.length < 2) return;
    patientSearchTimer = setTimeout(async () => {
      const result = await apiRequest(`/api/patients?q=${encodeURIComponent(term)}`);
      if (sequence !== patientSearchSequence) return;
      if (!result.success) {
        showAlert(alertBox, result.error || "Could not search patients.", "error");
        return;
      }
      patientCatalog = result.data;
      renderPatientSuggestions(patientCatalog);
      const selected = patientCatalog.find(
        (patient) => patientSuggestionLabel(patient) === search.value
      );
      if (selected) selectPatientSuggestion(selected);
    }, 250);
  });
}

function updateMedicineSelection(input) {
  const medicine = medicineCatalog.find(
    (item) => item.name.toLowerCase() === input.value.trim().toLowerCase()
  );
  const row = input.closest(".medicine-row");
  if (!row) {
    if (medicine && moduleName === "pharmacy") {
      document.getElementById("category").value = medicine.category || "";
      document.getElementById("unit_price").value = medicine.unit_price ?? "";
    }
    return;
  }

  const medicineId = row.querySelector('[name="medicine_id"]');
  medicineId.value = medicine ? String(medicine.id) : "";

  if (row.classList.contains("bill-item-row")) {
    const itemType = row.querySelector('[name="item_type"]');
    const description = row.querySelector('[name="description"]');
    const unitPrice = row.querySelector('[name="unit_price"]');
    input.required = itemType.value === "Medicine";
    if (medicine) {
      itemType.value = "Medicine";
      input.required = true;
      description.value = medicine.name;
      unitPrice.value = medicine.unit_price ?? "";
    } else if (itemType.value === "Medicine") {
      description.value = "";
      unitPrice.value = "";
    }
    return;
  }

  row.querySelectorAll('[name="dosage"], [name="frequency"], [name="duration_days"], [name="quantity"]')
    .forEach((detail) => { detail.required = Boolean(medicine); });
}

function setupMedicineSuggestions() {
  const fields = document.getElementById("formFields");
  const handleMedicineInput = (event) => {
    if (event.target.name === "medicine_name" ||
        (moduleName === "pharmacy" && event.target.id === "name")) {
      updateMedicineSelection(event.target);
    }
  };
  fields.oninput = handleMedicineInput;
  fields.onchange = handleMedicineInput;
}

function checkupOptions(rows) {
  return rows.map((row) => ({
    value: row.id,
    label: `${row.patient_name} - ${row.complaint || row.reason || "Checkup"}`,
  }));
}

function medicineSuggestionsList() {
  return `<datalist id="medicineSuggestions">${medicineCatalog
    .map((medicine) => `<option value="${esc(medicine.name)}"></option>`)
    .join("")}</datalist>`;
}

function medicineEditor(required = true) {
  const requiredAttribute = required ? " required" : "";
  return `<div class="full medicine-editor"><label>Medicines${required ? " *" : " (optional)"}</label>
    ${medicineSuggestionsList()}
    <div id="medicineRows" class="medicine-rows">
      <div class="medicine-row">
        <input name="medicine_name" type="search" list="medicineSuggestions" autocomplete="off" placeholder="Medicine name"${requiredAttribute}>
        <input name="medicine_id" type="hidden">
        <input name="dosage" type="text" placeholder="Dosage (e.g. 500 mg)" aria-label="Dosage"${requiredAttribute}>
        <input name="frequency" type="text" placeholder="Frequency (e.g. Twice daily)" aria-label="Frequency"${requiredAttribute}>
        <input name="duration_days" type="number" min="1" max="3650" placeholder="Days" aria-label="Duration in days"${requiredAttribute}>
        <input name="quantity" type="number" min="1" placeholder="Quantity" aria-label="Quantity"${requiredAttribute}>
        <button type="button" class="btn-action medicine-remove" aria-label="Remove medicine">Remove</button>
      </div>
    </div>
    <button type="button" class="btn-small" id="addMedicineBtn">+ Add another medicine</button>
  </div>`;
}

function billItemEditor() {
  return `<div class="full medicine-editor"><label>Bill items *</label>
    ${medicineSuggestionsList()}
    <div id="billItemRows" class="medicine-rows">
      <div class="medicine-row bill-item-row">
        <select name="item_type" required aria-label="Charge type"><option value="">Type</option><option>Consultation</option><option>Laboratory</option><option>Medicine</option><option>Other</option></select>
        <input name="medicine_name" type="search" list="medicineSuggestions" autocomplete="off" placeholder="Medicine name" aria-label="Medicine name">
        <input name="medicine_id" type="hidden">
        <input name="description" type="text" required placeholder="Description" aria-label="Description">
        <input name="quantity" type="number" required min="1" placeholder="Quantity" aria-label="Quantity">
        <input name="unit_price" type="number" required min="0" step="0.01" placeholder="Unit price (₹)" aria-label="Unit price">
        <button type="button" class="btn-action bill-remove" aria-label="Remove bill item">Remove</button>
      </div>
    </div>
    <button type="button" class="btn-small" id="addBillItemBtn">+ Add another item</button>
  </div>`;
}

function displayValue(key, value) {
  if (value === null || value === undefined || value === "") return "-";
  if (["price", "unit_price", "total_amount", "paid_amount", "revenue"].includes(key)) {
    return "₹" + Number(value).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  return String(value);
}

let moduleName;
let currentRole;
let currentRows = [];
let checkupsForDoctor = [];
let medicineCatalog = [];
let patientCatalog = [];
let patientSearchTimer;
let patientSearchSequence = 0;
let appointmentsForReception = [];
const alertBox = document.getElementById("alert");
const form = document.getElementById("moduleForm");

function renderNav() {
  const current = location.pathname.split("/").pop();
  const sidebar = document.getElementById("sidebar");
  sidebar.innerHTML = '<div class="brand-name"><img class="sidebar-logo" src="assets/hms-logo.svg" alt="">HMS<button class="sidebar-close" type="button" aria-label="Close menu">&times;</button></div>' +
    NAV[currentRole].map(([label, href]) =>
      `<a href="${esc(href)}" class="${href === current ? "active" : ""}">${esc(label)}</a>`).join("");
  sidebar.querySelector(".sidebar-close").addEventListener("click", () => sidebar.classList.remove("open"));
  document.addEventListener("click", (event) => {
    if (window.innerWidth <= 900 && sidebar.classList.contains("open") &&
        !sidebar.contains(event.target) && !event.target.closest(".menu-btn")) {
      sidebar.classList.remove("open");
    }
  });
}

async function loadOptions(endpoint, key, label) {
  const result = await apiRequest(endpoint);
  if (!result.success) throw new Error(result.error || `Could not load ${label}.`);
  return inputOptions(result.data, key, label);
}

async function makeFields() {
  patientCatalog = [];
  if (currentRole !== "patient") {
    const patientResult = await apiRequest("/api/patients");
    if (!patientResult.success) throw new Error(patientResult.error || "Could not load patients.");
    patientCatalog = patientResult.data;
  }
  const doctorOptions = await loadOptions("/api/doctors", "id", "full_name");
  const needsMedicineCatalog = ["prescriptions", "billing", "pharmacy"].includes(moduleName) ||
    (moduleName === "checkups" && currentRole === "doctor");
  medicineCatalog = [];
  if (needsMedicineCatalog) {
    const pharmacyResult = await apiRequest("/api/pharmacy");
    if (!pharmacyResult.success) throw new Error(pharmacyResult.error || "Could not load medicines.");
    medicineCatalog = pharmacyResult.data;
  }
  const testOptions = moduleName === "laboratory" ? await loadOptions("/api/laboratory/tests", "id", "test_name") : null;
  const patientField = currentRole === "patient" ? "" : patientPicker("Patient");
  const optionalPatientField = currentRole === "patient" ? "" : patientPicker("Patient (optional)", false);
  let checkupField = "";
  let checkupAppointmentField = "";
  if (moduleName === "checkups" && currentRole === "receptionist") {
    const appointmentsResult = await apiRequest("/api/appointments");
    if (!appointmentsResult.success) throw new Error(appointmentsResult.error || "Could not load appointments.");
    appointmentsForReception = appointmentsResult.data;
    checkupAppointmentField = field(
      "appointment_id",
      "Matching appointment (optional)",
      "select",
      false,
      [{ value: "", label: "Walk-in / no linked appointment" }],
    );
  }
  if (moduleName === "checkups" && currentRole === "doctor") {
    const checkupsResult = await apiRequest("/api/checkups");
    if (!checkupsResult.success) throw new Error(checkupsResult.error || "Could not load the checkup queue.");
    checkupsForDoctor = checkupsResult.data;
    checkupField = field(
      "checkup_id",
      "Patient checkup",
      "select",
      true,
      checkupOptions(checkupsForDoctor),
    );
  }

  const definitions = {
    appointments: () => `${patientField}${field("doctor_id", "Doctor", "select", true, doctorOptions)}${field("appointment_date", "Date", "date", true, null, false, 'min=""')}${field("appointment_time", "Available time", "select", true, [{ value: "", label: "Select doctor and date" }])}${field("reason", "Reason")}`,
    "medical-records": () => `${patientField}${field("appointment_id", "Appointment ID")}${field("visit_date", "Visit date", "date", true)}${field("diagnosis", "Diagnosis", "text", true)}${field("treatment", "Treatment", "textarea", false, null, true)}${field("notes", "Notes", "textarea", false, null, true)}`,
    checkups: () => currentRole === "doctor"
      ? `${checkupField}${field("diagnosis", "Diagnosis", "text", true)}${field("treatment", "Treatment / advice", "textarea", false, null, true)}${field("notes", "Clinical notes", "textarea", false, null, true)}${medicineEditor(false)}${field("instructions", "Prescription instructions", "textarea", false, null, true)}`
      : `${optionalPatientField}${field("manual_patient_name", "Or enter patient name manually", "text")}${field("manual_patient_phone", "Manual patient phone", "tel")}${field("doctor_id", "Refer to doctor", "select", true, doctorOptions)}${checkupAppointmentField}${field("temperature_c", "Temperature (°C)", "number")}${field("systolic_bp", "Blood pressure - systolic", "number")}${field("diastolic_bp", "Blood pressure - diastolic", "number")}${field("pulse_bpm", "Pulse (bpm)", "number")}${field("weight_kg", "Weight (kg)", "number")}${field("complaint", "Reason for visit", "textarea", true, null, true)}${field("reception_notes", "Reception notes", "textarea", false, null, true)}`,
    laboratory: () => `${patientField}${field("lab_test_id", "Laboratory test", "select", true, testOptions)}`,
    pharmacy: () => `${medicineSuggestionsList()}${field("name", "Medicine name", "text", true, null, false, 'list="medicineSuggestions" autocomplete="off"')}${field("category", "Category", "text", true)}${field("unit_price", "Unit price (₹)", "number", true)}${field("quantity", "Stock quantity", "number", true)}${field("batch_number", "Batch number", "text", true)}${field("expiry_date", "Expiry date", "date", true)}`,
    prescriptions: () => `${patientField}${medicineEditor(true)}${field("issued_date", "Issue date", "date", true, null, false, `min="${localDateString()}"`)}${field("instructions", "Instructions", "textarea", false, null, true)}`,
    billing: () => `${patientPicker("Patient")}${field("appointment_id", "Appointment ID")}${billItemEditor()}${field("tax_amount", "Tax (₹)", "number")}${field("discount_amount", "Discount (₹)", "number")}`,
    emergency: () => `${field("patient_name", "Patient name", "text", true)}${optionalPatientField}${field("age", "Age", "number")}${field("gender", "Gender", "select", false, ["Male", "Female", "Other"].map((x) => ({ value: x, label: x })))}${field("contact_phone", "Contact phone", "tel", true)}${field("priority", "Priority", "select", true, ["Critical", "High", "Medium", "Low"].map((x) => ({ value: x, label: x })))}${field("assigned_doctor_id", "Assigned doctor", "select", false, [{ value: "", label: "Unassigned" }, ...doctorOptions])}${field("complaint", "Complaint", "text", true, null, true)}`,
  };
  return definitions[moduleName] ? definitions[moduleName]() : "";
}

function actionCell(row) {
  if (moduleName === "appointments") {
    let statuses = [];
    if (row.status === "Pending") statuses = currentRole === "doctor" ? ["Approved", "Rejected"] : currentRole === "patient" ? ["Cancelled"] : ["Approved", "Rejected", "Cancelled"];
    if (row.status === "Approved") statuses = currentRole === "doctor" ? ["Completed", "No-Show"] : currentRole === "patient" ? ["Cancelled"] : ["Completed", "Cancelled", "No-Show"];
    return statuses.length ? `<div class="table-actions">${statuses.map((status) => `<button class="btn-action" data-status="${esc(status)}" data-id="${row.id}">${esc(status)}</button>`).join("")}</div>` : "-";
  }
  if (moduleName === "laboratory" && ["admin", "receptionist"].includes(currentRole)) {
    const statuses = ["Requested", "Sample Collected", "In Progress", "Completed", "Cancelled"];
    return `<div class="table-actions"><select aria-label="Report status" data-lab-status="${row.id}">${statuses.map((s) => `<option${s === row.status ? " selected" : ""}>${esc(s)}</option>`).join("")}</select><button class="btn-action" data-lab-save="${row.id}">Update</button></div>`;
  }
  if (moduleName === "checkups" && currentRole === "doctor") {
    const statuses = ["Waiting", "In Consultation", "Completed"];
    return `<div class="table-actions"><select aria-label="Checkup status" data-checkup-status="${row.id}">${statuses.map((status) => `<option${status === row.status ? " selected" : ""}>${esc(status)}</option>`).join("")}</select><button class="btn-action" data-checkup-save="${row.id}">Save status</button><button class="btn-action" data-checkup-edit="${row.id}">Edit advice</button></div>`;
  }
  if (moduleName === "billing" && ["admin", "receptionist", "doctor", "patient"].includes(currentRole)) {
    const paymentAction = currentRole === "receptionist"
      ? `<button class="btn-action" data-bill-payments="${row.id}">Payments / mode</button>`
      : "";
    return `<div class="table-actions"><button class="btn-action" data-bill-items="${row.id}">Items / medicines</button>${paymentAction}</div>`;
  }
  if (moduleName === "emergency" && ["admin", "receptionist"].includes(currentRole)) {
    const statuses = ["Open", "Under Treatment", "Discharged", "Transferred"];
    return `<div class="table-actions"><select aria-label="Case status" data-case-status="${row.id}">${statuses.map((s) => `<option${s === row.status ? " selected" : ""}>${esc(s)}</option>`).join("")}</select><button class="btn-action" data-case-save="${row.id}">Update</button></div>`;
  }
  return "-";
}

function renderRows(rows) {
  currentRows = rows;
  const columns = MODULES[moduleName].columns;
  const hasActions = ["appointments", "laboratory", "billing", "emergency"].includes(moduleName) ||
    (moduleName === "checkups" && currentRole === "doctor");
  const columnCount = columns.length + (hasActions ? 1 : 0);
  const header = columns.map(([, label]) => `<th>${esc(label)}</th>`).join("") +
    (hasActions ? "<th>Actions</th>" : "");
  document.getElementById("tableHead").innerHTML = `<tr>${header}</tr>`;
  const body = rows.length ? rows.map((row) =>
    `<tr>${columns.map(([key]) => `<td>${esc(displayValue(key, row[key]))}</td>`).join("")}` +
    (hasActions ? `<td>${actionCell(row)}</td>` : "") + "</tr>"
  ).join("") : `<tr><td class="empty" colspan="${columnCount}">No records to show yet.</td></tr>`;
  document.getElementById("tableBody").innerHTML = body;
}

function syncCheckupOptions(rows) {
  const select = document.getElementById("checkup_id");
  if (!select) return;
  const selectedId = select.value;
  select.innerHTML = '<option value="">Select</option>' +
    checkupOptions(rows).map((option) =>
      `<option value="${esc(option.value)}">${esc(option.label)}</option>`
    ).join("");
  if (rows.some((row) => String(row.id) === selectedId)) {
    select.value = selectedId;
  }
}

async function loadRows() {
  const result = await apiRequest(MODULES[moduleName].endpoint);
  if (!result.success) {
    const hasActions = ["appointments", "laboratory", "billing", "emergency"].includes(moduleName) ||
      (moduleName === "checkups" && currentRole === "doctor");
    const columnCount = MODULES[moduleName].columns.length + (hasActions ? 1 : 0);
    document.getElementById("tableBody").innerHTML =
      `<tr><td class="empty" colspan="${columnCount}">${esc(result.error || "Could not load data.")}</td></tr>`;
    return;
  }
  if (moduleName === "checkups" && currentRole === "doctor") {
    checkupsForDoctor = result.data;
    syncCheckupOptions(checkupsForDoctor);
  }
  renderRows(result.data);
}

function localDateString(date = new Date()) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function configureAppointmentInputs() {
  if (moduleName !== "appointments") return;
  const dateInput = document.getElementById("appointment_date");
  const timeInput = document.getElementById("appointment_time");
  const doctorInput = document.getElementById("doctor_id");
  if (!dateInput || !timeInput || !doctorInput) return;

  const today = localDateString();
  dateInput.min = today;

  const updateTimeOptions = async () => {
    if (dateInput.value === today) {
      const now = new Date();
      timeInput.min = "";
    }
    timeInput.innerHTML = '<option value="">Loading available times...</option>';
    timeInput.disabled = true;
    if (!doctorInput.value || !dateInput.value) {
      timeInput.innerHTML = '<option value="">Select doctor and date</option>';
      timeInput.disabled = false;
      return;
    }
    const result = await apiRequest(`/api/appointments/availability?doctor_id=${encodeURIComponent(doctorInput.value)}&date=${encodeURIComponent(dateInput.value)}`);
    if (!result.success) {
      timeInput.innerHTML = '<option value="">No available time</option>';
      showAlert(alertBox, result.error || "Could not load doctor availability.", "error");
      timeInput.disabled = false;
      return;
    }
    timeInput.innerHTML = result.data.length
      ? '<option value="">Select time</option>' + result.data.map((slot) => `<option value="${esc(slot.value)}">${esc(slot.label)}</option>`).join("")
      : '<option value="">No available time</option>';
    timeInput.disabled = false;
  };

  dateInput.addEventListener("change", updateTimeOptions);
  doctorInput.addEventListener("change", updateTimeOptions);
  updateTimeOptions();
}

function setupForm() {
  const formPanel = document.getElementById("formPanel");
  const canCreate = {
    appointments: ["admin", "receptionist", "patient"],
    "medical-records": ["doctor"],
    checkups: ["receptionist", "doctor"],
    laboratory: ["doctor"],
    pharmacy: ["admin", "receptionist"],
    prescriptions: ["doctor"],
    billing: ["admin", "receptionist", "doctor"],
    emergency: ["admin", "receptionist"],
  };
  const hasForm = Boolean(canCreate[moduleName] && canCreate[moduleName].includes(currentRole));
  formPanel.hidden = !hasForm;
  if (!hasForm) return;
  return makeFields().then((html) => {
    document.getElementById("formFields").innerHTML = html;
    setupPatientPicker();
    setupMedicineSuggestions();
    configureAppointmentInputs();
    if (moduleName === "emergency") {
      document.getElementById("patient_name").addEventListener("input", () => {
        const patientSearch = document.getElementById("patientSearch");
        const patientId = document.getElementById("patient_id");
        if (patientSearch.value !== document.getElementById("patient_name").value) {
          patientSearch.value = "";
          patientId.value = "";
        }
      });
    }
    if (moduleName === "checkups" && currentRole === "receptionist") {
      const patientSelect = document.getElementById("patient_id");
      const manualName = document.getElementById("manual_patient_name");
      const manualPhone = document.getElementById("manual_patient_phone");
      const doctorSelect = document.getElementById("doctor_id");
      const appointmentSelect = document.getElementById("appointment_id");
      const updateAppointmentOptions = () => {
        const patientId = patientSelect.value;
        const doctorId = doctorSelect.value;
        const manualEntry = Boolean(manualName.value.trim());
        const matchingAppointments = appointmentsForReception.filter((appointment) =>
          patientId &&
          String(appointment.patient_id) === String(patientId) &&
          String(appointment.doctor_id) === String(doctorId) &&
          ["Pending", "Approved"].includes(appointment.status)
        );
        appointmentSelect.innerHTML =
          '<option value="">Walk-in / no linked appointment</option>' +
          matchingAppointments.map((appointment) => {
            const date = String(appointment.appointment_date).slice(0, 10);
            const time = String(appointment.appointment_time).slice(0, 5);
            return `<option value="${esc(appointment.id)}">${esc(date)} ${esc(time)} - ${esc(appointment.doctor_name)} (${esc(appointment.status)})</option>`;
          }).join("");
        appointmentSelect.disabled = manualEntry || !patientId || !doctorId || !matchingAppointments.length;
      };
      if (patientSelect && manualName) {
        patientSelect.addEventListener("change", () => {
          if (patientSelect.value) {
            manualName.value = "";
            if (manualPhone) manualPhone.value = "";
          }
          updateAppointmentOptions();
        });
        manualName.addEventListener("input", () => {
          if (manualName.value.trim()) {
            patientSelect.value = "";
            document.getElementById("patientSearch").value = "";
          }
          updateAppointmentOptions();
        });
        doctorSelect.addEventListener("change", updateAppointmentOptions);
        updateAppointmentOptions();
      }
    }
    const addMedicine = document.getElementById("addMedicineBtn");
    if (addMedicine) {
      const medicineRows = document.getElementById("medicineRows");
      addMedicine.addEventListener("click", () => {
        const firstRow = document.querySelector(".medicine-row");
        if (!firstRow) return;
        const row = firstRow.cloneNode(true);
        row.querySelectorAll("input, select").forEach((input) => { input.value = ""; });
        if (moduleName === "checkups" && currentRole === "doctor") {
          row.querySelectorAll("input").forEach((input) => { input.required = false; });
        }
        document.getElementById("medicineRows").appendChild(row);
      });
      medicineRows.addEventListener("click", (event) => {
        if (!event.target.classList.contains("medicine-remove")) return;
        const rows = document.querySelectorAll("#medicineRows .medicine-row");
        if (rows.length > 1) event.target.closest(".medicine-row").remove();
      });
    }
    const addBillItem = document.getElementById("addBillItemBtn");
    if (addBillItem) {
      const billRows = document.getElementById("billItemRows");
      billRows.addEventListener("change", (event) => {
        const row = event.target.closest(".bill-item-row");
        if (!row) return;
        const itemType = row.querySelector('[name="item_type"]');
        const medicineName = row.querySelector('[name="medicine_name"]');
        const medicineId = row.querySelector('[name="medicine_id"]');
        if (event.target === itemType) {
          const isMedicine = itemType.value === "Medicine";
          medicineName.required = isMedicine;
          if (!isMedicine && (medicineName.value || medicineId.value)) {
            medicineName.value = "";
            medicineId.value = "";
            row.querySelector('[name="description"]').value = "";
            row.querySelector('[name="unit_price"]').value = "";
          }
        }
      });
      addBillItem.addEventListener("click", () => {
        const firstRow = document.querySelector(".bill-item-row");
        if (!firstRow) return;
        const row = firstRow.cloneNode(true);
        row.querySelectorAll("input, select").forEach((input) => { input.value = ""; });
        const medicineName = row.querySelector('[name="medicine_name"]');
        if (medicineName) medicineName.required = false;
        document.getElementById("billItemRows").appendChild(row);
      });
      document.getElementById("billItemRows").addEventListener("click", (event) => {
        if (!event.target.classList.contains("bill-remove")) return;
        const rows = document.querySelectorAll("#billItemRows .bill-item-row");
        if (rows.length > 1) event.target.closest(".bill-item-row").remove();
      });
    }
    if (moduleName === "checkups" && currentRole === "doctor") {
      document.getElementById("saveBtn").textContent = "Save diagnosis & prescription";
      document.getElementById("checkup_id").addEventListener("change", (event) => {
        const checkup = checkupsForDoctor.find((row) => String(row.id) === event.target.value);
        document.getElementById("diagnosis").value = checkup?.diagnosis || "";
        document.getElementById("treatment").value = checkup?.treatment || "";
        document.getElementById("notes").value = checkup?.notes || "";
        document.getElementById("saveBtn").textContent = checkup?.medical_record_id
          ? "Update advice"
          : "Save diagnosis & prescription";
      });
    } else if (moduleName === "checkups" && currentRole === "receptionist") {
      document.getElementById("saveBtn").textContent = "Send to doctor";
    }
    if (moduleName === "prescriptions") {
      document.getElementById("issued_date").value = localDateString();
      document.getElementById("issued_date").min = localDateString();
    }
  }).catch((error) => showAlert(alertBox, error.message, "error"));
}

if (form) form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(alertBox);
  const submit = document.getElementById("saveBtn");
  const values = Object.fromEntries(new FormData(form).entries());
  const patientSearch = document.getElementById("patientSearch");
  if (patientSearch?.dataset.patientRequired === "true" && !values.patient_id) {
    showAlert(alertBox, "Choose a patient from the suggestions.", "error");
    return;
  }
  if (moduleName === "appointments") {
    const today = localDateString();
    if (values.appointment_date < today) {
      showAlert(alertBox, "Appointment date cannot be in the past.", "error");
      return;
    }
    if (values.appointment_date === today) {
      const now = new Date();
      const nowMinute = new Date(now.getFullYear(), now.getMonth(), now.getDate(), now.getHours(), now.getMinutes(), 0, 0);
      const selected = new Date(`${values.appointment_date}T${values.appointment_time}:00`);
      if (selected < nowMinute) {
        showAlert(alertBox, "Appointment time cannot be in the past.", "error");
        return;
      }
    }
  }
  setLoading(submit, true, "Save");
  if (moduleName === "checkups" && currentRole === "doctor") {
    const checkup = checkupsForDoctor.find((row) => String(row.id) === String(values.checkup_id));
    if (!checkup) {
      setLoading(submit, false, "Send to doctor");
      showAlert(alertBox, "Select a patient checkup.", "error");
      return;
    }

    const recordPath = checkup.medical_record_id
      ? `/api/medical-records/${checkup.medical_record_id}`
      : "/api/medical-records";
    const recordResult = await apiRequest(recordPath, {
      method: checkup.medical_record_id ? "PATCH" : "POST",
      body: {
        patient_id: checkup.patient_id,
        appointment_id: checkup.appointment_id || null,
        checkup_id: checkup.id,
        visit_date: localDateString(),
        diagnosis: values.diagnosis,
        treatment: values.treatment,
        notes: values.notes,
      },
    });
    if (!recordResult.success) {
      setLoading(submit, false, "Send to doctor");
      showAlert(alertBox, recordResult.error || "Could not save the diagnosis.", "error");
      return;
    }

    const medicineRows = Array.from(document.querySelectorAll("#medicineRows .medicine-row"));
    const medicines = medicineRows.map((row) => ({
      medicine_id: row.querySelector('[name="medicine_id"]').value,
      dosage: row.querySelector('[name="dosage"]').value,
      frequency: row.querySelector('[name="frequency"]').value,
      duration_days: row.querySelector('[name="duration_days"]').value,
      quantity: row.querySelector('[name="quantity"]').value,
    })).filter((item) => item.medicine_id);
    if (medicines.length) {
      const prescriptionResult = await apiRequest("/api/prescriptions", {
        method: "POST",
        body: {
          patient_id: checkup.patient_id,
          issued_date: localDateString(),
          medical_record_id: checkup.medical_record_id || recordResult.data.id,
          instructions: values.instructions,
          medicines,
        },
      });
      if (!prescriptionResult.success) {
        setLoading(submit, false, "Send to doctor");
        showAlert(alertBox, prescriptionResult.error || "Diagnosis saved, but prescription failed.", "error");
        return;
      }
    }

    setLoading(submit, false, "Save");
    form.reset();
    await setupForm();
    await loadRows();
    return;
  }

  let body = values;
  let endpoint = MODULES[moduleName].endpoint;
  if (moduleName === "prescriptions") {
    body.medicines = Array.from(document.querySelectorAll("#medicineRows .medicine-row")).map((row) => ({
      medicine_id: row.querySelector('[name="medicine_id"]').value,
      dosage: row.querySelector('[name="dosage"]').value,
      frequency: row.querySelector('[name="frequency"]').value,
      duration_days: row.querySelector('[name="duration_days"]').value,
      quantity: row.querySelector('[name="quantity"]').value,
    })).filter((item) => item.medicine_id);
  }
  if (moduleName === "billing") {
    body.items = Array.from(document.querySelectorAll("#billItemRows .bill-item-row")).map((row) => ({
      item_type: row.querySelector('[name="item_type"]').value,
      medicine_id: row.querySelector('[name="medicine_id"]').value,
      description: row.querySelector('[name="description"]').value,
      quantity: row.querySelector('[name="quantity"]').value,
      unit_price: row.querySelector('[name="unit_price"]').value,
    })).filter((item) => item.description);
    const medicineItems = body.items.filter((item) => item.item_type === "Medicine");
    if (medicineItems.some((item) => !item.medicine_id)) {
      setLoading(submit, false, "Save");
      showAlert(alertBox, "Select a medicine name for every Medicine bill item.", "error");
      return;
    }
  }
  const result = await apiRequest(endpoint, { method: "POST", body });
  setLoading(submit, false, "Save");
  if (!result.success) {
    showAlert(alertBox, result.error || "Could not save this record.", "error");
    return;
  }
  showAlert(alertBox, result.data.message || "Saved.", "success");
  form.reset();
  if (moduleName === "prescriptions") {
    document.getElementById("issued_date").value = localDateString();
    document.getElementById("issued_date").min = localDateString();
  }
  if (moduleName === "appointments") await setupForm();
  await loadRows();
});

document.getElementById("tableBody").addEventListener("click", async (event) => {
  const target = event.target;
  if (target.dataset.status) {
    await submitAction(`/api/appointments/${target.dataset.id}`, "PATCH", { status: target.dataset.status });
  } else if (target.dataset.labSave) {
    const id = target.dataset.labSave;
    const row = currentRows.find((item) => String(item.id) === id);
    const result_summary = row && row.result_summary ? row.result_summary : "";
    const updated = prompt("Enter the result summary (leave blank if not available):", result_summary);
    if (updated !== null) await submitAction(`/api/laboratory/${id}`, "PATCH", {
      status: document.querySelector(`[data-lab-status="${id}"]`).value,
      result_summary: updated,
    });
  } else if (target.dataset.caseSave) {
    const id = target.dataset.caseSave;
    await submitAction(`/api/emergency/${id}`, "PATCH", {
      status: document.querySelector(`[data-case-status="${id}"]`).value,
      assigned_doctor_id: currentRows.find((row) => String(row.id) === id)?.assigned_doctor_id || "",
    });
  } else if (target.dataset.checkupSave) {
    const id = target.dataset.checkupSave;
    await submitAction(`/api/checkups/${id}`, "PATCH", {
      status: document.querySelector(`[data-checkup-status="${id}"]`).value,
    });
  } else if (target.dataset.checkupEdit) {
    const checkup = checkupsForDoctor.find((row) => String(row.id) === target.dataset.checkupEdit);
    if (!checkup) {
      showAlert(alertBox, "Could not load this checkup for editing. Refresh the page and try again.", "error");
      return;
    }
    const select = document.getElementById("checkup_id");
    select.value = String(checkup.id);
    select.dispatchEvent(new Event("change"));
    document.getElementById("formPanel").scrollIntoView({ behavior: "smooth" });
    document.getElementById("diagnosis").focus();
  } else if (target.dataset.pay) {
    const row = currentRows.find((item) => String(item.id) === target.dataset.pay);
    const balance = Number(row.total_amount) - Number(row.paid_amount);
    const amount = prompt(`Outstanding balance: ₹${balance.toFixed(2)}. Enter payment amount:`, balance.toFixed(2));
    if (amount === null) return;
    const method = prompt("Payment method: Cash, Card, UPI, or NetBanking", "UPI");
    if (method === null) return;
    await submitAction(`/api/billing/${row.id}/payments`, "POST", { amount, payment_method: method });
  } else if (target.dataset.billItems) {
    await toggleBillItems(target.dataset.billItems, target.closest("tr"));
  } else if (target.dataset.dispenseItem) {
    const result = await apiRequest(`/api/billing/items/${target.dataset.dispenseItem}/dispense`, {
      method: "PATCH",
      body: {},
    });
    if (!result.success) {
      showAlert(alertBox, result.error || "Could not dispense this medicine.", "error");
      return;
    }
    showAlert(alertBox, result.data.message || "Medicine dispensed.", "success");
    await loadRows();
  } else if (target.dataset.billPayments) {
    await toggleBillPayments(target.dataset.billPayments, target.closest("tr"));
  } else if (target.dataset.updatePaymentMode) {
    const paymentId = target.dataset.updatePaymentMode;
    const paymentMethod = document.querySelector(`[data-payment-method="${paymentId}"]`).value;
    await submitAction(`/api/billing/payments/${paymentId}`, "PATCH", { payment_method: paymentMethod });
  } else if (target.dataset.addPayment) {
    const bill = currentRows.find((row) => String(row.id) === target.dataset.addPayment);
    if (!bill) return;
    const balance = Number(bill.total_amount) - Number(bill.paid_amount);
    if (balance <= 0) {
      showAlert(alertBox, "This bill has no outstanding balance.", "error");
      return;
    }
    const amount = prompt(`Outstanding balance: ₹${balance.toFixed(2)}. Enter payment amount:`, balance.toFixed(2));
    if (amount === null) return;
    const method = prompt("Payment mode: Cash, Card, UPI, or NetBanking", "UPI");
    if (method === null) return;
    const updated = await submitAction(
      `/api/billing/${bill.id}/payments`,
      "POST",
      { amount, payment_method: method },
    );
    if (updated) {
      const refreshedBillButton = document.querySelector(`[data-bill-items="${bill.id}"]`);
      if (refreshedBillButton) {
        await toggleBillItems(bill.id, refreshedBillButton.closest("tr"));
      }
    }
  }
});

async function toggleBillItems(billId, billRow) {
  const existing = billRow.nextElementSibling;
  if (existing && existing.dataset.billDetails === billId) {
    existing.remove();
    return;
  }
  if (existing && existing.dataset.billDetails) existing.remove();
  const result = await apiRequest(`/api/billing/${billId}/items`);
  if (!result.success) {
    showAlert(alertBox, result.error || "Could not load bill items.", "error");
    return;
  }
  const items = result.data;
  const bill = currentRows.find((item) => String(item.id) === String(billId));
  const canDispense = ["admin", "receptionist"].includes(currentRole) && bill?.status === "Paid";
  const details = items.length
    ? `<div class="table-wrap"><table><thead><tr><th>Item</th><th>Quantity</th><th>Line total</th><th>Dispensing</th><th>Action</th></tr></thead><tbody>${items.map((item) => {
      const medicine = item.item_type === "Medicine";
      const status = medicine ? item.dispensing_status : "—";
      const action = canDispense && medicine && item.dispensing_status === "Pending"
        ? `<button class="btn-action" data-dispense-item="${item.id}">Mark dispensed</button>`
        : "-";
      return `<tr><td>${esc(item.description)}</td><td>${esc(item.quantity)}</td><td>${esc(displayValue("total_amount", item.line_total))}</td><td>${esc(status)}</td><td>${action}</td></tr>`;
    }).join("")}</tbody></table></div>`
    : '<div class="empty">No items on this bill.</div>';
  const row = document.createElement("tr");
  row.dataset.billDetails = billId;
  row.innerHTML = `<td colspan="${MODULES[moduleName].columns.length + 1}">${details}</td>`;
  billRow.insertAdjacentElement("afterend", row);
}

async function toggleBillPayments(billId, billRow) {
  const existing = billRow.nextElementSibling;
  if (existing && existing.dataset.billPayments === billId) {
    existing.remove();
    return;
  }
  if (existing && (existing.dataset.billDetails || existing.dataset.billPayments)) existing.remove();
  const result = await apiRequest(`/api/billing/${billId}/payments`);
  if (!result.success) {
    showAlert(alertBox, result.error || "Could not load payment records.", "error");
    return;
  }
  const methods = ["Cash", "Card", "UPI", "NetBanking"];
  const bill = currentRows.find((row) => String(row.id) === String(billId));
  const billPaid = bill?.status === "Paid";
  const paymentRows = result.data.length
    ? result.data.map((payment) => `<tr><td>${esc(displayValue("total_amount", payment.amount))}</td><td>${esc(payment.transaction_ref)}</td><td>${esc(payment.status)}</td><td><select data-payment-method="${payment.id}" aria-label="Payment mode for ${esc(payment.transaction_ref)}"${billPaid ? " disabled" : ""}>${methods.map((method) => `<option${method === payment.payment_method ? " selected" : ""}>${method}</option>`).join("")}</select></td><td>${payment.status === "Success" && !billPaid ? `<button class="btn-action" data-update-payment-mode="${payment.id}">Update mode</button>` : billPaid ? "Locked" : "-"}</td></tr>`).join("")
    : '<tr><td class="empty" colspan="5">No payments recorded yet.</td></tr>';
  const content = `<div class="table-wrap"><table><thead><tr><th>Amount</th><th>Reference</th><th>Status</th><th>Payment mode</th><th>Action</th></tr></thead><tbody>${paymentRows}</tbody></table></div><p><button class="btn-action" data-add-payment="${esc(billId)}"${billPaid ? " disabled" : ""}>Record payment</button></p>`;
  const row = document.createElement("tr");
  row.dataset.billPayments = billId;
  row.innerHTML = `<td colspan="${MODULES[moduleName].columns.length + 1}">${content}</td>`;
  billRow.insertAdjacentElement("afterend", row);
}

async function submitAction(path, method, body) {
  const result = await apiRequest(path, { method, body });
  if (!result.success) {
    showAlert(alertBox, result.error || "Update failed.", "error");
    return false;
  }
  else {
    showAlert(alertBox, result.data.message || "Updated.", "success");
    await loadRows();
    return true;
  }
}

async function loadReports() {
  const result = await apiRequest("/api/reports");
  if (!result.success) {
    showAlert(alertBox, result.error || "Could not load reports.", "error");
    return;
  }
  const summary = result.data.summary;
  const cards = [
    ["Appointments today", summary.appointments_today],
    ["Active patients", summary.active_patients],
    ["Doctors", summary.doctors],
    ["Active emergencies", summary.active_emergencies],
    ["Today's revenue", displayValue("total_amount", summary.revenue_today)],
  ];
  document.getElementById("summaryCards").innerHTML = cards.map(([label, value]) =>
    `<div class="report-card">${esc(label)}<strong>${esc(value ?? 0)}</strong></div>`).join("");
  renderReportTable("Appointments by month", result.data.appointments_by_month, [["month", "Month"], ["appointments", "Appointments"], ["completed", "Completed"]], "appointmentReport");
  renderReportTable("Revenue by month", result.data.revenue_by_month, [["month", "Month"], ["revenue", "Revenue"]], "revenueReport");
}

function renderReportTable(title, rows, columns, id) {
  const table = rows.length   ? `<div class="table-wrap"><table><thead><tr>${columns.map(([, label]) => `<th>${esc(label)}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr>${columns.map(([key]) => `<td>${esc(displayValue(key, row[key]))}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` : '<div class="empty">No records in this period.</div>';
  document.getElementById(id).innerHTML = `<section class="panel"><h2 class="panel-title">${esc(title)}</h2>${table}</section>`;
}

async function initModule() {
  moduleName = document.body.dataset.module;
  const config = MODULES[moduleName];
  if (!config) return;
  const me = await apiRequest("/api/auth/me");
  if (!me.success) {
    location.href = "login.html";
    return;
  }
  currentRole = me.data.role;
  if (!ROLES[moduleName].includes(currentRole)) {
    showAlert(alertBox, "Your account cannot access this page.", "error");
    return;
  }
  const title = moduleName === "checkups" && currentRole === "doctor"
    ? "Doctor Checkup Queue" : config.title;
  document.title = `${title} | Healthcare Management System`;
  document.getElementById("pageTitle").textContent = title;
  document.getElementById("userName").textContent = me.data.full_name;
  renderNav();
  document.getElementById("menuBtn").addEventListener("click", () => document.getElementById("sidebar").classList.toggle("open"));
  document.getElementById("logoutBtn").addEventListener("click", async () => {
    await apiRequest("/api/auth/logout", { method: "POST" });
    location.href = "login.html";
  });
  const refreshButton = document.getElementById("refreshBtn");
  const liveRefreshEnabled = currentRole === "doctor" &&
    ["appointments", "checkups"].includes(moduleName);
  if (refreshButton) {
    refreshButton.hidden = !liveRefreshEnabled;
    if (liveRefreshEnabled) {
      const label = moduleName === "appointments" ? "Refresh appointments" : "Refresh checkups";
      refreshButton.textContent = label;
      refreshButton.addEventListener("click", async () => {
        refreshButton.disabled = true;
        refreshButton.textContent = "Refreshing...";
        try {
          await loadRows();
        } finally {
          refreshButton.disabled = false;
          refreshButton.textContent = label;
        }
      });
    }
  }
  if (moduleName === "reports") {
    document.getElementById("formPanel").hidden = true;
    document.getElementById("tablePanel").hidden = true;
    await loadReports();
  } else {
    setupForm();
    await loadRows();
    if (liveRefreshEnabled) {
      window.setInterval(() => {
        if (!document.hidden) void loadRows();
      }, 15000);
    }
  }
}

initModule();
