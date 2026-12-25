"""Seeds departments and fictional demo accounts. Run once from backend/ with the venv active:

    python -m utils.seed

Safe to re-run: existing rows are skipped.
Demo password for every account: Demo@1234
"""
from database import execute, query_one, query_all
from utils.security import hash_password
import random

DEMO_PASSWORD = "Demo@1234"

DEPARTMENTS = [
    ("General Medicine", "Primary and general care"),
    ("Cardiology", "Heart and blood vessel care"),
    ("Neurology", "Brain and nervous system care"),
    ("Orthopedics", "Bones, joints and muscles"),
    ("Pediatrics", "Child health"),
    ("Dermatology", "Skin, hair and nails"),
    ("Gynecology", "Women's health"),
    ("Emergency", "Emergency and trauma care"),
    ("Radiology", "Diagnostic imaging"),
    ("ENT", "Ear, nose and throat care"),
    ("Ophthalmology", "Eye care"),
    ("Psychiatry", "Mental health care"),
    ("Oncology", "Cancer care"),
    ("Urology", "Urinary and kidney care"),
]

DEMO_USERS = [
    ("admin@hms.demo", "System Admin", "9000000001", "admin"),
    ("reception@hms.demo", "Riya Sharma", "9000000002", "receptionist"),
    ("doctor@hms.demo", "Dr. Arjun Mehta", "9000000003", "doctor"),
    ("patient@hms.demo", "Neha Verma", "9000000004", "patient"),
]

LAB_TESTS = [
    ("Complete Blood Count", 350.00),
    ("Blood Glucose", 120.00),
    ("Lipid Profile", 650.00),
    ("Thyroid Profile", 550.00),
]

DEMO_MEDICINES = [
    ("Paracetamol 500 mg", "Analgesic", 2.50, "DEMO-PARA-001"),
    ("Cetirizine 10 mg", "Antihistamine", 3.00, "DEMO-CET-001"),
    ("ORS Sachet", "Rehydration", 18.00, "DEMO-ORS-001"),
]

