# config.py
import os


# ----------------- PROJECT ROOT -----------------
BASE_DIR = os.path.dirname(__file__)

# ----------------- ASSETS -----------------
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
LOGO_PATH = os.path.join(ASSETS_DIR, "clinic_logo.png")  # PNG

CLINIC_NAME = "AUTO ACCIDENT & CHIROPRACTIC CENTER"
CLINIC_ADDR = "2409 E. Plaza Blvd. National City, CA 91950"
CLINIC_PHONE_FAX = "Phone: (619) 434-7333 Fax: (619) 434-7399"

# ----------------- CASE STORAGE (project-local) -----------------
CASES_ROOT = os.path.join(BASE_DIR, "CASES")

ACTIVE_YEAR = 2026
YEAR_CASES_ROOT = os.path.join(CASES_ROOT, f"{ACTIVE_YEAR}cases")
NEXT_YEAR_CASES_ROOT = os.path.join(CASES_ROOT, f"{ACTIVE_YEAR + 1}cases")

os.makedirs(YEAR_CASES_ROOT, exist_ok=True)
os.makedirs(NEXT_YEAR_CASES_ROOT, exist_ok=True)

# App settings stored at year root
SETTINGS_PATH = os.path.join(YEAR_CASES_ROOT, "_app_settings.json")
AUTOSAVE_DEBOUNCE_MS = 600

# ----------------- NAV / UI PAGES -----------------
# IMPORTANT: Define PAGES only ONCE (do NOT redefine later), or you will overwrite HOI History.
UI_PAGES = [
    "HOI History",
    "Subjectives",
    "Objectives",
    "Diagnosis",
    "Plan",
    "Document Vault",    
]

# ----------------- EXAMS -----------------
EXAMS = ["Initial", "Re-Exam 1", "Review of Findings 1", "Final Exam"]

EXAM_COLORS = {
    "Initial": {"bg": "#E3F2FD", "accent": "#1E88E5"},
    "Re-Exam 1": {"bg": "#E8F5E9", "accent": "#43A047"},
    "Re-Exam 2": {"bg": "#FFFDE7", "accent": "#F9A825"},
    "Final Exam": {"bg": "#FCE4EC", "accent": "#C2185B"},
}

# ----------------- UI OPTIONS -----------------
PAIN_DESCRIPTORS = [
    "Achy", "Sharp", "Dull", "Burning", "Throbbing",
    "Stabbing", "Shooting", "Tight", "Pressure", "Cramping"
]

RADIC_SYMPTOMS = ["None", "Numbness", "Tingling", "Weakness"]

RADIC_LOCATIONS = [
    "(select)",
    "Right hand", "Left hand",
    "Right arm", "Left arm",
    "Right forearm", "Left forearm",
    "Right fingers", "Left fingers",
    "Right leg", "Left leg",
    "Right foot", "Left foot",
    "Right toes", "Left toes",
]

REGION_OPTIONS = ["(none)", "CS", "CS/TS", "TS", "LS", "RUE", "LUE", "RLE", "LLE"]

REGION_LABELS = {
    "CS": "Cervical Spine",
    "CS/TS": "Cervical Thoracic Spine",
    "TS": "Thoracic Spine",
    "LS": "Lumbar Spine",
    "RUE": "Right Upper Extremity",
    "LUE": "Left Upper Extremity",
    "RLE": "Right Lower Extremity",
    "LLE": "Left Lower Extremity",
}

REGION_MUSCLES = {
    "CS": [
        "Upper trapezius",
        "Levator scapulae",
        "Cervical paraspinals",
        "SCM",
        "Scalenes",
        "Suboccipitals",
        "Rhomboids (upper)",
    ],
    "TS": [
        "Thoracic paraspinals",
        "Mid trapezius",
        "Lower trapezius",
        "Rhomboids",
        "Latissimus dorsi",
        "Serratus anterior",
        "Intercostals",
    ],
    "LS": [
        "Lumbar paraspinals",
        "Quadratus lumborum",
        "Gluteus medius",
        "Gluteus maximus",
        "Piriformis",
        "Hip flexors (iliopsoas)",
        "Hamstrings (proximal)",
    ],
    "RUE": [
        "Deltoid",
        "Biceps",
        "Triceps",
        "Forearm flexors",
        "Forearm extensors",
        "Rotator cuff",
        "Pectoralis",
    ],
    "LUE": [
        "Deltoid",
        "Biceps",
        "Triceps",
        "Forearm flexors",
        "Forearm extensors",
        "Rotator cuff",
        "Pectoralis",
    ],
    "RLE": [
        "Gluteals",
        "Quadriceps",
        "Hamstrings",
        "Calf (gastrocnemius/soleus)",
        "Tibialis anterior",
        "Peroneals",
    ],
    "LLE": [
        "Gluteals",
        "Quadriceps",
        "Hamstrings",
        "Calf (gastrocnemius/soleus)",
        "Tibialis anterior",
        "Peroneals",
    ],
}

# ----------------- PATIENT CHART SUBFOLDERS -----------------
PATIENT_SUBDIR_EXAMS = "exams"
PATIENT_SUBDIR_PDFS = "pdfs"
PATIENT_SUBDIR_ROFS = "rofs"
PATIENT_SUBDIR_INFO = "patient_info"
PATIENT_SUBDIR_IMAGING = "imaging"
PATIENT_SUBDIR_ATTORNEY = "attorney"
PATIENT_SUBDIR_BILLING = "billing"
PATIENT_SUBDIR_MESSAGES = "messages"

