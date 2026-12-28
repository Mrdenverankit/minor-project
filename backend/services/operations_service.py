from datetime import date, datetime, time, timedelta
from decimal import Decimal
from uuid import uuid4

from database import execute, query_all, query_one, transaction, get_db
from services.auth_service import ServiceError
from utils.serializers import json_rows
from utils.security import audit
from utils import validators as v


APPOINTMENT_STATES = ("Pending", "Approved", "Completed", "Cancelled", "Rejected", "No-Show")
LAB_STATES = ("Requested", "Sample Collected", "In Progress", "Completed", "Cancelled")
EMERGENCY_STATES = ("Open", "Under Treatment", "Discharged", "Transferred")
CHECKUP_STATES = ("Waiting", "In Consultation", "Completed")


def _as_time(value):
    if isinstance(value, timedelta):
        seconds = int(value.total_seconds())
        return time(seconds // 3600, (seconds // 60) % 60, seconds % 60)
    if isinstance(value, str):
        for time_format in ("%H:%M:%S", "%H:%M"):
            try:
                return datetime.strptime(value, time_format).time()
            except ValueError:
                continue
        raise ValueError("Database schedule time is not in a valid format.")
    if isinstance(value, time):
        return value
    raise TypeError("Database schedule time has an unsupported type.")


def _patient_id(user_id):
    row = query_one("SELECT id FROM patients WHERE user_id = %s AND is_active = 1", (user_id,))
    return row["id"] if row else None


def _doctor_id(user_id):
    row = query_one("SELECT id FROM doctors WHERE user_id = %s", (user_id,))
    return row["id"] if row else None


def _required_profile(row, label):
    if not row:
        raise ServiceError(f"No {label.lower()} profile is linked to this account.", status=404)
    return row


def _scoped_patient_id(role, user_id, supplied=None):
    if role == "patient":
        return _required_profile(_patient_id(user_id), "Patient")
    return v.parse_int({"patient_id": supplied}, "patient_id", 1, 10**9, True, "Patient")


def list_appointments(role, user_id):
    sql = """
        SELECT a.id, a.appointment_code, a.patient_id, p.patient_code,
               p.full_name AS patient_name, a.doctor_id, u.full_name AS doctor_name,
               a.appointment_date, a.appointment_time, a.status, a.reason
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id
        JOIN doctors d ON d.id = a.doctor_id
        JOIN users u ON u.id = d.user_id
    """
    params = ()
    if role == "patient":
        sql += " WHERE a.patient_id = %s"
        params = (_required_profile(_patient_id(user_id), "Patient"),)
    elif role == "doctor":
        sql += " WHERE a.doctor_id = %s"
        params = (_required_profile(_doctor_id(user_id), "Doctor"),)
    rows = query_all(sql + " ORDER BY a.appointment_date DESC, a.appointment_time DESC LIMIT 200", params)
    return json_rows(rows)


def list_available_appointment_slots(doctor_id_raw, date_raw):
    doctor_id = v.parse_int({"doctor_id": doctor_id_raw}, "doctor_id", 1, 10**9, True, "Doctor")
    appointment_date = v.parse_date_allow_future({"date": date_raw}, "date", True, "Appointment date")
    if appointment_date < date.today():
        raise ServiceError("Appointment date cannot be in the past.")
    doctor = query_one(
        """SELECT d.id FROM doctors d JOIN users u ON u.id = d.user_id
           WHERE d.id = %s AND d.is_available = 1 AND u.is_active = 1""",
        (doctor_id,),
    )
    if not doctor:
        raise ServiceError("Selected doctor is not available.", status=404)

    weekday = appointment_date.weekday()
    schedules = query_all(
        """SELECT start_time, end_time, slot_minutes
           FROM doctor_schedules
           WHERE doctor_id = %s AND day_of_week = %s
           ORDER BY start_time""",
        (doctor_id, weekday),
    )
    if not schedules:
        schedules = [{"start_time": time(9, 0), "end_time": time(17, 0), "slot_minutes": 15}] if weekday < 6 else []

    booked = query_all(
        """SELECT appointment_time FROM appointments
           WHERE doctor_id = %s AND appointment_date = %s
             AND status IN ('Pending', 'Approved')""",
        (doctor_id, appointment_date),
    )
    booked_times = {str(row["appointment_time"])[:5] for row in booked}
    now = datetime.now()
    slots = []
    for schedule in schedules:
        start = _as_time(schedule["start_time"])
        end = _as_time(schedule["end_time"])
        interval = int(schedule["slot_minutes"] or 15)
        current = datetime.combine(appointment_date, start)
        end_datetime = datetime.combine(appointment_date, end)
        while current < end_datetime:
            slot = current.time()
            label = slot.strftime("%I:%M %p")
            value = slot.strftime("%H:%M")
            if current >= now.replace(second=0, microsecond=0) and value not in booked_times:
                slots.append({"value": value, "label": label})
            current += timedelta(minutes=interval)
    return slots


def create_appointment(data, role, user_id, ip=None):
    doctor_id = v.parse_int(data, "doctor_id", 1, 10**9, True, "Doctor")
    appointment_date = v.parse_date_allow_future(data, "appointment_date", True, "Appointment date")
    appointment_time = v.text(data, "appointment_time", 8, True, "Appointment time")
    reason = v.text(data, "reason", 255, False, "Reason")
    try:
        parsed_time = datetime.strptime(appointment_time, "%H:%M")
    except ValueError:
        raise ServiceError("Appointment time must use HH:MM format.")
    if appointment_date < date.today():
        raise ServiceError("Appointment date cannot be in the past.")
    appointment_datetime = datetime.combine(appointment_date, parsed_time.time())
    now = datetime.now().replace(second=0, microsecond=0)
    if appointment_datetime < now:
        raise ServiceError("Appointment time cannot be in the past.")
    schedules = query_all(
        """SELECT start_time, end_time, slot_minutes FROM doctor_schedules
           WHERE doctor_id = %s AND day_of_week = %s
           ORDER BY start_time""",
        (doctor_id, appointment_date.weekday()),
    )
    if schedules:
        inside_schedule = False
        for schedule in schedules:
            start = _as_time(schedule["start_time"])
            end = _as_time(schedule["end_time"])
            if start <= parsed_time.time() < end:
                inside_schedule = True
                break
        if not inside_schedule:
            raise ServiceError("This time is outside the selected doctor's schedule.")
    patient_id = _scoped_patient_id(role, user_id, data.get("patient_id"))

    doctor = query_one(
        """SELECT d.id FROM doctors d JOIN users u ON u.id = d.user_id
           WHERE d.id = %s AND d.is_available = 1 AND u.is_active = 1""",
        (doctor_id,),
    )
    if not doctor:
        raise ServiceError("Selected doctor is not available.", status=404)
    if not query_one("SELECT id FROM patients WHERE id = %s AND is_active = 1", (patient_id,)):
        raise ServiceError("Selected patient was not found.", status=404)
    if query_one(
        """SELECT id FROM appointments
           WHERE doctor_id = %s AND appointment_date = %s AND appointment_time = %s
             AND status IN ('Pending', 'Approved')""",
        (doctor_id, appointment_date, parsed_time.strftime("%H:%M:%S")),
    ):
        raise ServiceError("That doctor already has an appointment at this time.", status=409)

    with transaction() as cur:
        code = f"APT-{uuid4().hex[:12].upper()}"
        cur.execute(
            """INSERT INTO appointments
               (appointment_code, patient_id, doctor_id, appointment_date, appointment_time, reason, booked_by)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (code, patient_id, doctor_id, appointment_date, parsed_time.strftime("%H:%M:%S"), reason, user_id),
        )
        appointment_id = cur.lastrowid
    audit(user_id, "CREATE_APPOINTMENT", "appointments", appointment_id, ip)
    return appointment_id


def update_appointment(appointment_id, status, role, user_id, ip=None):
    if status not in APPOINTMENT_STATES:
        raise ServiceError("Invalid appointment status.")
    row = query_one("SELECT patient_id, doctor_id, status FROM appointments WHERE id = %s", (appointment_id,))
    if not row:
        raise ServiceError("Appointment not found.", status=404)
    if role == "patient":
        own_patient = _required_profile(_patient_id(user_id), "Patient")
        if row["patient_id"] != own_patient or status != "Cancelled":
            raise ServiceError("Patients can only cancel their own appointments.", status=403)
    elif role == "doctor":
        own_doctor = _required_profile(_doctor_id(user_id), "Doctor")
        if row["doctor_id"] != own_doctor or status not in ("Approved", "Rejected", "Completed", "No-Show"):
            raise ServiceError("You cannot make that appointment change.", status=403)
    elif role not in ("admin", "receptionist"):
        raise ServiceError("You do not have permission for this action.", status=403)
    allowed = {
        "Pending": ("Approved", "Rejected", "Cancelled"),
        "Approved": ("Completed", "Cancelled", "No-Show"),
    }
    if status not in allowed.get(row["status"], ()):
        raise ServiceError(f"Cannot change an appointment from {row['status']} to {status}.")
    execute("UPDATE appointments SET status = %s WHERE id = %s", (status, appointment_id))
    audit(user_id, "UPDATE_APPOINTMENT", "appointments", appointment_id, ip, status)


def list_medical_records(role, user_id):
    sql = """
        SELECT m.id, m.patient_id, p.patient_code, p.full_name AS patient_name,
               m.doctor_id, u.full_name AS doctor_name, m.appointment_id,
               m.visit_date, m.diagnosis, m.treatment, m.notes,
               (SELECT GROUP_CONCAT(DISTINCT CONCAT(
                   med.name, ' (', pm.dosage, ', ', pm.frequency, ', ',
                   pm.duration_days, ' days)') SEPARATOR '; ')
                FROM prescriptions rx
                JOIN prescription_medicines pm ON pm.prescription_id = rx.id
                JOIN medicines med ON med.id = pm.medicine_id
                WHERE rx.medical_record_id = m.id) AS prescribed_medicines
        FROM medical_records m
        JOIN patients p ON p.id = m.patient_id
        JOIN doctors d ON d.id = m.doctor_id
        JOIN users u ON u.id = d.user_id
    """
    params = ()
    if role == "patient":
        sql += " WHERE m.patient_id = %s"
        params = (_required_profile(_patient_id(user_id), "Patient"),)
    elif role == "doctor":
        sql += " WHERE m.doctor_id = %s"
        params = (_required_profile(_doctor_id(user_id), "Doctor"),)
    return json_rows(query_all(sql + " ORDER BY m.visit_date DESC LIMIT 200", params))


def create_medical_record(data, role, user_id, ip=None):
    if role != "doctor":
        raise ServiceError("Only doctors can add medical records.", status=403)
    doctor_id = _required_profile(_doctor_id(user_id), "Doctor")
    patient_id = v.parse_int(data, "patient_id", 1, 10**9, True, "Patient")
    visit_date = v.parse_date(data, "visit_date", True, "Visit date")
    diagnosis = v.text(data, "diagnosis", 255, True, "Diagnosis")
    treatment = v.text(data, "treatment", 5000, False, "Treatment")
    notes = v.text(data, "notes", 5000, False, "Notes")
    checkup_id = v.parse_int(data, "checkup_id", 1, 10**9, False, "Checkup")
    if not query_one("SELECT id FROM patients WHERE id = %s AND is_active = 1", (patient_id,)):
        raise ServiceError("Patient was not found.", status=404)
    appointment_id = v.parse_int(data, "appointment_id", 1, 10**9, False, "Appointment")
    if appointment_id and not query_one(
        "SELECT id FROM appointments WHERE id = %s AND patient_id = %s AND doctor_id = %s",
        (appointment_id, patient_id, doctor_id),
    ):
        raise ServiceError("Appointment does not match this patient and doctor.")
    if checkup_id and not query_one(
        """SELECT id FROM patient_checkups
           WHERE id = %s AND patient_id = %s AND doctor_id = %s""",
        (checkup_id, patient_id, doctor_id),
    ):
        raise ServiceError("Checkup does not match this patient and doctor.")
    record_id = execute(
        """INSERT INTO medical_records
           (patient_id, doctor_id, appointment_id, checkup_id, visit_date,
            diagnosis, treatment, notes)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        (patient_id, doctor_id, appointment_id, checkup_id, visit_date,
         diagnosis, treatment, notes),
    )
    audit(user_id, "CREATE_MEDICAL_RECORD", "medical_records", record_id, ip)
    return record_id


def update_medical_record(record_id, data, role, user_id, ip=None):
    if role != "doctor":
        raise ServiceError("Only doctors can edit medical records.", status=403)
    doctor_id = _required_profile(_doctor_id(user_id), "Doctor")
    diagnosis = v.text(data, "diagnosis", 255, True, "Diagnosis")
    treatment = v.text(data, "treatment", 5000, False, "Treatment")
    notes = v.text(data, "notes", 5000, False, "Notes")
    record = query_one(
        "SELECT id FROM medical_records WHERE id = %s AND doctor_id = %s",
        (record_id, doctor_id),
    )
    if not record:
        raise ServiceError("Medical record not found for this doctor.", status=404)
    execute(
        """UPDATE medical_records
           SET diagnosis = %s, treatment = %s, notes = %s
           WHERE id = %s AND doctor_id = %s""",
        (diagnosis, treatment, notes, record_id, doctor_id),
    )
    audit(user_id, "UPDATE_MEDICAL_RECORD", "medical_records", record_id, ip)


def list_patient_checkups(role, user_id):
    db = get_db()
    checkup_filter = {}
    if role == "doctor":
        checkup_filter["doctor_id"] = _required_profile(_doctor_id(user_id), "Doctor")
    elif role != "receptionist":
        raise ServiceError("You do not have permission to view checkups.", status=403)

    checkups = list(db.patient_checkups.find(checkup_filter))
    checkups.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
    rows = []
    for checkup in checkups[:200]:
        patient = db.patients.find_one({"id": checkup.get("patient_id")}) or {}
        doctor = db.doctors.find_one({"id": checkup.get("doctor_id")}) or {}
        doctor_user = db.users.find_one({"id": doctor.get("user_id")}) or {}
        medical_record = db.medical_records.find_one({"checkup_id": checkup.get("id")}) or {}

        prescribed_medicines = []
        if medical_record.get("id") is not None:
            prescriptions = db.prescriptions.find({"medical_record_id": medical_record["id"]})
            for prescription in prescriptions:
                for item in db.prescription_medicines.find(
                    {"prescription_id": prescription.get("id")}
                ):
                    medicine = db.medicines.find_one({"id": item.get("medicine_id")}) or {}
                    if medicine.get("name"):
                        prescribed_medicines.append(
                            f"{medicine['name']} ({item.get('dosage', '')}, "
                            f"{item.get('frequency', '')}, {item.get('duration_days', '')} days)"
                        )

        rows.append({
            "id": checkup.get("id"),
            "patient_id": checkup.get("patient_id"),
            "patient_code": patient.get("patient_code"),
            "patient_name": patient.get("full_name") or checkup.get("manual_patient_name"),
            "doctor_id": checkup.get("doctor_id"),
            "doctor_name": doctor_user.get("full_name"),
            "appointment_id": checkup.get("appointment_id"),
            "temperature_c": checkup.get("temperature_c"),
            "systolic_bp": checkup.get("systolic_bp"),
            "diastolic_bp": checkup.get("diastolic_bp"),
            "pulse_bpm": checkup.get("pulse_bpm"),
            "weight_kg": checkup.get("weight_kg"),
            "complaint": checkup.get("complaint"),
            "reception_notes": checkup.get("reception_notes"),
            "status": checkup.get("status"),
            "created_at": checkup.get("created_at"),
            "medical_record_id": medical_record.get("id"),
            "diagnosis": medical_record.get("diagnosis"),
            "treatment": medical_record.get("treatment"),
            "notes": medical_record.get("notes"),
            "prescribed_medicines": "; ".join(prescribed_medicines),
        })
    return json_rows(rows)


def create_patient_checkup(data, role, user_id, ip=None):
    if role != "receptionist":
        raise ServiceError("Only reception staff can register patient checkups.", status=403)
    patient_id = v.parse_int(data, "patient_id", 1, 10**9, False, "Patient")
    manual_name = v.text(data, "manual_patient_name", 100, False, "Manual patient name")
    manual_phone = v.text(data, "manual_patient_phone", 15, False, "Manual patient phone")
    if not patient_id and not manual_name:
        raise ServiceError("Select a registered patient or enter the manual patient name.")
    doctor_id = v.parse_int(data, "doctor_id", 1, 10**9, True, "Doctor")
    appointment_id = v.parse_int(data, "appointment_id", 1, 10**9, False, "Appointment")
    temperature = v.parse_decimal(data, "temperature_c", 30, 45, False, "Temperature")
    systolic_bp = v.parse_int(data, "systolic_bp", 40, 300, False, "Systolic blood pressure")
    diastolic_bp = v.parse_int(data, "diastolic_bp", 20, 200, False, "Diastolic blood pressure")
    pulse = v.parse_int(data, "pulse_bpm", 20, 250, False, "Pulse")
    weight = v.parse_decimal(data, "weight_kg", Decimal("0.1"), 500, False, "Weight")
    complaint = v.text(data, "complaint", 1000, True, "Reason for visit")
    notes = v.text(data, "reception_notes", 5000, False, "Reception notes")

    if (systolic_bp is None) != (diastolic_bp is None):
        raise ServiceError("Enter both systolic and diastolic blood pressure.")
    if patient_id:
        if not query_one("SELECT id FROM patients WHERE id = %s AND is_active = 1", (patient_id,)):
            raise ServiceError("Patient was not found.", status=404)
    if not query_one(
        """SELECT d.id FROM doctors d JOIN users u ON u.id = d.user_id
           WHERE d.id = %s AND d.is_available = 1 AND u.is_active = 1""",
        (doctor_id,),
    ):
        raise ServiceError("Selected doctor is not available.", status=404)
    if appointment_id:
        if not patient_id:
            raise ServiceError(
                "A manual walk-in patient cannot be linked to an existing appointment. "
                "Leave Appointment blank, or select the registered patient."
            )
        if not query_one(
            """SELECT id FROM appointments
               WHERE id = %s AND patient_id = %s AND doctor_id = %s""",
            (appointment_id, patient_id, doctor_id),
        ):
            raise ServiceError(
                "Appointment does not match the selected registered patient and doctor. "
                "Choose a matching appointment or leave it blank for a walk-in."
            )

    if not patient_id:
        with transaction() as cur:
            cur.execute("SELECT COALESCE(MAX(id), 0) + 1 AS n FROM patients")
            next_number = cur.fetchone()["n"]
            code = f"PAT-{next_number:06d}"
            cur.execute(
                """INSERT INTO patients
                   (patient_code, full_name, gender, date_of_birth, phone, created_by)
                   VALUES (%s, %s, 'Other', '1900-01-01', %s, %s)""",
                (code, manual_name, manual_phone or "0000000000", user_id),
            )
            patient_id = cur.lastrowid

    checkup_id = execute(
        """INSERT INTO patient_checkups
           (patient_id, doctor_id, receptionist_id, appointment_id, temperature_c,
            systolic_bp, diastolic_bp, pulse_bpm, weight_kg, complaint, reception_notes)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
        (patient_id, doctor_id, user_id, appointment_id, temperature, systolic_bp,
         diastolic_bp, pulse, weight, complaint, notes),
    )
    audit(user_id, "CREATE_PATIENT_CHECKUP", "patient_checkups", checkup_id, ip, complaint)
    return checkup_id


def update_patient_checkup(checkup_id, status, role, user_id, ip=None):
    if role != "doctor":
        raise ServiceError("Only the assigned doctor can update a checkup.", status=403)
    if status not in CHECKUP_STATES:
        raise ServiceError("Invalid checkup status.")
    doctor_id = _required_profile(_doctor_id(user_id), "Doctor")
    row = query_one(
        "SELECT doctor_id, status FROM patient_checkups WHERE id = %s", (checkup_id,)
    )
    if not row:
        raise ServiceError("Checkup not found.", status=404)
    if row["doctor_id"] != doctor_id:
        raise ServiceError("You can only update checkups assigned to you.", status=403)
    execute("UPDATE patient_checkups SET status = %s WHERE id = %s", (status, checkup_id))
    audit(user_id, "UPDATE_PATIENT_CHECKUP", "patient_checkups", checkup_id, ip, status)


def list_laboratory(role, user_id):
    sql = """
        SELECT r.id, r.patient_id, p.full_name AS patient_name, t.test_name,
               t.price, r.status, r.result_summary, r.report_path,
               r.requested_at, r.completed_at,
               du.full_name AS doctor_name
        FROM lab_reports r
        JOIN patients p ON p.id = r.patient_id
        JOIN lab_tests t ON t.id = r.lab_test_id
        JOIN doctors d ON d.id = r.requested_by
        JOIN users du ON du.id = d.user_id
    """
    params = ()
    if role == "patient":
        sql += " WHERE r.patient_id = %s"
        params = (_required_profile(_patient_id(user_id), "Patient"),)
    elif role == "doctor":
        sql += " WHERE r.requested_by = %s"
        params = (_required_profile(_doctor_id(user_id), "Doctor"),)
    return json_rows(query_all(sql + " ORDER BY r.requested_at DESC LIMIT 200", params))


def list_lab_tests():
    return json_rows(query_all("SELECT id, test_name, price FROM lab_tests ORDER BY test_name"))


def create_lab_request(data, role, user_id, ip=None):
    if role != "doctor":
        raise ServiceError("Only doctors can request laboratory tests.", status=403)
    doctor_id = _required_profile(_doctor_id(user_id), "Doctor")
    patient_id = v.parse_int(data, "patient_id", 1, 10**9, True, "Patient")
    test_id = v.parse_int(data, "lab_test_id", 1, 10**9, True, "Test")
    if not query_one("SELECT id FROM patients WHERE id = %s AND is_active = 1", (patient_id,)):
        raise ServiceError("Patient was not found.", status=404)
    if not query_one("SELECT id FROM lab_tests WHERE id = %s", (test_id,)):
        raise ServiceError("Laboratory test was not found.", status=404)
    record_id = execute(
        "INSERT INTO lab_reports (patient_id, lab_test_id, requested_by) VALUES (%s, %s, %s)",
        (patient_id, test_id, doctor_id),
    )
    audit(user_id, "CREATE_LAB_REQUEST", "lab_reports", record_id, ip)
    return record_id


def update_lab_report(report_id, data, role, user_id, ip=None):
    if role not in ("admin", "receptionist"):
        raise ServiceError("Only administrative staff can update laboratory reports.", status=403)
    status = v.choice(data, "status", LAB_STATES, True, "Status")
    result = v.text(data, "result_summary", 5000, False, "Result")
    row = query_one("SELECT status FROM lab_reports WHERE id = %s", (report_id,))
    if not row:
        raise ServiceError("Laboratory report not found.", status=404)
    execute(
        """UPDATE lab_reports SET status = %s, result_summary = %s,
           completed_at = CASE WHEN %s = 'Completed' THEN NOW() ELSE completed_at END
           WHERE id = %s""",
        (status, result, status, report_id),
    )
    audit(user_id, "UPDATE_LAB_REPORT", "lab_reports", report_id, ip, status)


def list_pharmacy():
    db = get_db()
    today = date.today().isoformat()
    rows = []
    for medicine in db.medicines.find().sort("name", 1):
        batches = list(db.medicine_inventory.find({"medicine_id": medicine["id"]}))
        valid_batches = [
            batch for batch in batches
            if str(batch.get("expiry_date") or "")[:10] >= today
        ]
        expiries = [
            str(batch["expiry_date"])[:10]
            for batch in valid_batches
            if int(batch.get("quantity") or 0) > 0 and batch.get("expiry_date")
        ]
        rows.append({
            "id": medicine["id"],
            "name": medicine.get("name"),
            "category": medicine.get("category"),
            "unit_price": medicine.get("unit_price"),
            "stock": sum(int(batch.get("quantity") or 0) for batch in valid_batches),
            "next_expiry": min(expiries) if expiries else None,
        })
    return json_rows(rows)


def restock_medicine(data, user_id, ip=None):
    name = v.text(data, "name", 120, True, "Medicine name")
    category = v.text(data, "category", 60, True, "Category")
    price = v.parse_decimal(data, "unit_price", 0, 100000, True, "Unit price")
    quantity = v.parse_int(data, "quantity", 0, 10**7, True, "Quantity")
    batch = v.text(data, "batch_number", 40, True, "Batch number")
    expiry = v.parse_date_allow_future(data, "expiry_date", True, "Expiry date")
    if expiry < date.today():
        raise ServiceError("Expiry date cannot be in the past.")
    with transaction() as cur:
        cur.execute("SELECT id FROM medicines WHERE name = %s", (name,))
        medicine = cur.fetchone()
        if medicine:
            medicine_id = medicine["id"]
            cur.execute(
                "UPDATE medicines SET category = %s, unit_price = %s WHERE id = %s",
                (category, price, medicine_id),
            )
        else:
            cur.execute(
                "INSERT INTO medicines (name, category, unit_price) VALUES (%s, %s, %s)",
                (name, category, price),
            )
            medicine_id = cur.lastrowid
        cur.execute(
            """INSERT INTO medicine_inventory (medicine_id, batch_number, quantity, expiry_date)
               VALUES (%s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE quantity = quantity + VALUES(quantity), expiry_date = VALUES(expiry_date)""",
            (medicine_id, batch, quantity, expiry),
        )
        batch_id = cur.lastrowid
    audit(user_id, "RESTOCK_MEDICINE", "medicine_inventory", batch_id, ip, name)
    return medicine_id


def list_prescriptions(role, user_id):
    db = get_db()
    prescription_filter = {}
    if role == "patient":
        prescription_filter["patient_id"] = _required_profile(_patient_id(user_id), "Patient")
    elif role == "doctor":
        prescription_filter["doctor_id"] = _required_profile(_doctor_id(user_id), "Doctor")

    prescriptions = list(db.prescriptions.find(prescription_filter))
    prescriptions.sort(key=lambda row: str(row.get("issued_date") or ""), reverse=True)
    rows = []
    for prescription in prescriptions[:200]:
        patient = db.patients.find_one({"id": prescription.get("patient_id")}) or {}
        doctor = db.doctors.find_one({"id": prescription.get("doctor_id")}) or {}
        doctor_user = db.users.find_one({"id": doctor.get("user_id")}) or {}
        medicines = []
        items = db.prescription_medicines.find(
            {"prescription_id": prescription.get("id")}
        )
        for item in items:
            medicine = db.medicines.find_one({"id": item.get("medicine_id")}) or {}
            if medicine.get("name"):
                medicines.append(
                    f"{medicine['name']} ({item.get('dosage', '')}, "
                    f"{item.get('frequency', '')}, {item.get('duration_days', '')} days)"
                )
        rows.append({
            "id": prescription.get("id"),
            "prescription_code": prescription.get("prescription_code"),
            "patient_id": prescription.get("patient_id"),
            "patient_name": patient.get("full_name"),
            "doctor_id": prescription.get("doctor_id"),
            "doctor_name": doctor_user.get("full_name"),
            "issued_date": prescription.get("issued_date"),
            "instructions": prescription.get("instructions"),
            "medicines": "; ".join(medicines),
        })
    return json_rows(rows)


def create_prescription(data, role, user_id, ip=None):
    if role != "doctor":
        raise ServiceError("Only doctors can issue prescriptions.", status=403)
    doctor_id = _required_profile(_doctor_id(user_id), "Doctor")
    patient_id = v.parse_int(data, "patient_id", 1, 10**9, True, "Patient")
    medical_record_id = v.parse_int(data, "medical_record_id", 1, 10**9, False, "Medical record")
    issued_date = v.parse_date_not_in_past(data, "issued_date", True, "Issue date")
    instructions = v.text(data, "instructions", 5000, False, "Instructions")
    medicines = data.get("medicines")
    if not isinstance(medicines, list) or not medicines:
        raise ServiceError("Add at least one medicine.")
    if not query_one("SELECT id FROM patients WHERE id = %s AND is_active = 1", (patient_id,)):
        raise ServiceError("Patient was not found.", status=404)
    if medical_record_id and not query_one(
        """SELECT id FROM medical_records
           WHERE id = %s AND patient_id = %s AND doctor_id = %s""",
        (medical_record_id, patient_id, doctor_id),
    ):
        raise ServiceError("Medical record does not match the selected patient and doctor.")
    cleaned = []
    for item in medicines:
        if not isinstance(item, dict):
            raise ServiceError("Medicine entries must be objects.")
        cleaned.append((
            v.parse_int(item, "medicine_id", 1, 10**9, True, "Medicine"),
            v.text(item, "dosage", 50, True, "Dosage"),
            v.text(item, "frequency", 50, True, "Frequency"),
            v.parse_int(item, "duration_days", 1, 3650, True, "Duration"),
            v.parse_int(item, "quantity", 1, 10**6, True, "Quantity"),
        ))
    enriched = []
    for medicine_id, dosage, frequency, duration_days, quantity in cleaned:
        medicine = query_one(
            "SELECT id, name, unit_price FROM medicines WHERE id = %s",
            (medicine_id,),
        )
        if not medicine:
            raise ServiceError("A selected medicine does not exist.", status=400)
        available = query_one(
            """SELECT COALESCE(SUM(quantity), 0) AS stock FROM medicine_inventory
               WHERE medicine_id = %s AND expiry_date >= CURDATE()""",
            (medicine_id,),
        )
        if int(available["stock"]) < quantity:
            raise ServiceError(f"Insufficient stock for {medicine['name']}.", status=409)
        enriched.append((medicine_id, dosage, frequency, duration_days, quantity,
                         medicine["name"], Decimal(str(medicine["unit_price"]))))
    with transaction() as cur:
        code = f"RX-{uuid4().hex[:12].upper()}"
        cur.execute(
            """INSERT INTO prescriptions
               (prescription_code, patient_id, doctor_id, medical_record_id, issued_date, instructions)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (code, patient_id, doctor_id, medical_record_id, issued_date, instructions),
        )
        prescription_id = cur.lastrowid
        cur.executemany(
            """INSERT INTO prescription_medicines
               (prescription_id, medicine_id, dosage, frequency, duration_days, quantity)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            [(prescription_id, entry[0], entry[1], entry[2], entry[3], entry[4]) for entry in enriched],
        )

        subtotal = Decimal("0.00")
        bill_items = []
        for medicine_id, _, _, _, quantity, name, unit_price in enriched:
            line_total = Decimal(quantity) * unit_price
            subtotal += line_total
            bill_items.append(("Medicine", medicine_id, name, quantity, unit_price, line_total))

        if bill_items:
            bill_number = f"BILL-{uuid4().hex[:12].upper()}"
            cur.execute(
                """INSERT INTO bills
                   (bill_number, patient_id, appointment_id, subtotal, tax_amount,
                    discount_amount, total_amount, created_by)
                   VALUES (%s, %s, NULL, %s, 0.00, 0.00, %s, %s)""",
                (bill_number, patient_id, subtotal, subtotal, user_id),
            )
            bill_id = cur.lastrowid
            cur.executemany(
                """INSERT INTO bill_items
                   (bill_id, item_type, medicine_id, description, quantity, unit_price,
                    line_total, dispensing_status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, 'Pending')""",
                [(bill_id, *item) for item in bill_items],
            )
    audit(user_id, "CREATE_PRESCRIPTION", "prescriptions", prescription_id, ip)
    return prescription_id


def list_bills(role, user_id):
    db = get_db()
    bill_filter = {}
    if role == "patient":
        bill_filter["patient_id"] = _required_profile(_patient_id(user_id), "Patient")
    elif role == "doctor":
        doctor_id = _required_profile(_doctor_id(user_id), "Doctor")
        patient_ids = set()
        for prescription in db.prescriptions.find({"doctor_id": doctor_id}, {"patient_id": 1}):
            patient_ids.add(prescription.get("patient_id"))
        for appointment in db.appointments.find({"doctor_id": doctor_id}, {"patient_id": 1}):
            patient_ids.add(appointment.get("patient_id"))
        for checkup in db.patient_checkups.find({"doctor_id": doctor_id}, {"patient_id": 1}):
            patient_ids.add(checkup.get("patient_id"))
        bill_filter["patient_id"] = {"$in": list(patient_ids)}

    bills = list(db.bills.find(bill_filter))
    bills.sort(key=lambda row: str(row.get("created_at") or ""), reverse=True)
    rows = []
    for bill in bills[:200]:
        patient = db.patients.find_one({"id": bill.get("patient_id")}) or {}
        payments = list(db.payments.find({
            "bill_id": bill.get("id"),
            "status": "Success",
        }))
        paid_amount = sum(
            (Decimal(str(payment.get("amount", "0"))) for payment in payments),
            Decimal("0"),
        )
        payment_modes = list(dict.fromkeys(
            payment.get("payment_method")
            for payment in payments
            if payment.get("payment_method")
        ))
        item_details = []
        items = list(db.bill_items.find({"bill_id": bill.get("id")}).sort("id", 1))
        for item in items:
            detail = f"{item.get('description', '')} x{item.get('quantity', 0)}"
            if item.get("item_type") == "Medicine" and item.get("dispensing_status"):
                detail += f" [{item['dispensing_status']}]"
            item_details.append(detail)
        rows.append({
            "id": bill.get("id"),
            "bill_number": bill.get("bill_number"),
            "patient_id": bill.get("patient_id"),
            "patient_name": patient.get("full_name"),
            "appointment_id": bill.get("appointment_id"),
            "subtotal": bill.get("subtotal"),
            "tax_amount": bill.get("tax_amount"),
            "discount_amount": bill.get("discount_amount"),
            "total_amount": bill.get("total_amount"),
            "status": bill.get("status"),
            "created_at": bill.get("created_at"),
            "paid_amount": str(paid_amount),
            "payment_modes": ", ".join(payment_modes),
            "item_details": "; ".join(item_details),
        })
    return json_rows(rows)


def list_bill_items(bill_id, role, user_id):
    bill = query_one("SELECT id, patient_id FROM bills WHERE id = %s", (bill_id,))
    if not bill:
        raise ServiceError("Bill not found.", status=404)
    if role == "patient":
        if bill["patient_id"] != _required_profile(_patient_id(user_id), "Patient"):
            raise ServiceError("You can only view your own bill.", status=403)
    elif role == "doctor":
        doctor_id = _required_profile(_doctor_id(user_id), "Doctor")
        allowed = query_one(
            """SELECT b.id FROM bills b
               WHERE b.id = %s AND (
                 EXISTS (SELECT 1 FROM prescriptions r WHERE r.patient_id = b.patient_id AND r.doctor_id = %s)
                 OR EXISTS (SELECT 1 FROM appointments a WHERE a.patient_id = b.patient_id AND a.doctor_id = %s)
                 OR EXISTS (SELECT 1 FROM patient_checkups c WHERE c.patient_id = b.patient_id AND c.doctor_id = %s)
               )""",
            (bill_id, doctor_id, doctor_id, doctor_id),
        )
        if not allowed:
            raise ServiceError("You can only view bills for your patients.", status=403)
    elif role not in ("admin", "receptionist"):
        raise ServiceError("You do not have permission to view this bill.", status=403)

    return json_rows(query_all(
        """SELECT id, item_type, medicine_id, description, quantity, unit_price,
                  line_total, dispensing_status
           FROM bill_items WHERE bill_id = %s ORDER BY id""",
        (bill_id,),
    ))


def _dispense_bill_item_stock(cur, item):
    if not item["medicine_id"]:
        raise ServiceError("This medicine item is not linked to the medicine catalogue.")
    remaining = int(item["quantity"])
    cur.execute(
        """SELECT id, quantity FROM medicine_inventory
           WHERE medicine_id = %s AND quantity > 0 AND expiry_date >= CURDATE()
           ORDER BY expiry_date, id FOR UPDATE""",
        (item["medicine_id"],),
    )
    for batch in cur.fetchall():
        if remaining <= 0:
            break
        used = min(remaining, int(batch["quantity"]))
        cur.execute(
            "UPDATE medicine_inventory SET quantity = quantity - %s WHERE id = %s",
            (used, batch["id"]),
        )
        remaining -= used
    if remaining:
        raise ServiceError(f"Insufficient stock for {item['description']}.", status=409)
    cur.execute(
        "UPDATE bill_items SET dispensing_status = 'Dispensed' WHERE id = %s",
        (item["id"],),
    )


def dispense_bill_item(item_id, user_id, ip=None):
    with transaction() as cur:
        cur.execute(
            """SELECT id, medicine_id, description, quantity, dispensing_status
               FROM bill_items WHERE id = %s AND item_type = 'Medicine' FOR UPDATE""",
            (item_id,),
        )
        item = cur.fetchone()
        if not item:
            raise ServiceError("Medicine bill item not found.", status=404)
        if item["dispensing_status"] == "Dispensed":
            raise ServiceError("This medicine has already been dispensed.", status=409)
        _dispense_bill_item_stock(cur, item)
    audit(user_id, "DISPENSE_MEDICINE", "bill_items", item_id, ip, item["description"])


def create_bill(data, user_id, ip=None):
    patient_id = v.parse_int(data, "patient_id", 1, 10**9, True, "Patient")
    appointment_id = v.parse_int(data, "appointment_id", 1, 10**9, False, "Appointment")
    items = data.get("items")
    if not isinstance(items, list) or not items:
        raise ServiceError("Add at least one bill item.")
    if not query_one("SELECT id FROM patients WHERE id = %s AND is_active = 1", (patient_id,)):
        raise ServiceError("Patient was not found.", status=404)
    if appointment_id and not query_one(
        "SELECT id FROM appointments WHERE id = %s AND patient_id = %s", (appointment_id, patient_id)
    ):
        raise ServiceError("Appointment does not belong to this patient.")
    cleaned = []
    for item in items:
        if not isinstance(item, dict):
            raise ServiceError("Bill items must be objects.")
        kind = v.choice(item, "item_type", ("Consultation", "Laboratory", "Medicine", "Other"), True, "Item type")
        quantity = v.parse_int(item, "quantity", 1, 10**6, True, "Quantity")
        if kind == "Medicine":
            medicine_id = v.parse_int(item, "medicine_id", 1, 10**9, True, "Medicine")
            medicine = query_one(
                "SELECT id, name, unit_price FROM medicines WHERE id = %s",
                (medicine_id,),
            )
            if not medicine:
                raise ServiceError("Selected medicine was not found.", status=404)
            description = medicine["name"]
            unit_price = Decimal(str(medicine["unit_price"]))
            dispensing_status = "Pending"
        else:
            medicine_id = None
            description = v.text(item, "description", 150, True, "Description")
            unit_price = v.parse_decimal(item, "unit_price", 0, 1000000, True, "Unit price")
            dispensing_status = "Not Applicable"
        cleaned.append((
            kind, medicine_id, description, quantity, unit_price,
            quantity * unit_price, dispensing_status,
        ))
    subtotal = sum((row[5] for row in cleaned), Decimal("0.00"))
    tax = v.parse_decimal(data, "tax_amount", 0, 1000000, False, "Tax") or Decimal("0.00")
    discount = v.parse_decimal(data, "discount_amount", 0, 1000000, False, "Discount") or Decimal("0.00")
    if discount > subtotal + tax:
        raise ServiceError("Discount cannot exceed the bill subtotal plus tax.")
    total = subtotal + tax - discount
    with transaction() as cur:
        bill_number = f"BILL-{uuid4().hex[:12].upper()}"
        cur.execute(
            """INSERT INTO bills
               (bill_number, patient_id, appointment_id, subtotal, tax_amount, discount_amount,
                total_amount, created_by)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (bill_number, patient_id, appointment_id, subtotal, tax, discount, total, user_id),
        )
        bill_id = cur.lastrowid
        cur.executemany(
            """INSERT INTO bill_items
               (bill_id, item_type, medicine_id, description, quantity, unit_price,
                line_total, dispensing_status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            [(bill_id, *item) for item in cleaned],
        )
    audit(user_id, "CREATE_BILL", "bills", bill_id, ip)
    return bill_id


def record_payment(bill_id, data, role, user_id, ip=None):
    method = v.choice(data, "payment_method", ("Cash", "Card", "UPI", "NetBanking"), True, "Payment method")
    amount = v.parse_decimal(data, "amount", Decimal("0.01"), 1000000, True, "Amount")
    if role != "receptionist":
        raise ServiceError("You do not have permission to record a payment.", status=403)
    dispensed_items = []
    with transaction() as cur:
        cur.execute(
            "SELECT id, patient_id, total_amount, status FROM bills WHERE id = %s FOR UPDATE",
            (bill_id,),
        )
        bill = cur.fetchone()
        if not bill:
            raise ServiceError("Bill not found.", status=404)
        if role == "patient" and bill["patient_id"] != _required_profile(_patient_id(user_id), "Patient"):
            raise ServiceError("You can only pay your own bill.", status=403)
        if bill["status"] in ("Paid", "Cancelled"):
            raise ServiceError("This bill cannot accept payments.")
        cur.execute(
            "SELECT COALESCE(SUM(amount), 0) AS paid FROM payments WHERE bill_id = %s AND status = 'Success'",
            (bill_id,),
        )
        paid = Decimal(str(cur.fetchone()["paid"]))
        remaining = Decimal(str(bill["total_amount"])) - paid
        if amount > remaining:
            raise ServiceError("Payment exceeds the outstanding balance.")
        reference = f"SIM-{uuid4().hex[:24].upper()}"
        cur.execute(
            """INSERT INTO payments (bill_id, amount, payment_method, transaction_ref, received_by)
               VALUES (%s, %s, %s, %s, %s)""",
            (bill_id, amount, method, reference, user_id),
        )
        new_status = "Paid" if amount == remaining else "Partially Paid"
        cur.execute("UPDATE bills SET status = %s WHERE id = %s", (new_status, bill_id))
        if new_status == "Paid":
            cur.execute(
                """SELECT id, medicine_id, description, quantity
                   FROM bill_items
                   WHERE bill_id = %s AND item_type = 'Medicine'
                     AND dispensing_status = 'Pending'
                   ORDER BY id FOR UPDATE""",
                (bill_id,),
            )
            for item in cur.fetchall():
                _dispense_bill_item_stock(cur, item)
                dispensed_items.append(item)
    audit(user_id, "RECORD_PAYMENT", "payments", None, ip, f"bill={bill_id}")
    for item in dispensed_items:
        audit(
            user_id,
            "DISPENSE_MEDICINE",
            "bill_items",
            item["id"],
            ip,
            item["description"],
        )
    return reference


def list_bill_payments(bill_id):
    if not query_one("SELECT id FROM bills WHERE id = %s", (bill_id,)):
        raise ServiceError("Bill not found.", status=404)
    return json_rows(query_all(
        """SELECT id, amount, payment_method, transaction_ref, status, paid_at
           FROM payments WHERE bill_id = %s ORDER BY paid_at, id""",
        (bill_id,),
    ))


def update_payment_method(payment_id, data, user_id, ip=None):
    method = v.choice(
        data, "payment_method", ("Cash", "Card", "UPI", "NetBanking"), True, "Payment method"
    )
    with transaction() as cur:
        cur.execute(
            """SELECT p.id, p.status, b.status AS bill_status
               FROM payments p
               JOIN bills b ON b.id = p.bill_id
               WHERE p.id = %s
               FOR UPDATE""",
            (payment_id,),
        )
        payment = cur.fetchone()
        if not payment:
            raise ServiceError("Payment not found.", status=404)
        if payment["status"] != "Success":
            raise ServiceError("Only successful payments can have their mode changed.")
        if payment["bill_status"] == "Paid":
            raise ServiceError("Payment mode cannot be changed after the bill is paid.")
        cur.execute(
            "UPDATE payments SET payment_method = %s WHERE id = %s",
            (method, payment_id),
        )
    audit(user_id, "UPDATE_PAYMENT_METHOD", "payments", payment_id, ip, method)


def list_emergency_cases():
    rows = query_all(
        """SELECT e.id, e.case_number, e.patient_id, e.patient_name, e.age, e.gender,
                  e.contact_phone, e.priority, e.complaint, e.status, e.arrived_at,
                  e.assigned_doctor_id, u.full_name AS doctor_name
           FROM emergency_cases e LEFT JOIN doctors d ON d.id = e.assigned_doctor_id
           LEFT JOIN users u ON u.id = d.user_id
           ORDER BY FIELD(e.status, 'Open', 'Under Treatment', 'Transferred', 'Discharged'),
                    FIELD(e.priority, 'Critical', 'High', 'Medium', 'Low'), e.arrived_at DESC
           LIMIT 200"""
    )
    return json_rows(rows)


def create_emergency_case(data, user_id, ip=None):
    name = v.text(data, "patient_name", 100, True, "Patient name")
    age = v.parse_int(data, "age", 0, 120, False, "Age")
    gender = v.choice(data, "gender", ("Male", "Female", "Other"), False, "Gender")
    phone = v.phone(data, "contact_phone", True, "Contact phone")
    priority = v.choice(data, "priority", ("Critical", "High", "Medium", "Low"), True, "Priority")
    complaint = v.text(data, "complaint", 255, True, "Complaint")
    patient_id = v.parse_int(data, "patient_id", 1, 10**9, False, "Patient")
    doctor_id = v.parse_int(data, "assigned_doctor_id", 1, 10**9, False, "Assigned doctor")
    if patient_id and not query_one("SELECT id FROM patients WHERE id = %s", (patient_id,)):
        raise ServiceError("Selected patient was not found.", status=404)
    if doctor_id and not query_one("SELECT id FROM doctors WHERE id = %s", (doctor_id,)):
        raise ServiceError("Selected doctor was not found.", status=404)
    with transaction() as cur:
        code = f"ER-{uuid4().hex[:12].upper()}"
        cur.execute(
            """INSERT INTO emergency_cases
               (case_number, patient_id, patient_name, age, gender, contact_phone,
                priority, complaint, assigned_doctor_id, created_by)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (code, patient_id, name, age, gender, phone, priority, complaint, doctor_id, user_id),
        )
        case_id = cur.lastrowid
    audit(user_id, "CREATE_EMERGENCY_CASE", "emergency_cases", case_id, ip)
    return case_id


def update_emergency_case(case_id, data, user_id, ip=None):
    status = v.choice(data, "status", EMERGENCY_STATES, True, "Status")
    doctor_id = v.parse_int(data, "assigned_doctor_id", 1, 10**9, False, "Assigned doctor")
    if doctor_id and not query_one("SELECT id FROM doctors WHERE id = %s", (doctor_id,)):
        raise ServiceError("Selected doctor was not found.", status=404)
    existing = query_one("SELECT id, assigned_doctor_id FROM emergency_cases WHERE id = %s", (case_id,))
    if not existing:
        raise ServiceError("Emergency case not found.", status=404)
    if doctor_id is None:
        doctor_id = existing["assigned_doctor_id"]
    execute(
        "UPDATE emergency_cases SET status = %s, assigned_doctor_id = %s WHERE id = %s",
        (status, doctor_id, case_id),
    )
    audit(user_id, "UPDATE_EMERGENCY_CASE", "emergency_cases", case_id, ip, status)


def get_reports():
    db = get_db()
    today = date.today().isoformat()
    cutoff = (date.today().replace(day=1) - timedelta(days=5)).isoformat()
    summary = {
        "appointments_today": db.appointments.count_documents({"appointment_date": today}),
        "active_patients": db.patients.count_documents({"is_active": True}),
        "doctors": db.doctors.count_documents({}),
        "active_emergencies": db.emergency_cases.count_documents({"status": {"$in": ["Open", "Under Treatment"]}}),
        "revenue_today": sum(
            float(p.get("amount", 0) or 0)
            for p in db.payments.find({"status": "Success"})
            if str(p.get("paid_at", ""))[:10] == today
        ),
    }
    appointment_totals = {}
    for appointment in db.appointments.find({"appointment_date": {"$gte": cutoff}}):
        month = str(appointment.get("appointment_date", ""))[:7]
        if month:
            totals = appointment_totals.setdefault(month, {"month": month, "appointments": 0, "completed": 0})
            totals["appointments"] += 1
            totals["completed"] += 1 if appointment.get("status") == "Completed" else 0
    appointments = sorted(appointment_totals.values(), key=lambda r: r["month"])
    revenue_totals = {}
    for payment in db.payments.find({"status": "Success"}):
        paid_at = str(payment.get("paid_at", ""))
        if paid_at[:10] >= cutoff:
            month = paid_at[:7]
            revenue_totals[month] = revenue_totals.get(month, 0) + float(payment.get("amount", 0) or 0)
    revenue = [{"month": month, "revenue": amount} for month, amount in sorted(revenue_totals.items())]
    return {"summary": json_rows([summary])[0], "appointments_by_month": json_rows(appointments),
            "revenue_by_month": json_rows(revenue)}