MEDICINE_CATALOG = [
    ("Amoxicillin 250 mg", "Antibiotic", 8.50),
    ("Amoxicillin 500 mg", "Antibiotic", 12.00),
    ("Azithromycin 250 mg", "Antibiotic", 18.00),
    ("Azithromycin 500 mg", "Antibiotic", 28.00),
    ("Cefixime 200 mg", "Antibiotic", 32.00),
    ("Ciprofloxacin 500 mg", "Antibiotic", 14.00),
    ("Doxycycline 100 mg", "Antibiotic", 10.00),
    ("Metronidazole 400 mg", "Antibiotic", 6.00),
    ("Clindamycin 300 mg", "Antibiotic", 35.00),
    ("Co-amoxiclav 625 mg", "Antibiotic", 30.00),
    ("Ibuprofen 400 mg", "Pain Relief", 4.50),
    ("Diclofenac 50 mg", "Pain Relief", 5.50),
    ("Aceclofenac 100 mg", "Pain Relief", 7.00),
    ("Tramadol 50 mg", "Pain Relief", 16.00),
    ("Aspirin 75 mg", "Pain Relief", 3.50),
    ("Naproxen 250 mg", "Pain Relief", 8.50),
    ("Etodolac 400 mg", "Pain Relief", 12.00),
    ("Meloxicam 7.5 mg", "Pain Relief", 9.00),
    ("Ketorolac 10 mg", "Pain Relief", 11.00),
    ("Etoricoxib 60 mg", "Pain Relief", 14.00),
    ("Cetirizine 5 mg", "Antihistamine", 2.50),
    ("Levocetirizine 5 mg", "Antihistamine", 5.00),
    ("Loratadine 10 mg", "Antihistamine", 6.00),
    ("Fexofenadine 120 mg", "Antihistamine", 12.00),
    ("Chlorpheniramine 4 mg", "Antihistamine", 3.50),
    ("Montelukast 10 mg", "Antiasthmatic", 10.00),
    ("Montelukast 4 mg", "Antiasthmatic", 8.00),
    ("Salbutamol Inhaler", "Antiasthmatic", 175.00),
    ("Budesonide Inhaler", "Antiasthmatic", 220.00),
    ("Theophylline 200 mg", "Antiasthmatic", 9.00),
    ("Omeprazole 20 mg", "Antacid", 5.00),
    ("Pantoprazole 40 mg", "Antacid", 7.50),
    ("Rabeprazole 20 mg", "Antacid", 8.00),
    ("Esomeprazole 40 mg", "Antacid", 18.00),
    ("Famotidine 20 mg", "Antacid", 4.50),
    ("Domperidone 10 mg", "Antacid", 3.50),
    ("Ondansetron 4 mg", "Antiemetic", 8.50),
    ("Ondansetron 8 mg", "Antiemetic", 12.00),
    ("Loperamide 2 mg", "Antidiarrheal", 4.00),
    ("Racecadotril 100 mg", "Antidiarrheal", 15.00),
    ("ORS Lemon Sachet", "Rehydration", 18.50),
    ("ORS Orange Sachet", "Rehydration", 18.50),
    ("Zinc Sulfate 20 mg", "Supplement", 3.50),
    ("Ferrous Sulfate 45 mg", "Iron Supplement", 5.50),
    ("Folic Acid 5 mg", "Vitamin", 3.00),
    ("Vitamin B Complex", "Vitamin", 6.50),
    ("Vitamin C 500 mg", "Vitamin", 7.00),
    ("Vitamin D3 60000 IU", "Vitamin", 28.00),
    ("Calcium Carbonate 500 mg", "Supplement", 8.50),
    ("Calcium + Vitamin D3", "Supplement", 14.00),
    ("Metformin 500 mg", "Antidiabetic", 3.50),
    ("Metformin 850 mg", "Antidiabetic", 5.50),
    ("Glimepiride 1 mg", "Antidiabetic", 6.00),
    ("Glimepiride 2 mg", "Antidiabetic", 7.50),
    ("Sitagliptin 100 mg", "Antidiabetic", 32.00),
    ("Empagliflozin 10 mg", "Antidiabetic", 45.00),
    ("Atorvastatin 10 mg", "Cardiac", 6.50),
    ("Atorvastatin 20 mg", "Cardiac", 9.50),
    ("Rosuvastatin 10 mg", "Cardiac", 11.00),
    ("Amlodipine 5 mg", "Cardiac", 4.50),
    ("Losartan 50 mg", "Cardiac", 7.00),
    ("Telmisartan 40 mg", "Cardiac", 9.00),
    ("Enalapril 5 mg", "Cardiac", 5.50),
    ("Ramipril 5 mg", "Cardiac", 6.50),
    ("Metoprolol 25 mg", "Cardiac", 5.00),
    ("Atenolol 50 mg", "Cardiac", 4.50),
    ("Propranolol 40 mg", "Cardiac", 5.50),
    ("Clopidogrel 75 mg", "Cardiac", 10.00),
    ("Nitroglycerin 0.5 mg", "Cardiac", 12.00),
    ("Levothyroxine 50 mcg", "Hormonal", 8.50),
    ("Levothyroxine 100 mcg", "Hormonal", 10.50),
    ("Prednisolone 10 mg", "Steroid", 7.50),
    ("Hydrocortisone 10 mg", "Steroid", 9.00),
    ("Cetirizine Syrup", "Antihistamine", 42.00),
    ("Paracetamol Syrup", "Analgesic", 38.00),
    ("Ibuprofen Syrup", "Pain Relief", 48.00),
    ("Amoxicillin Syrup", "Antibiotic", 65.00),
    ("Azithromycin Syrup", "Antibiotic", 72.00),
    ("Saline Nasal Drops", "ENT", 55.00),
    ("Xylometazoline Nasal Spray", "ENT", 95.00),
    ("Carboxymethylcellulose Eye Drops", "Ophthalmic", 110.00),
    ("Ciprofloxacin Eye Drops", "Ophthalmic", 85.00),
    ("Moxifloxacin Eye Drops", "Ophthalmic", 125.00),
    ("Clotrimazole Cream", "Dermatology", 65.00),
    ("Betamethasone Cream", "Dermatology", 75.00),
    ("Hydrocortisone Cream", "Dermatology", 58.00),
    ("Mupirocin Ointment", "Dermatology", 95.00),
    ("Permethrin Lotion", "Dermatology", 85.00),
    ("Ketoconazole Shampoo", "Dermatology", 145.00),
    ("Minoxidil 5% Solution", "Dermatology", 260.00),
    ("Diclofenac Gel", "Pain Relief", 90.00),
    ("Povidone Iodine Solution", "Antiseptic", 70.00),
    ("Hydrogen Peroxide Solution", "Antiseptic", 55.00),
    ("Chlorhexidine Mouthwash", "Antiseptic", 120.00),
    ("ORS Powder Pack", "Rehydration", 20.00),
    ("Dextrose 5% 500 ml", "IV Fluid", 65.00),
    ("Normal Saline 500 ml", "IV Fluid", 70.00),
    ("Ringer Lactate 500 ml", "IV Fluid", 75.00),
    ("Insulin Glargine 100 IU", "Antidiabetic", 520.00),
    ("Insulin Aspart 100 IU", "Antidiabetic", 480.00),
]

