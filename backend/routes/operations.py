from flask import Blueprint, request, session

from middleware.auth import api_response, csrf_guard, login_required, role_required
from services import operations_service as ops
from services.auth_service import ServiceError

operations_bp = Blueprint("operations", __name__, url_prefix="/api")


def _json():
    return request.get_json(silent=True) or {}


def _call(action, *args):
    try:
        return api_response(True, action(*args))
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.get("/appointments")
@login_required
@role_required("admin", "receptionist", "doctor", "patient")
def appointments():
    return _call(ops.list_appointments, session["role"], session["user_id"])


@operations_bp.get("/appointments/availability")
@login_required
@role_required("admin", "receptionist", "doctor", "patient")
def appointment_availability():
    return _call(
        ops.list_available_appointment_slots,
        request.args.get("doctor_id"),
        request.args.get("date"),
    )


@operations_bp.post("/appointments")
@csrf_guard
@login_required
@role_required("admin", "receptionist", "patient")
def create_appointment():
    try:
        appointment_id = ops.create_appointment(
            _json(), session["role"], session["user_id"], request.remote_addr
        )
        return api_response(True, {"id": appointment_id, "message": "Appointment booked."}, status=201)
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.patch("/appointments/<int:appointment_id>")
@csrf_guard
@login_required
@role_required("admin", "receptionist", "doctor", "patient")
def update_appointment(appointment_id):
    try:
        ops.update_appointment(
            appointment_id, _json().get("status"), session["role"],
            session["user_id"], request.remote_addr,
        )
        return api_response(True, {"message": "Appointment updated."})
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.get("/medical-records")
@login_required
@role_required("admin", "receptionist", "doctor", "patient")
def medical_records():
    return _call(ops.list_medical_records, session["role"], session["user_id"])


@operations_bp.post("/medical-records")
@csrf_guard
@login_required
@role_required("doctor")
def create_medical_record():
    try:
        record_id = ops.create_medical_record(
            _json(), session["role"], session["user_id"], request.remote_addr
        )
        return api_response(True, {"id": record_id, "message": "Medical record saved."}, status=201)
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.patch("/medical-records/<int:record_id>")
@csrf_guard
@login_required
@role_required("doctor")
def update_medical_record(record_id):
    try:
        ops.update_medical_record(
            record_id, _json(), session["role"], session["user_id"], request.remote_addr
        )
        return api_response(True, {"message": "Medical record updated."})
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.get("/checkups")
@login_required
@role_required("receptionist", "doctor")
def patient_checkups():
    return _call(ops.list_patient_checkups, session["role"], session["user_id"])


@operations_bp.post("/checkups")
@csrf_guard
@login_required
@role_required("receptionist")
def create_patient_checkup():
    try:
        checkup_id = ops.create_patient_checkup(
            _json(), session["role"], session["user_id"], request.remote_addr
        )
        return api_response(
            True, {"id": checkup_id, "message": "Patient checkup sent to the doctor."}, status=201
        )
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.patch("/checkups/<int:checkup_id>")
@csrf_guard
@login_required
@role_required("doctor")
def update_patient_checkup(checkup_id):
    try:
        ops.update_patient_checkup(
            checkup_id, _json().get("status"), session["role"],
            session["user_id"], request.remote_addr,
        )
        return api_response(True, {"message": "Checkup status updated."})
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.get("/laboratory")
@login_required
@role_required("admin", "receptionist", "doctor", "patient")
def laboratory():
    return _call(ops.list_laboratory, session["role"], session["user_id"])


@operations_bp.get("/laboratory/tests")
@login_required
def laboratory_catalog():
    return _call(ops.list_lab_tests)


@operations_bp.post("/laboratory")
@csrf_guard
@login_required
@role_required("doctor")
def create_lab_request():
    try:
        report_id = ops.create_lab_request(
            _json(), session["role"], session["user_id"], request.remote_addr
        )
        return api_response(True, {"id": report_id, "message": "Laboratory test requested."}, status=201)
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.patch("/laboratory/<int:report_id>")
@csrf_guard
@login_required
@role_required("admin", "receptionist")
def update_lab_report(report_id):
    try:
        ops.update_lab_report(report_id, _json(), session["role"], session["user_id"], request.remote_addr)
        return api_response(True, {"message": "Laboratory report updated."})
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.get("/pharmacy")
@login_required
def pharmacy():
    return _call(ops.list_pharmacy)