DOCTOR_PROFILES = [
    ("Dr. Aarav Kapoor", "General Medicine", "General Physician", "MBBS, MD", 10, 500),
    ("Dr. Meera Iyer", "Cardiology", "Cardiologist", "MBBS, DM Cardiology", 12, 900),
    ("Dr. Kabir Singh", "Neurology", "Neurologist", "MBBS, DM Neurology", 9, 850),
    ("Dr. Ananya Bose", "Orthopedics", "Orthopedic Surgeon", "MBBS, MS Orthopedics", 11, 800),
    ("Dr. Vivaan Malhotra", "Pediatrics", "Pediatrician", "MBBS, MD Pediatrics", 8, 600),
    ("Dr. Ishita Rao", "Dermatology", "Dermatologist", "MBBS, MD Dermatology", 7, 650),
    ("Dr. Reyansh Gupta", "Gynecology", "Gynecologist", "MBBS, MS Gynecology", 13, 750),
    ("Dr. Saanvi Nair", "Emergency", "Emergency Medicine", "MBBS, MEM", 6, 700),
    ("Dr. Armaan Shah", "Radiology", "Radiologist", "MBBS, MD Radiology", 10, 800),
    ("Dr. Tara Das", "ENT", "ENT Specialist", "MBBS, MS ENT", 8, 650),
    ("Dr. Ishaan Reddy", "Ophthalmology", "Ophthalmologist", "MBBS, MS Ophthalmology", 14, 750),
    ("Dr. Kavya Menon", "Psychiatry", "Psychiatrist", "MBBS, MD Psychiatry", 9, 850),
    ("Dr. Aditya Joshi", "Oncology", "Medical Oncologist", "MBBS, DM Oncology", 15, 1200),
    ("Dr. Nisha Kulkarni", "Urology", "Urologist", "MBBS, MS Urology", 11, 900),
    ("Dr. Rohan Chawla", "General Medicine", "Family Physician", "MBBS, MD", 7, 550),
    ("Dr. Pooja Saxena", "Cardiology", "Interventional Cardiologist", "MBBS, DM Cardiology", 16, 1100),
    ("Dr. Dev Patel", "Neurology", "Neurophysician", "MBBS, DM Neurology", 8, 900),
    ("Dr. Rhea Jain", "Orthopedics", "Sports Medicine Specialist", "MBBS, MS Orthopedics", 6, 700),
    ("Dr. Neil Fernandes", "Pediatrics", "Neonatologist", "MBBS, MD Pediatrics", 12, 850),
    ("Dr. Simran Kaur", "Dermatology", "Cosmetic Dermatologist", "MBBS, MD Dermatology", 5, 700),
]


def seed():
    for name, desc in DEPARTMENTS:
        execute(
            "INSERT IGNORE INTO departments (name, description) VALUES (%s, %s)",
            (name, desc),
        )

    for name, price in LAB_TESTS:
        execute("INSERT IGNORE INTO lab_tests (test_name, price) VALUES (%s, %s)", (name, price))

    for name, category, price, batch in DEMO_MEDICINES:
        execute(
            "INSERT IGNORE INTO medicines (name, category, unit_price) VALUES (%s, %s, %s)",
            (name, category, price),
        )
        medicine = query_one("SELECT id FROM medicines WHERE name = %s", (name,))
        execute(
            """INSERT IGNORE INTO medicine_inventory
               (medicine_id, batch_number, quantity, expiry_date) VALUES (%s, %s, 50, '2027-12-31')""",
            (medicine["id"], batch),
        )

    for index, (name, category, price) in enumerate(MEDICINE_CATALOG, start=1):
        execute(
            "INSERT IGNORE INTO medicines (name, category, unit_price) VALUES (%s, %s, %s)",
            (name, category, price),
        )
        medicine = query_one("SELECT id FROM medicines WHERE name = %s", (name,))
        execute(
            """INSERT IGNORE INTO medicine_inventory
               (medicine_id, batch_number, quantity, expiry_date) VALUES (%s, %s, 100, '2027-12-31')""",
            (medicine["id"], f"DEMO-MED-{index:03d}"),
        )

    pw = hash_password(DEMO_PASSWORD)
    for email, full_name, phone, role in DEMO_USERS:
        if query_one("SELECT id FROM users WHERE email = %s", (email,)):
            continue
        user_id = execute(
            "INSERT INTO users (email, password_hash, full_name, phone, role) VALUES (%s, %s, %s, %s, %s)",
            (email, pw, full_name, phone, role),
        )
        if role == "patient":
            execute(
                "INSERT INTO patients (user_id, patient_code, full_name, gender, date_of_birth, phone, email, blood_group) "
                "VALUES (%s, 'PAT-000001', %s, 'Female', '1995-04-12', %s, %s, 'O+')",
                (user_id, full_name, phone, email),
            )
        elif role == "receptionist":
            execute("INSERT INTO receptionists (user_id, shift) VALUES (%s, 'Morning')", (user_id,))
        elif role == "doctor":
            dept = query_one("SELECT id FROM departments WHERE name = 'General Medicine'")
            execute(
                "INSERT INTO doctors (user_id, department_id, specialization, qualifications, experience_years, consultation_fee) "
                "VALUES (%s, %s, 'General Physician', 'MBBS, MD', 8, 500.00)",
                (user_id, dept["id"]),
            )

    pw = hash_password(DEMO_PASSWORD)
    for index, profile in enumerate(DOCTOR_PROFILES, start=1):
        full_name, department_name, specialization, qualifications, experience, fee = profile
        email = f"doctor{index:02d}@hms.demo"
        phone = str(random.randint(7000000000, 7999999999))
        user = query_one("SELECT id FROM users WHERE email = %s", (email,))

        if not user:
            user_id = execute(
                "INSERT INTO users (email, password_hash, full_name, phone, role) VALUES (%s, %s, %s, %s, 'doctor')",
                (email, pw, full_name, phone),
            )
        else:
            user_id = user["id"]

        if not query_one("SELECT id FROM doctors WHERE user_id = %s", (user_id,)):
            department = query_one("SELECT id FROM departments WHERE name = %s", (department_name,))
            execute(
                "INSERT INTO doctors "
                "(user_id, department_id, specialization, qualifications, experience_years, consultation_fee) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (user_id, department["id"], specialization, qualifications, experience, fee),
            )

    doctor_rows = query_all("SELECT id FROM doctors")
    for doctor in doctor_rows:
        for day_of_week in range(6):
            execute(
                """INSERT IGNORE INTO doctor_schedules
                   (doctor_id, day_of_week, start_time, end_time, slot_minutes)
                   VALUES (%s, %s, '09:00:00', '17:00:00', 15)""",
                (doctor["id"], day_of_week),
            )
    print("Seed complete. Demo password for all accounts:", DEMO_PASSWORD)


if __name__ == "__main__":
    seed()