@operations_bp.post("/pharmacy")
@csrf_guard
@login_required
@role_required("admin", "receptionist")
def restock_medicine():
    try:
        medicine_id = ops.restock_medicine(_json(), session["user_id"], request.remote_addr)
        return api_response(True, {"id": medicine_id, "message": "Medicine stock saved."}, status=201)
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.get("/prescriptions")
@login_required
@role_required("admin", "receptionist", "doctor", "patient")
def prescriptions():
    return _call(ops.list_prescriptions, session["role"], session["user_id"])


@operations_bp.post("/prescriptions")
@csrf_guard
@login_required
@role_required("doctor")
def create_prescription():
    try:
        prescription_id = ops.create_prescription(
            _json(), session["role"], session["user_id"], request.remote_addr
        )
        return api_response(
            True, {"id": prescription_id, "message": "Prescription issued."}, status=201
        )
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.get("/billing")
@login_required
@role_required("admin", "receptionist", "doctor", "patient")
def billing():
    return _call(ops.list_bills, session["role"], session["user_id"])


@operations_bp.get("/billing/<int:bill_id>/items")
@login_required
@role_required("admin", "receptionist", "doctor", "patient")
def bill_items(bill_id):
    return _call(ops.list_bill_items, bill_id, session["role"], session["user_id"])


@operations_bp.patch("/billing/items/<int:item_id>/dispense")
@csrf_guard
@login_required
@role_required("admin", "receptionist")
def dispense_bill_item(item_id):
    try:
        ops.dispense_bill_item(item_id, session["user_id"], request.remote_addr)
        return api_response(True, {"message": "Medicine marked as dispensed."})
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.get("/billing/<int:bill_id>/payments")
@login_required
@role_required("receptionist")
def bill_payments(bill_id):
    return _call(ops.list_bill_payments, bill_id)


@operations_bp.patch("/billing/payments/<int:payment_id>")
@csrf_guard
@login_required
@role_required("receptionist")
def update_payment_mode(payment_id):
    try:
        ops.update_payment_method(
            payment_id, _json(), session["user_id"], request.remote_addr
        )
        return api_response(True, {"message": "Payment mode updated."})
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.post("/billing")
@csrf_guard
@login_required
@role_required("admin", "receptionist", "doctor")
def create_bill():
    try:
        bill_id = ops.create_bill(_json(), session["user_id"], request.remote_addr)
        return api_response(True, {"id": bill_id, "message": "Bill created."}, status=201)
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.post("/billing/<int:bill_id>/payments")
@csrf_guard
@login_required
@role_required("receptionist")
def record_payment(bill_id):
    try:
        reference = ops.record_payment(
            bill_id, _json(), session["role"], session["user_id"], request.remote_addr
        )
        return api_response(True, {"transaction_ref": reference, "message": "Payment recorded."}, status=201)
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.get("/emergency")
@login_required
@role_required("admin", "receptionist", "doctor")
def emergency_cases():
    return _call(ops.list_emergency_cases)


@operations_bp.post("/emergency")
@csrf_guard
@login_required
@role_required("admin", "receptionist")
def create_emergency_case():
    try:
        case_id = ops.create_emergency_case(_json(), session["user_id"], request.remote_addr)
        return api_response(True, {"id": case_id, "message": "Emergency case registered."}, status=201)
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.patch("/emergency/<int:case_id>")
@csrf_guard
@login_required
@role_required("admin", "receptionist")
def update_emergency_case(case_id):
    try:
        ops.update_emergency_case(case_id, _json(), session["user_id"], request.remote_addr)
        return api_response(True, {"message": "Emergency case updated."})
    except ServiceError as error:
        return api_response(False, error=str(error), status=error.status)


@operations_bp.get("/reports")
@login_required
@role_required("admin", "receptionist")
def reports():
    return _call(ops.get_reports)
