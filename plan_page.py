# HOI.py

# This page is just a previous copy

# You can delete this page if necessary



import re

def _next_number(existing: list[str], prefix: str) -> int:
    # prefix example: "Re-Exam" or "Review of Findings"
    pat = re.compile(rf"^\s*{re.escape(prefix)}\s+(\d+)\s*$", re.IGNORECASE)
    nums = []
    for name in existing:
        m = pat.match((name or "").strip())
        if m:
            try:
                nums.append(int(m.group(1)))
            except Exception:
                pass
    return (max(nums) + 1) if nums else 1



def add_reexam(self):
    n = _next_number(self.exam_names, "Re-Exam")
    new_name = f"Re-Exam {n}"
    self._create_exam(new_name)   # you implement using your existing exam/page creation logic
    self._rebuild_exam_buttons()  # redraw the top row

def add_rof(self):
    n = _next_number(self.exam_names, "Review of Findings")
    new_name = f"Review of Findings {n}"
    self._create_exam(new_name)
    self._rebuild_exam_buttons()










import tkinter as tk
from tkinter import ttk, messagebox

AUTO_MOI_TAG = "[AUTO:MOI]"


def _clean(s: str) -> str:
    return (s or "").strip()


def _dedupe_preserve_order(items):
    seen = set()
    out = []
    for x in items or []:
        s = _clean(x)
        k = s.lower()
        if not s or k in seen:
            continue
        seen.add(k)
        out.append(s)
    return out


class HOIPage(ttk.Frame):
    """
    Dropdown-driven HOI page with auto-generated MOI narrative that stays editable.

    Goals:
    - MOI Text widget and moi_var ALWAYS match (UI == JSON == PDF).
    - Auto-generation only overwrites when MOI is blank OR still marked auto-generated.
    - Provider can edit MOI freely without it being overwritten.
    - Optional: injured regions from Subjectives via set_regions_provider().
    - Optional: patient info (first name / DOI / sex) via set_patient_provider().

    Export keys kept HOIpdf.py-compatible:
      history.moi
      doi.date
      type.injury_type
      prior_care.text
      meds.text
      diagnostics.text
      other.text

    Structured data saved under "struct" for future use.
    """

    # -----------------------------
    # Options
    # -----------------------------
    INJURY_TYPES = ["(none)", "Auto Accident", "Slip and Fall", "Dog Bite", "Work Injury", "Other"]

    SEX_OPTIONS = ["(unknown)", "Female", "Male"]

    # Auto Accident specifics
    AA_ACCIDENT_TYPES = ["Moving Vehicle Accident", "Parked Vehicle Accident", "Intersection Accident", "Other"]
    AA_OTHER_VEHICLE_PART = ["front", "rear", "left side", "right side"]
    AA_PATIENT_SIDE = ["driver side", "passenger side", "front", "rear"]
    AA_RESEMBLES = ["rear-end", "T-bone", "head-on", "sideswipe", "other"]

    # Slip/Fall specifics
    SF_CIRCUMSTANCES = ["(none)", "Slip", "Trip", "Missed step", "Uneven surface", "Wet floor", "Other"]
    SF_LANDING = ["(none)", "Back", "Side", "Front", "Knee", "Hand/Wrist", "Other"]

    # Dog bite specifics
    DB_LOCATION = ["(none)", "Hand", "Forearm", "Arm", "Leg", "Thigh", "Foot/Ankle", "Other"]
    DB_SEVERITY = ["(none)", "Superficial", "Puncture", "Laceration", "Other"]

    # Care / Treatment
    TREATMENT_RECEIVED = ["Did not receive", "Did receive"]
    CARE_SETTING = ["(none)", "Hospital", "Urgent Care", "Primary MD", "ER", "Chiropractic", "Physical Therapy", "Other"]

    # Medications
    MEDS_PRESCRIBED = ["Was not prescribed", "Was prescribed"]
    MED_CLASSES = [
        "Muscle Relaxers",
        "Anti-Inflammatories (NSAIDs)",
        "Pain Medications",
        "Steroids",
        "Injections",
        "Topical/Pain Patches",
        "Other",
    ]

    # Imaging
    IMAGING_DONE = ["No imaging", "Imaging performed"]
    IMAGING_TYPES = ["X-rays", "MRI", "CT", "Ultrasound", "Other"]
    IMAGING_BODYPART = [
        "(none)",
        "Cervical Spine", "Thoracic Spine", "Lumbar Spine",
        "Shoulder", "Elbow", "Wrist/Hand",
        "Hip", "Knee", "Ankle/Foot",
        "Other",
    ]

    # Clinical course
    COURSE = ["Improving", "Staying the same", "Getting worse"]

    def __init__(self, parent, on_change_callback):
        super().__init__(parent)
        self.on_change_callback = on_change_callback

        # Optional providers
        self._regions_provider = None
        self._patient_provider = None  # ✅ IMPORTANT: prevents AttributeError

        # Internal guard
        self._loading = False

        # Track Text widgets so we can flush/push values reliably
        self._text_bindings: list[tuple[tk.Text, tk.StringVar]] = []
        self._moi_text: tk.Text | None = None

        # ----------------
        # Vars (PDF-compatible keys)
        # ----------------
        self.active_block = tk.StringVar(value="History of Injury")

        self.moi_var = tk.StringVar(value="")               # history.moi
        self.doi_var = tk.StringVar(value="")               # doi.date (still saved for compatibility)
        self.injury_type_var = tk.StringVar(value="(none)") # type.injury_type

        self.prior_care_var = tk.StringVar(value="")        # prior_care.text (legacy notes)
        self.meds_var = tk.StringVar(value="")              # meds.text (legacy notes)
        self.diagnostics_var = tk.StringVar(value="")       # diagnostics.text (legacy notes)
        self.other_notes_var = tk.StringVar(value="")       # other.text

        # Patient personalization (also saved in struct)
        self.sex_var = tk.StringVar(value=self.SEX_OPTIONS[0])  # "(unknown)" by default

        # ----------------
        # Structured dropdown vars
        # ----------------
        self.course_var = tk.StringVar(value=self.COURSE[0])

        # treatment
        self.treatment_received_var = tk.StringVar(value=self.TREATMENT_RECEIVED[0])
        self.care_setting_var = tk.StringVar(value="(none)")
        self.facility_name_var = tk.StringVar(value="")

        # meds
        self.meds_prescribed_var = tk.StringVar(value=self.MEDS_PRESCRIBED[0])
        self._meds_selected: list[str] = []
        self._meds_listbox: tk.Listbox | None = None

        # imaging
        self.imaging_done_var = tk.StringVar(value=self.IMAGING_DONE[0])
        self._imaging_selected: list[str] = []
        self._imaging_listbox: tk.Listbox | None = None
        self.imaging_bodypart_var = tk.StringVar(value="(none)")

        # auto accident specifics
        self.aa_moving_var = tk.StringVar(value=self.AA_ACCIDENT_TYPES[0])
        self.aa_other_part_var = tk.StringVar(value=self.AA_OTHER_VEHICLE_PART[0])
        self.aa_patient_side_var = tk.StringVar(value=self.AA_PATIENT_SIDE[0])
        self.aa_resembles_var = tk.StringVar(value=self.AA_RESEMBLES[0])

        # slip/fall
        self.sf_circumstance_var = tk.StringVar(value=self.SF_CIRCUMSTANCES[0])
        self.sf_landing_var = tk.StringVar(value=self.SF_LANDING[0])

        # dog bite
        self.db_location_var = tk.StringVar(value=self.DB_LOCATION[0])
        self.db_severity_var = tk.StringVar(value=self.DB_SEVERITY[0])

        # Build + wire
        self._build_ui()
        self._wire_traces()
        self._show_block("History of Injury")

        # Initial draft (won't overwrite provider edits)
        self._regen_moi_draft(overwrite_if_auto=True)

    # ---------------- Public hooks ----------------

    def set_regions_provider(self, fn):
        """fn returns list[str] of injured region labels (pretty)."""
        self._regions_provider = fn
        self._regen_moi_draft(overwrite_if_auto=True)

    def set_patient_provider(self, fn):
        """
        fn returns dict like:
          {"first": "Maria", "doi": "12/12/2025", "sex": "Female"}
        Keys optional.
        """
        self._patient_provider = fn
        self._regen_moi_draft(overwrite_if_auto=True)

    # ---------------- Save helpers ----------------

    def _changed(self):
        if callable(self.on_change_callback):
            self.on_change_callback()

    def _wire_traces(self):
        # These trigger regeneration (but do NOT trace moi_var to regeneration)
        regen_drivers = [
            self.doi_var,
            self.injury_type_var,
            self.sex_var,  # ✅ regenerate on sex change

            self.course_var,

            self.treatment_received_var, self.care_setting_var, self.facility_name_var,
            self.meds_prescribed_var,
            self.imaging_done_var, self.imaging_bodypart_var,

            self.aa_moving_var, self.aa_other_part_var, self.aa_patient_side_var, self.aa_resembles_var,
            self.sf_circumstance_var, self.sf_landing_var,
            self.db_location_var, self.db_severity_var,
        ]
        for v in regen_drivers:
            v.trace_add("write", lambda *_: self._on_any_struct_changed())

        # Autosave only — should NOT regenerate MOI
        autosave_only = [
            self.moi_var,
            self.prior_care_var, self.meds_var, self.diagnostics_var, self.other_notes_var,
            self.active_block,
        ]
        for v in autosave_only:
            v.trace_add("write", lambda *_: self._changed())

    def _on_any_struct_changed(self):
        if self._loading:
            return
        self._regen_moi_draft(overwrite_if_auto=True)
        self._changed()

    def _bind_text_to_var(self, widget: tk.Text, var: tk.StringVar):
        """Text widget -> StringVar sync (typing/paste/focus-out/modified)."""
        self._text_bindings.append((widget, var))

        def flush():
            try:
                var.set(widget.get("1.0", "end-1c"))
            except Exception:
                return

        def flush_and_changed(_evt=None):
            flush()
            self._changed()

        widget.bind("<KeyRelease>", flush_and_changed)
        widget.bind("<FocusOut>", flush_and_changed)
        widget.bind("<<Paste>>", lambda e: self.after(1, flush_and_changed))
        widget.bind("<<Cut>>", lambda e: self.after(1, flush_and_changed))

        def on_modified(_evt=None):
            try:
                if widget.edit_modified():
                    widget.edit_modified(False)
                    flush_and_changed()
            except Exception:
                pass

        widget.bind("<<Modified>>", on_modified)

    def _flush_all_text_widgets(self):
        for w, v in self._text_bindings:
            try:
                v.set(w.get("1.0", "end-1c"))
            except Exception:
                pass

    def _push_vars_into_text_widgets(self):
        for w, v in self._text_bindings:
            try:
                w.delete("1.0", "end")
                w.insert("1.0", v.get() or "")
                try:
                    w.edit_modified(False)
                except Exception:
                    pass
            except Exception:
                pass

    # ---------------- Patient helpers (requested #3) ----------------

    def _patient_ctx(self) -> dict:
        ctx = {"first": "", "sex": "", "doi": ""}
        if callable(self._patient_provider):
            try:
                d = self._patient_provider() or {}
                ctx["first"] = _clean(d.get("first", "")) or _clean(d.get("first_name", ""))
                ctx["sex"] = _clean(d.get("sex", ""))
                ctx["doi"] = _clean(d.get("doi", ""))
            except Exception:
                pass

        # HOI-local sex overrides provider if chosen
        if _clean(self.sex_var.get()) not in ("", "(unknown)"):
            ctx["sex"] = _clean(self.sex_var.get())

        # DOI local overrides provider if entered
        if _clean(self.doi_var.get()):
            ctx["doi"] = _clean(self.doi_var.get())

        return ctx

    def _pronouns(self, sex: str) -> dict:
        s = (sex or "").strip().lower()
        if s.startswith("m"):
            return {"subj": "he", "obj": "him", "poss": "his"}
        if s.startswith("f"):
            return {"subj": "she", "obj": "her", "poss": "her"}
        return {"subj": "they", "obj": "them", "poss": "their"}

    def _who(self, first: str) -> str:
        return first if first else "The patient"

    def _reports(self, first: str) -> str:
        return f"{self._who(first)} reports" if first else "The patient reports"

    def _states(self, first: str) -> str:
        return f"{self._who(first)} states" if first else "The patient states"

    # ---------------- MOI generation ----------------

    def _moi_is_auto_or_blank(self) -> bool:
        t = _clean(self.moi_var.get())
        return (not t) or (AUTO_MOI_TAG in t)

    def set_moi_text(self, text: str, overwrite_if_auto: bool = True):
        """
        Single source of truth:
        - sets moi_var (used by JSON/PDF)
        - pushes same text to MOI Text widget (UI matches export)
        - respects overwrite_if_auto
        """
        if overwrite_if_auto and not self._moi_is_auto_or_blank():
            return

        text = text or ""
        self.moi_var.set(text)

        if self._moi_text is not None and self._moi_text.winfo_exists():
            self._moi_text.delete("1.0", "end")
            self._moi_text.insert("1.0", text)
            try:
                self._moi_text.edit_modified(False)
            except Exception:
                pass

    def _injured_regions_from_provider(self) -> list[str]:
        if callable(self._regions_provider):
            try:
                vals = self._regions_provider() or []
                return _dedupe_preserve_order(vals)
            except Exception:
                return []
        return []

    def _regen_moi_draft(self, overwrite_if_auto: bool = True):
        injury = _clean(self.injury_type_var.get())
        if not injury or injury == "(none)":
            if overwrite_if_auto and self._moi_is_auto_or_blank():
                self.set_moi_text("", overwrite_if_auto=True)
            return

        # requested #6: ctx + pronouns
        ctx = self._patient_ctx()
        first = ctx.get("first", "")
        sex = ctx.get("sex", "")
        pro = self._pronouns(sex)

        doi = _clean(ctx.get("doi", "")) or "____/____/________"

        # ----- Opening by type -----
        if injury == "Auto Accident":
            opening = (
                f"{self._reports(first)} {pro['subj']} was involved in a {self.aa_moving_var.get().strip().lower()} on {doi}, "
                f"in which the {self.aa_other_part_var.get().strip().lower()} part of the other vehicle "
                f"struck {pro['poss']} vehicle on the {self.aa_patient_side_var.get().strip().lower()}. "
                f"This mechanism most closely resembles a {self.aa_resembles_var.get().strip().lower()} collision."
            )
        elif injury == "Slip and Fall":
            parts = [f"{self._reports(first)} {pro['subj']} sustained injuries due to a slip and fall event on {doi}."]
            circ = self.sf_circumstance_var.get()
            land = self.sf_landing_var.get()
            if circ and circ != "(none)":
                parts.append(f"{self._states(first)} the event involved a {circ.strip().lower()}.")
            if land and land != "(none)":
                parts.append(f"{self._reports(first)} {pro['subj']} landed primarily on the {land.strip().lower()}.")
            opening = " ".join(parts)
        elif injury == "Dog Bite":
            parts = [f"{self._reports(first)} {pro['subj']} sustained injuries due to a dog bite on {doi}."]
            loc = self.db_location_var.get()
            sev = self.db_severity_var.get()
            if loc and loc != "(none)":
                parts.append(f"{self._states(first)} the bite involved the {loc.strip().lower()}.")
            if sev and sev != "(none)":
                parts.append(f"{self._states(first)} the bite was {sev.strip().lower()}.")
            opening = " ".join(parts)
        elif injury == "Work Injury":
            opening = f"{self._reports(first)} {pro['subj']} sustained injuries during a work-related incident on {doi}."
        else:
            opening = f"{self._reports(first)} the following mechanism of injury on {doi}."

        # ----- Care received -----
        if self.treatment_received_var.get() == "Did receive":
            setting = self.care_setting_var.get()
            fac = _clean(self.facility_name_var.get())
            if setting and setting != "(none)":
                care_line = f"{self._reports(first)} {pro['subj']} received medical treatment at a {setting.strip().lower()}"
                care_line += f", namely at {fac}." if fac else "."
            else:
                care_line = f"{self._reports(first)} {pro['subj']} received medical treatment for the current injuries."
        else:
            care_line = f"{self._reports(first)} {pro['subj']} did not receive medical treatment for the current injuries."

        # ----- Medications -----
        if self.meds_prescribed_var.get() == "Was prescribed":
            if self._meds_selected:
                meds_line = (
                    f"{self._reports(first)} {pro['subj']} was prescribed medications including "
                    + ", ".join(self._meds_selected)
                    + "."
                )
            else:
                meds_line = f"{self._reports(first)} {pro['subj']} was prescribed medications."
        else:
            meds_line = f"{self._reports(first)} {pro['subj']} was not prescribed medications."

        # ----- Imaging -----
        if self.imaging_done_var.get() == "Imaging performed":
            img = ", ".join(self._imaging_selected) if self._imaging_selected else "imaging"
            bp = self.imaging_bodypart_var.get()
            if bp and bp != "(none)":
                imaging_line = f"{self._states(first)} {pro['subj']} underwent imaging studies in the form of {img} involving the {bp.strip().lower()}."
            else:
                imaging_line = f"{self._states(first)} {pro['subj']} underwent imaging studies in the form of {img}."
        else:
            imaging_line = f"{self._reports(first)} no imaging studies were performed for the current injuries."

        # ----- Course -----
        course = _clean(self.course_var.get())
        course_line = f"{self._states(first)} {pro['subj']} is {course.lower()}." if course else ""

        # ----- Regions from Subjectives (optional) -----
        regions = self._injured_regions_from_provider()
        if regions:
            regions_line = f"{self._reports(first)} injuries to the following body regions: " + ", ".join(regions) + "."
        else:
            regions_line = f"{self._reports(first)} injuries to the following body regions: (not specified)."

        draft = "\n\n".join(
            p for p in (
                opening,
                care_line,
                meds_line,
                imaging_line,
                course_line,
                regions_line,
                AUTO_MOI_TAG,
            )
            if _clean(p)
        )

        self.set_moi_text(draft, overwrite_if_auto=overwrite_if_auto)

    # ---------------- UI ----------------

    def _build_ui(self):
        padx = 10

        # ----- Block button row -----
        top = ttk.Frame(self)
        top.pack(fill="x", padx=padx, pady=(10, 6))

        ttk.Label(top, text="HOI Blocks:").pack(side="left", padx=(0, 8))

        self.block_buttons = ttk.Frame(top)
        self.block_buttons.pack(side="left", fill="x", expand=True)

        def add_btn(name):
            ttk.Button(self.block_buttons, text=name, command=lambda n=name: self._show_block(n)).pack(side="left", padx=4)

        add_btn("History of Injury")
        add_btn("Date of Injury")
        add_btn("Type of Injury")
        add_btn("Prior Care")
        add_btn("Medications")
        add_btn("Diagnostics")
        add_btn("Other Notes")

        # ----- Container with stacked frames -----
        self.container = ttk.Frame(self)
        self.container.pack(fill="both", expand=True, padx=padx, pady=(0, 10))
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self.frames = {
            "History of Injury": self._build_history_block(self.container),
            "Date of Injury": self._build_doi_block(self.container),
            "Type of Injury": self._build_type_block(self.container),
            "Prior Care": self._build_prior_care_block(self.container),
            "Medications": self._build_meds_block(self.container),
            "Diagnostics": self._build_diagnostics_block(self.container),
            "Other Notes": self._build_other_block(self.container),
        }

        for f in self.frames.values():
            f.grid(row=0, column=0, sticky="nsew")

    def _show_block(self, name: str):
        if name in self.frames:
            self.active_block.set(name)
            self.frames[name].tkraise()
            self._changed()

    # ---------------- Blocks ----------------

    def _build_history_block(self, parent):
        f = ttk.LabelFrame(parent, text="History of Injury")

        ttk.Label(f, text="Mechanism of Injury (MOI):").pack(anchor="w", padx=10, pady=(10, 4))

        txt = tk.Text(f, height=10, wrap="word")
        txt.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self._moi_text = txt
        txt.insert("1.0", self.moi_var.get() or "")
        self._bind_text_to_var(txt, self.moi_var)
        return f

    def _build_doi_block(self, parent):
        f = ttk.LabelFrame(parent, text="Date of Injury / Patient Info")

        ttk.Label(f, text="Date of Injury (MM/DD/YYYY):").grid(row=0, column=0, sticky="w", padx=10, pady=10)
        ttk.Entry(f, textvariable=self.doi_var, width=18).grid(row=0, column=1, sticky="w", padx=10, pady=10)

        ttk.Label(f, text="Sex (for pronouns in MOI):").grid(row=1, column=0, sticky="w", padx=10, pady=(0, 10))
        ttk.Combobox(
            f,
            textvariable=self.sex_var,
            values=self.SEX_OPTIONS,
            state="readonly",
            width=18
        ).grid(row=1, column=1, sticky="w", padx=10, pady=(0, 10))

        ttk.Label(
            f,
            text="Tip: if DOI and sex already exist in demographics, HOI can auto-pull them via set_patient_provider().",
            foreground="gray",
        ).grid(row=2, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 10))

        f.grid_columnconfigure(2, weight=1)
        return f

    def _build_type_block(self, parent):
        f = ttk.LabelFrame(parent, text="Type of Injury")

        # ✅ requested #5: Male/Female click UI at top of this block
        ttk.Label(f, text="Sex (for narrative pronouns):").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 4))

        sex_row = ttk.Frame(f)
        sex_row.grid(row=0, column=1, sticky="w", padx=10, pady=(10, 4))

        ttk.Radiobutton(sex_row, text="Male", value="Male", variable=self.sex_var).pack(side="left")
        ttk.Radiobutton(sex_row, text="Female", value="Female", variable=self.sex_var).pack(side="left", padx=(10, 0))
        ttk.Radiobutton(sex_row, text="Unknown", value="(unknown)", variable=self.sex_var).pack(side="left", padx=(10, 0))

        # shift "Type:" down by 1
        ttk.Label(f, text="Type:").grid(row=1, column=0, sticky="w", padx=10, pady=10)
        ttk.Combobox(
            f,
            textvariable=self.injury_type_var,
            values=self.INJURY_TYPES,
            state="readonly",
            width=18
        ).grid(row=1, column=1, sticky="w", padx=10, pady=10)

        # panel now row=2
        panel = ttk.Frame(f)
        panel.grid(row=2, column=0, columnspan=4, sticky="ew", padx=10, pady=(0, 10))
        panel.grid_columnconfigure(1, weight=1)

        # --- Auto Accident ---
        aa = ttk.LabelFrame(panel, text="Auto Accident Details")
        aa.grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 10))
        aa.grid_columnconfigure(1, weight=1)

        ttk.Label(aa, text="Accident type:").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(aa, textvariable=self.aa_moving_var, values=self.AA_ACCIDENT_TYPES, state="readonly", width=26)\
            .grid(row=0, column=1, sticky="w", padx=8, pady=6)

        ttk.Label(aa, text="Other vehicle impact area:").grid(row=1, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(aa, textvariable=self.aa_other_part_var, values=self.AA_OTHER_VEHICLE_PART, state="readonly", width=26)\
            .grid(row=1, column=1, sticky="w", padx=8, pady=6)

        ttk.Label(aa, text="Struck patient vehicle on:").grid(row=2, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(aa, textvariable=self.aa_patient_side_var, values=self.AA_PATIENT_SIDE, state="readonly", width=26)\
            .grid(row=2, column=1, sticky="w", padx=8, pady=6)

        ttk.Label(aa, text="Resembles:").grid(row=3, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(aa, textvariable=self.aa_resembles_var, values=self.AA_RESEMBLES, state="readonly", width=26)\
            .grid(row=3, column=1, sticky="w", padx=8, pady=6)

        # --- Slip/Fall ---
        sf = ttk.LabelFrame(panel, text="Slip and Fall Details")
        sf.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(0, 10))
        sf.grid_columnconfigure(1, weight=1)

        ttk.Label(sf, text="Circumstance:").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(sf, textvariable=self.sf_circumstance_var, values=self.SF_CIRCUMSTANCES, state="readonly", width=26)\
            .grid(row=0, column=1, sticky="w", padx=8, pady=6)

        ttk.Label(sf, text="Primary landing area:").grid(row=1, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(sf, textvariable=self.sf_landing_var, values=self.SF_LANDING, state="readonly", width=26)\
            .grid(row=1, column=1, sticky="w", padx=8, pady=6)

        # --- Dog bite ---
        db = ttk.LabelFrame(panel, text="Dog Bite Details")
        db.grid(row=2, column=0, columnspan=4, sticky="ew")
        db.grid_columnconfigure(1, weight=1)

        ttk.Label(db, text="Bite location:").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(db, textvariable=self.db_location_var, values=self.DB_LOCATION, state="readonly", width=26)\
            .grid(row=0, column=1, sticky="w", padx=8, pady=6)

        ttk.Label(db, text="Bite severity:").grid(row=1, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(db, textvariable=self.db_severity_var, values=self.DB_SEVERITY, state="readonly", width=26)\
            .grid(row=1, column=1, sticky="w", padx=8, pady=6)

        # --- Course (common) ---
        course = ttk.LabelFrame(panel, text="Clinical Course (Common)")
        course.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        course.grid_columnconfigure(1, weight=1)

        ttk.Label(course, text="Course:").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(course, textvariable=self.course_var, values=self.COURSE, state="readonly", width=26)\
            .grid(row=0, column=1, sticky="w", padx=8, pady=6)

        def update_type_panels(*_):
            t = self.injury_type_var.get()
            for frame in (aa, sf, db):
                frame.grid_remove()
            if t == "Auto Accident":
                aa.grid()
            elif t == "Slip and Fall":
                sf.grid()
            elif t == "Dog Bite":
                db.grid()

        self.injury_type_var.trace_add("write", lambda *_: update_type_panels())
        update_type_panels()

        f.grid_columnconfigure(3, weight=1)
        return f

    def _build_prior_care_block(self, parent):
        f = ttk.LabelFrame(parent, text="Prior Care / Treatment (Structured)")

        ttk.Label(f, text="Medical treatment for current injuries:").grid(row=0, column=0, sticky="w", padx=10, pady=10)
        ttk.Combobox(
            f, textvariable=self.treatment_received_var, values=self.TREATMENT_RECEIVED, state="readonly", width=18
        ).grid(row=0, column=1, sticky="w", padx=10, pady=10)

        ttk.Label(f, text="Treatment setting:").grid(row=1, column=0, sticky="w", padx=10, pady=(0, 10))
        ttk.Combobox(
            f, textvariable=self.care_setting_var, values=self.CARE_SETTING, state="readonly", width=18
        ).grid(row=1, column=1, sticky="w", padx=10, pady=(0, 10))

        ttk.Label(f, text="Facility name (optional):").grid(row=2, column=0, sticky="w", padx=10, pady=(0, 10))
        ttk.Entry(f, textvariable=self.facility_name_var, width=32)\
            .grid(row=2, column=1, sticky="w", padx=10, pady=(0, 10))

        ttk.Separator(f).grid(row=3, column=0, columnspan=3, sticky="ew", padx=10, pady=(10, 10))
        ttk.Label(f, text="(Optional) Prior care notes (legacy):", foreground="gray")\
            .grid(row=4, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 4))

        txt = tk.Text(f, height=6, wrap="word")
        txt.grid(row=5, column=0, columnspan=3, sticky="nsew", padx=10, pady=(0, 10))
        txt.insert("1.0", self.prior_care_var.get() or "")
        self._bind_text_to_var(txt, self.prior_care_var)

        f.grid_columnconfigure(2, weight=1)
        f.grid_rowconfigure(5, weight=1)
        return f

    def _build_meds_block(self, parent):
        f = ttk.LabelFrame(parent, text="Medications (Structured)")

        ttk.Label(f, text="Prescribed medications:").grid(row=0, column=0, sticky="w", padx=10, pady=10)
        ttk.Combobox(
            f, textvariable=self.meds_prescribed_var, values=self.MEDS_PRESCRIBED, state="readonly", width=18
        ).grid(row=0, column=1, sticky="w", padx=10, pady=10)

        ttk.Label(f, text="Medication classes (select all that apply):")\
            .grid(row=1, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 6))

        lb = tk.Listbox(f, selectmode="multiple", height=7, exportselection=False)
        for item in self.MED_CLASSES:
            lb.insert("end", item)
        lb.grid(row=2, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 10))
        self._meds_listbox = lb

        def sync_meds(_evt=None):
            if self._loading:
                return
            self._meds_selected = [lb.get(i) for i in lb.curselection()]
            self._regen_moi_draft(overwrite_if_auto=True)
            self._changed()

        lb.bind("<<ListboxSelect>>", sync_meds)

        ttk.Separator(f).grid(row=3, column=0, columnspan=3, sticky="ew", padx=10, pady=(10, 10))
        ttk.Label(f, text="(Optional) Medications notes (legacy):", foreground="gray")\
            .grid(row=4, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 4))

        txt = tk.Text(f, height=6, wrap="word")
        txt.grid(row=5, column=0, columnspan=3, sticky="nsew", padx=10, pady=(0, 10))
        txt.insert("1.0", self.meds_var.get() or "")
        self._bind_text_to_var(txt, self.meds_var)

        f.grid_columnconfigure(2, weight=1)
        f.grid_rowconfigure(5, weight=1)
        return f

    def _build_diagnostics_block(self, parent):
        f = ttk.LabelFrame(parent, text="Diagnostics / Imaging (Structured)")

        ttk.Label(f, text="Imaging performed:").grid(row=0, column=0, sticky="w", padx=10, pady=10)
        ttk.Combobox(
            f, textvariable=self.imaging_done_var, values=self.IMAGING_DONE, state="readonly", width=18
        ).grid(row=0, column=1, sticky="w", padx=10, pady=10)

        ttk.Label(f, text="Imaging type (select all):")\
            .grid(row=1, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 6))

        lb = tk.Listbox(f, selectmode="multiple", height=6, exportselection=False)
        for item in self.IMAGING_TYPES:
            lb.insert("end", item)
        lb.grid(row=2, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 10))
        self._imaging_listbox = lb

        ttk.Label(f, text="Body part imaged:").grid(row=3, column=0, sticky="w", padx=10, pady=(0, 10))
        ttk.Combobox(
            f, textvariable=self.imaging_bodypart_var, values=self.IMAGING_BODYPART, state="readonly", width=22
        ).grid(row=3, column=1, sticky="w", padx=10, pady=(0, 10))

        def sync_imaging(_evt=None):
            if self._loading:
                return
            self._imaging_selected = [lb.get(i) for i in lb.curselection()]
            self._regen_moi_draft(overwrite_if_auto=True)
            self._changed()

        lb.bind("<<ListboxSelect>>", sync_imaging)

        ttk.Separator(f).grid(row=4, column=0, columnspan=3, sticky="ew", padx=10, pady=(10, 10))
        ttk.Label(f, text="(Optional) Diagnostics notes (legacy):", foreground="gray")\
            .grid(row=5, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 4))

        txt = tk.Text(f, height=6, wrap="word")
        txt.grid(row=6, column=0, columnspan=3, sticky="nsew", padx=10, pady=(0, 10))
        txt.insert("1.0", self.diagnostics_var.get() or "")
        self._bind_text_to_var(txt, self.diagnostics_var)

        f.grid_columnconfigure(2, weight=1)
        f.grid_rowconfigure(6, weight=1)
        return f

    def _build_other_block(self, parent):
        f = ttk.LabelFrame(parent, text="Other Notes")

        ttk.Label(f, text="Additional HOI notes:").pack(anchor="w", padx=10, pady=(10, 4))

        txt = tk.Text(f, height=10, wrap="word")
        txt.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        txt.insert("1.0", self.other_notes_var.get() or "")
        self._bind_text_to_var(txt, self.other_notes_var)
        return f

    # ---------------- Export ----------------

    def to_dict(self) -> dict:
        self._flush_all_text_widgets()
        return {
            "active_block": self.active_block.get(),
            "history": {"moi": self.moi_var.get()},
            "doi": {"date": self.doi_var.get()},
            "type": {"injury_type": self.injury_type_var.get()},
            "prior_care": {"text": self.prior_care_var.get()},
            "meds": {"text": self.meds_var.get()},
            "diagnostics": {"text": self.diagnostics_var.get()},
            "other": {"text": self.other_notes_var.get()},
            "struct": {
                "sex": self.sex_var.get(),
                "course": self.course_var.get(),
                "treatment_received": self.treatment_received_var.get(),
                "care_setting": self.care_setting_var.get(),
                "facility_name": self.facility_name_var.get(),
                "meds_prescribed": self.meds_prescribed_var.get(),
                "med_classes": list(self._meds_selected),
                "imaging_done": self.imaging_done_var.get(),
                "imaging_types": list(self._imaging_selected),
                "imaging_bodypart": self.imaging_bodypart_var.get(),
                "auto_accident": {
                    "accident_type": self.aa_moving_var.get(),
                    "other_vehicle_part": self.aa_other_part_var.get(),
                    "patient_side": self.aa_patient_side_var.get(),
                    "resembles": self.aa_resembles_var.get(),
                },
                "slip_fall": {
                    "circumstance": self.sf_circumstance_var.get(),
                    "landing": self.sf_landing_var.get(),
                },
                "dog_bite": {
                    "location": self.db_location_var.get(),
                    "severity": self.db_severity_var.get(),
                },
            }
        }

    def from_dict(self, data: dict):
        data = data or {}
        self._loading = True
        try:
            self.active_block.set(data.get("active_block", "History of Injury"))

            self.moi_var.set(((data.get("history") or {}).get("moi")) or "")
            self.doi_var.set(((data.get("doi") or {}).get("date")) or "")
            self.injury_type_var.set(((data.get("type") or {}).get("injury_type")) or "(none)")
            self.prior_care_var.set(((data.get("prior_care") or {}).get("text")) or "")
            self.meds_var.set(((data.get("meds") or {}).get("text")) or "")
            self.diagnostics_var.set(((data.get("diagnostics") or {}).get("text")) or "")
            self.other_notes_var.set(((data.get("other") or {}).get("text")) or "")

            struct = data.get("struct") or {}
            self.sex_var.set(struct.get("sex", self.SEX_OPTIONS[0]))
            self.course_var.set(struct.get("course", self.COURSE[0]))

            self.treatment_received_var.set(struct.get("treatment_received", self.TREATMENT_RECEIVED[0]))
            self.care_setting_var.set(struct.get("care_setting", "(none)"))
            self.facility_name_var.set(struct.get("facility_name", ""))

            self.meds_prescribed_var.set(struct.get("meds_prescribed", self.MEDS_PRESCRIBED[0]))
            self._meds_selected = list(struct.get("med_classes") or [])

            self.imaging_done_var.set(struct.get("imaging_done", self.IMAGING_DONE[0]))
            self._imaging_selected = list(struct.get("imaging_types") or [])
            self.imaging_bodypart_var.set(struct.get("imaging_bodypart", "(none)"))

            aa = struct.get("auto_accident") or {}
            self.aa_moving_var.set(aa.get("accident_type", self.AA_ACCIDENT_TYPES[0]))
            self.aa_other_part_var.set(aa.get("other_vehicle_part", self.AA_OTHER_VEHICLE_PART[0]))
            self.aa_patient_side_var.set(aa.get("patient_side", self.AA_PATIENT_SIDE[0]))
            self.aa_resembles_var.set(aa.get("resembles", self.AA_RESEMBLES[0]))

            sf = struct.get("slip_fall") or {}
            self.sf_circumstance_var.set(sf.get("circumstance", self.SF_CIRCUMSTANCES[0]))
            self.sf_landing_var.set(sf.get("landing", self.SF_LANDING[0]))

            db = struct.get("dog_bite") or {}
            self.db_location_var.set(db.get("location", self.DB_LOCATION[0]))
            self.db_severity_var.set(db.get("severity", self.DB_SEVERITY[0]))

            # Push loaded vars into Text widgets
            self._push_vars_into_text_widgets()

            # Restore listboxes
            self._restore_listbox_selection(self._meds_listbox, self.MED_CLASSES, self._meds_selected)
            self._restore_listbox_selection(self._imaging_listbox, self.IMAGING_TYPES, self._imaging_selected)

            # Ensure MOI UI matches moi_var exactly
            self.set_moi_text(self.moi_var.get(), overwrite_if_auto=False)

        finally:
            self._loading = False

        # If MOI is empty, generate it
        if not _clean(self.moi_var.get()):
            self._regen_moi_draft(overwrite_if_auto=True)

        self._show_block(self.active_block.get())

    def _restore_listbox_selection(self, lb, all_items, selected_items):
        if lb is None:
            return
        try:
            lb.selection_clear(0, "end")
            sel_set = {_clean(x).lower() for x in (selected_items or [])}
            for i, item in enumerate(all_items):
                if _clean(item).lower() in sel_set:
                    lb.selection_set(i)
        except Exception:
            pass

    # ---------------- Utilities ----------------

    def has_content(self) -> bool:
        self._flush_all_text_widgets()
        if _clean(self.injury_type_var.get()) not in ("", "(none)"):
            return True
        return any(
            _clean(v.get())
            for v in (
                self.moi_var,
                self.doi_var,
                self.prior_care_var,
                self.meds_var,
                self.diagnostics_var,
                self.other_notes_var,
            )
        )

    def reset(self):
        if not messagebox.askyesno("Reset HOI", "Are you sure you want to clear ALL HOI fields?"):
            return

        self._loading = True
        try:
            self.active_block.set("History of Injury")

            self.moi_var.set("")
            self.doi_var.set("")
            self.injury_type_var.set("(none)")

            self.prior_care_var.set("")
            self.meds_var.set("")
            self.diagnostics_var.set("")
            self.other_notes_var.set("")

            self.sex_var.set(self.SEX_OPTIONS[0])
            self.course_var.set(self.COURSE[0])

            self.treatment_received_var.set(self.TREATMENT_RECEIVED[0])
            self.care_setting_var.set("(none)")
            self.facility_name_var.set("")

            self.meds_prescribed_var.set(self.MEDS_PRESCRIBED[0])
            self._meds_selected = []
            self._restore_listbox_selection(self._meds_listbox, self.MED_CLASSES, [])

            self.imaging_done_var.set(self.IMAGING_DONE[0])
            self._imaging_selected = []
            self.imaging_bodypart_var.set("(none)")
            self._restore_listbox_selection(self._imaging_listbox, self.IMAGING_TYPES, [])

            self.aa_moving_var.set(self.AA_ACCIDENT_TYPES[0])
            self.aa_other_part_var.set(self.AA_OTHER_VEHICLE_PART[0])
            self.aa_patient_side_var.set(self.AA_PATIENT_SIDE[0])
            self.aa_resembles_var.set(self.AA_RESEMBLES[0])

            self.sf_circumstance_var.set(self.SF_CIRCUMSTANCES[0])
            self.sf_landing_var.set(self.SF_LANDING[0])

            self.db_location_var.set(self.DB_LOCATION[0])
            self.db_severity_var.set(self.DB_SEVERITY[0])

            self._push_vars_into_text_widgets()
            self.set_moi_text("", overwrite_if_auto=False)

        finally:
            self._loading = False

        self._show_block("History of Injury")
        self._changed()


















        # chiro_app.py
import json
import os
import sys
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from HOI import HOIPage


# ----------- OPTIONAL: Pillow (Tkinter logo) -----------
PIL_OK = False
try:
    from PIL import Image, ImageTk  # type: ignore
    PIL_OK = True
except Exception:
    PIL_OK = False

from pdf_export import REPORTLAB_OK, build_combined_pdf
from config import (
    UI_PAGES,
    EXAMS,
    EXAM_COLORS,
    REGION_LABELS,
    SETTINGS_PATH,
    AUTOSAVE_DEBOUNCE_MS,
    LOGO_PATH, CLINIC_NAME, CLINIC_ADDR, CLINIC_PHONE_FAX,
    YEAR_CASES_ROOT,
    PATIENT_SUBDIR_EXAMS, PATIENT_SUBDIR_PDFS,
)

from utils import (
    ensure_year_root,
    safe_slug,
    normalize_mmddyyyy, today_mmddyyyy,
    get_patient_root_dir, ensure_patient_dirs,
    to_last_first
)

# Pages
from subjectives import SubjectivesPage
from objectives import ObjectivesPage
from ui_pages import TextPage


def launch_new_form():
    """Launch a totally separate process running a fresh blank form."""
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "--new"])


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        ensure_year_root()

        # If started with --new, we want a blank form and we DO NOT autoload last case.
        self._start_blank = "--new" in sys.argv

        self.title("PI Exams – SOAP Builder")
        self.geometry("1060x930")

        # Patient vars (shared across all exams)
        self.last_name_var = tk.StringVar(value="")
        self.first_name_var = tk.StringVar(value="")
        self.dob_var = tk.StringVar(value="")
        self.doi_var = tk.StringVar(value="")

        self.exam_date_var = tk.StringVar(value=today_mmddyyyy())
        self.claim_var = tk.StringVar(value="")
        self.provider_var = tk.StringVar(value="")

        self.current_exam = tk.StringVar(value="Initial")
        self.current_page = tk.StringVar(value="Subjectives")

        self._autosave_after_id = None
        self.current_case_path: str | None = None
        self._loading = False

        self.last_exam_pdf_paths = {e: "" for e in EXAMS}
        self.last_all_exams_pdf_path = ""

        self._mousewheel_target = None
        self._tk_logo_image = None

        self._build_ui()
        self._wire_autosave_triggers()

        # Mousewheel scroll routing (Subjectives canvas)
        self.bind_all("<MouseWheel>", self._on_mousewheel)
        self.bind_all("<Button-4>", self._on_mousewheel_linux_up)
        self.bind_all("<Button-5>", self._on_mousewheel_linux_down)

        # Start behavior
        if not self._start_blank:
            self.after(80, self.autoload_last_case_on_startup)
        else:
            self.status_var.set("Ready. (New blank form)")

    def _patient_info_from_demo(self) -> dict:
        return {
            "first": self.first_name_var.get(),
            # optional: if you later add sex to demographics, add it here too:
            #"sex": self.sex_var.get(),
            "doi": self.doi_var.get(),
        }


        



        # Optional console debug (comment out when stable)
        # print("LOGO_PATH:", LOGO_PATH)
        # print("Logo exists?", os.path.exists(LOGO_PATH))
        # print("PIL_OK:", PIL_OK)
        # print("REPORTLAB_OK:", REPORTLAB_OK)
        # print("YEAR_CASES_ROOT:", YEAR_CASES_ROOT)

    # ---------- Color Theme ----------
    def _apply_exam_color_theme(self):
        exam = self.current_exam.get()
        theme = EXAM_COLORS.get(exam)
        if not theme:
            return

        bg = theme["bg"]
        accent = theme["accent"]

        self.exam_nav.configure(bg=bg)
        if hasattr(self, "exam_accent"):
            self.exam_accent.configure(bg=accent)

        for name, btn in self.exam_buttons.items():
            if name == exam:
                btn.configure(style="ActiveExam.TButton")
            else:
                btn.configure(style="TButton")

    # ---------- Mousewheel ----------
    
    def _regions_from_subjectives(self) -> list[str]:
        """
        Return pretty region LABELS from subjectives blocks, e.g.:
        ["Cervical Spine", "Lumbar Spine"]
        HOI will insert these into the MOI paragraph.
        """
        try:
            data = self.subjectives_page.to_dict() or {}
            blocks = data.get("blocks") or []
        except Exception:
            return []

        labels = []
        for b in blocks:
            region_code = (b.get("region") or "").strip()
            # Your HOI generator expects pretty labels, not codes.
            # Use your REGION_LABELS mapping.
            label = REGION_LABELS.get(region_code, "")
            if label:
                labels.append(label)

        # de-dupe preserve order
        seen = set()
        out = []
        for x in labels:
            k = x.lower()
            if k in seen:
                continue
            seen.add(k)
            out.append(x)
        return out

    
    
    def _set_mousewheel_target(self, widget: tk.Widget | None):
        self._mousewheel_target = widget

    def _on_mousewheel(self, event):
        if not self._mousewheel_target:
            return
        if event.delta == 0:
            return

        steps = int(-1 * (event.delta / 120))
        if steps == 0:
            steps = -1 if event.delta > 0 else 1
        self._mousewheel_target.yview_scroll(steps, "units")

    def _on_mousewheel_linux_up(self, event):
        if self._mousewheel_target:
            self._mousewheel_target.yview_scroll(-1, "units")

    def _on_mousewheel_linux_down(self, event):
        if self._mousewheel_target:
            self._mousewheel_target.yview_scroll(1, "units")

    # ---------- PDF open ----------
    def open_pdf_file(self, pdf_path: str):
        if not pdf_path or not os.path.exists(pdf_path):
            messagebox.showwarning("Not found", "No PDF file found to open.")
            return
        try:
            if sys.platform.startswith("win"):
                os.startfile(pdf_path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.run(["open", pdf_path], check=False)
            else:
                subprocess.run(["xdg-open", pdf_path], check=False)
        except Exception as e:
            messagebox.showerror("Error", f"Could not open PDF:\n{e}")

    def open_current_exam_pdf(self):
        self.open_pdf_file(self.last_exam_pdf_paths.get(self.current_exam.get(), ""))

    def open_all_exams_pdf(self):
        self.open_pdf_file(self.last_all_exams_pdf_path)

    # ---------- UI ----------
    def _build_ui(self):
        padx = 10

        # --- Clinic header ---
        clinic = ttk.Frame(self)
        clinic.pack(fill="x", padx=padx, pady=(padx, 0))

        logo_label = ttk.Label(clinic)
        logo_label.pack(side="left", padx=(0, 12))

        if os.path.exists(LOGO_PATH) and PIL_OK:
            try:
                img = Image.open(LOGO_PATH).convert("RGBA")
                img = img.resize((110, 110))
                self._tk_logo_image = ImageTk.PhotoImage(img)
                logo_label.configure(image=self._tk_logo_image)
            except Exception:
                logo_label.configure(text="(logo)")
        elif os.path.exists(LOGO_PATH) and not PIL_OK:
            logo_label.configure(text="Install pillow for JPG:\npython -m pip install pillow")
        else:
            logo_label.configure(text="(logo missing)")

        clinic_text = ttk.Frame(clinic)
        clinic_text.pack(side="left", fill="x", expand=True)
        ttk.Label(clinic_text, text=CLINIC_NAME, font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(clinic_text, text=CLINIC_ADDR, font=("Segoe UI", 12)).pack(anchor="w", pady=(2, 0))
        ttk.Label(clinic_text, text=CLINIC_PHONE_FAX, font=("Segoe UI", 12)).pack(anchor="w", pady=(2, 0))

        ttk.Separator(self).pack(fill="x", padx=padx, pady=(10, 0))

        # Accent divider
        self.exam_accent = tk.Frame(self, height=4)
        self.exam_accent.pack(fill="x", padx=padx, pady=(4, 6))

        # --- Exam nav ---
        self.exam_nav = tk.Frame(self)  # tk.Frame allows background colors
        self.exam_nav.pack(fill="x", padx=padx, pady=(10, 0))

        ttk.Label(self.exam_nav, text="Exam:").pack(side="left", padx=(0, 8))
        self.exam_buttons: dict[str, ttk.Button] = {}
        for exam in EXAMS:
            b = ttk.Button(self.exam_nav, text=exam, command=lambda e=exam: self.switch_exam(e))
            b.pack(side="left", padx=4)
            self.exam_buttons[exam] = b

        # --- Patient info ---
        info = ttk.LabelFrame(self, text="Patient / Case Info (shared across all exams)")
        info.pack(fill="x", padx=padx, pady=(padx, 0))

        ttk.Label(info, text="Last name:").grid(row=0, column=0, sticky="w", padx=padx, pady=6)
        ttk.Entry(info, textvariable=self.last_name_var, width=22).grid(row=0, column=1, sticky="w", padx=padx, pady=6)

        ttk.Label(info, text="First name:").grid(row=0, column=2, sticky="w", padx=padx, pady=6)
        ttk.Entry(info, textvariable=self.first_name_var, width=22).grid(row=0, column=3, sticky="w", padx=padx, pady=6)

        ttk.Label(info, text="DOB (MM/DD/YYYY):").grid(row=1, column=0, sticky="w", padx=padx, pady=6)
        ttk.Entry(info, textvariable=self.dob_var, width=18).grid(row=1, column=1, sticky="w", padx=padx, pady=6)

        ttk.Label(info, text="Date of injury (DOI):").grid(row=1, column=2, sticky="w", padx=padx, pady=6)
        ttk.Entry(info, textvariable=self.doi_var, width=18).grid(row=1, column=3, sticky="w", padx=padx, pady=6)

        ttk.Label(info, text="Date of exam:").grid(row=2, column=0, sticky="w", padx=padx, pady=6)
        ttk.Entry(info, textvariable=self.exam_date_var, width=18).grid(row=2, column=1, sticky="w", padx=padx, pady=6)

        ttk.Label(info, text="Claim #:").grid(row=2, column=2, sticky="w", padx=padx, pady=6)
        ttk.Entry(info, textvariable=self.claim_var, width=18).grid(row=2, column=3, sticky="w", padx=padx, pady=6)

        ttk.Label(info, text="Provider (DC):").grid(row=3, column=0, sticky="w", padx=padx, pady=6)
        ttk.Entry(info, textvariable=self.provider_var, width=32).grid(row=3, column=1, sticky="w", padx=padx, pady=6)

        # --- Section nav ---
        soap_nav = ttk.Frame(self)
        soap_nav.pack(fill="x", padx=padx, pady=(10, 0))
        ttk.Label(soap_nav, text="Section:").pack(side="left", padx=(0, 8))

        self.page_buttons: dict[str, ttk.Button] = {}
        for page in UI_PAGES:
            b = ttk.Button(
                soap_nav,
                text=page,
                command=lambda p=page: self.show_page(p)
            )
            b.pack(side="left", padx=4)
            self.page_buttons[page] = b


        # --- Content container ---
        # -------------------------
        # CONTENT AREA (pages live here)
        # -------------------------
        self.content = ttk.Frame(self)
        self.content.pack(fill="both", expand=True, padx=padx, pady=(padx, 0))
        # make the window expandable
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        # make the content area expandable
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        # -------------------------
        # CREATE PAGES (do NOT pack them)
        # -------------------------
        self.hoi_page        = HOIPage(self.content, self.schedule_autosave)
        self.hoi_page.set_regions_provider(self._regions_from_subjectives)
        self.subjectives_page = SubjectivesPage(self.content, self.schedule_autosave)
        self.hoi_page.set_regions_provider(lambda: self._regions_from_subjectives())
        self.hoi_page.set_patient_provider(lambda: self._patient_info_from_demo())
        self.objectives_page  = ObjectivesPage(self.content, self.schedule_autosave)
        self.diagnosis_page   = TextPage(self.content, "Diagnosis (type freely):", self.schedule_autosave)
        self.plan_page        = TextPage(self.content, "Plan (type freely):", self.schedule_autosave)

        # -------------------------
        # REGISTER PAGES
        # -------------------------
        self.pages = {
            "HOI": self.hoi_page,
            "Subjectives": self.subjectives_page,
            "Objectives": self.objectives_page,
            "Diagnosis": self.diagnosis_page,
            "Plan": self.plan_page,
        }

        # -------------------------
        # GRID ALL PAGES INTO SAME CELL
        # -------------------------
        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")

        # show default page
        self.show_page("HOI History")

        # Mousewheel routing for Subjectives scroll canvas (if SubjectivesPage provides these)
        if hasattr(self.subjectives_page, "canvas"):
            self.subjectives_page.canvas.bind("<Enter>", lambda e: self._set_mousewheel_target(self.subjectives_page.canvas))
            self.subjectives_page.canvas.bind("<Leave>", lambda e: self._set_mousewheel_target(None))
        if hasattr(self.subjectives_page, "scroll_frame") and hasattr(self.subjectives_page, "canvas"):
            self.subjectives_page.scroll_frame.bind("<Enter>", lambda e: self._set_mousewheel_target(self.subjectives_page.canvas))
            self.subjectives_page.scroll_frame.bind("<Leave>", lambda e: self._set_mousewheel_target(None))

        style = ttk.Style(self)
        style.configure("ActiveExam.TButton", font=("Segoe UI", 10, "bold"))

        # --- Bottom buttons ---
        bottom = ttk.Frame(self)
        bottom.pack(fill="x", padx=padx, pady=padx)

        ttk.Button(bottom, text="Load Exam File (.json)", command=self.load_case_manual).pack(side="left")
        ttk.Button(bottom, text="Save Exam Now", command=self.save_case_now).pack(side="left", padx=(8, 0))

        ttk.Button(bottom, text="Export CURRENT Exam to PDF", command=self.export_current_exam_to_pdf).pack(side="left", padx=(8, 0))
        ttk.Button(bottom, text="Open Current Exam PDF", command=self.open_current_exam_pdf).pack(side="left", padx=(6, 0))
        ttk.Button(bottom, text="Export ALL Exams to ONE PDF", command=self.export_all_exams_to_one_pdf).pack(side="left", padx=(14, 0))
        ttk.Button(bottom, text="Open ALL Exams PDF", command=self.open_all_exams_pdf).pack(side="left", padx=(6, 0))

        ttk.Button(bottom, text="Open New Form", command=launch_new_form).pack(side="right", padx=(0, 8))
        ttk.Button(bottom, text="Reset Exam (current only)", command=self.reset_current_exam).pack(side="right", padx=(0, 8))
        ttk.Button(bottom, text="CLEAR FORM (does not delete files)", command=self.reset_entire_form).pack(side="right", padx=(0, 8))
        ttk.Button(bottom, text="Start New Case (keeps files)", command=self.start_new_case).pack(side="right", padx=(0, 8))

        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(self, textvariable=self.status_var, foreground="gray").pack(anchor="w", padx=padx, pady=(0, padx))

        #self.show_page("Subjectives")
        self._refresh_exam_button_styles()
        self._refresh_page_button_styles()
        self._apply_exam_color_theme()

    # ---------- Page switching ----------
    def show_page(self, page_name: str):
        key = "HOI" if page_name == "HOI History" else page_name

        if key not in self.pages:
            return

        self.current_page.set(page_name)
        self.pages[key].tkraise()
        self._refresh_page_button_styles()






    def _refresh_page_button_styles(self):
        current = self.current_page.get()
        for page, btn in self.page_buttons.items():
            btn.state(["!disabled"])
            if page == current:
                btn.state(["disabled"])

    # ---------- Exam switching ----------
    def switch_exam(self, exam_name: str):
        if exam_name == self.current_exam.get():
            return

        self._autosave(force=True)

        self.current_exam.set(exam_name)
        self._apply_exam_color_theme()
        self._refresh_exam_button_styles()

        path = self.compute_exam_path(exam_name)
        if path and os.path.exists(path):
            try:
                self.load_case_from_path(path)
                self.status_var.set(f"Loaded {exam_name}: {os.path.basename(path)}")
            except Exception as e:
                self.status_var.set(f"Could not load {exam_name}: {e}")
        else:
            self.clear_exam_content_only()
            self.current_case_path = None
            self.status_var.set(f"{exam_name} ready (no saved file found yet).")

        self.write_settings({"last_exam": exam_name})

    def _refresh_exam_button_styles(self):
        current = self.current_exam.get()
        for exam, btn in self.exam_buttons.items():
            btn.state(["!disabled"])
            if exam == current:
                btn.state(["disabled"])

    # ---------- Settings ----------
    def write_settings(self, settings: dict):
        ensure_year_root()
        base: dict = {}
        if os.path.exists(SETTINGS_PATH):
            try:
                with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                    base = json.load(f) or {}
            except Exception:
                base = {}
        base.update(settings)
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(base, f, indent=2)

    def read_settings(self) -> dict:
        if not os.path.exists(SETTINGS_PATH):
            return {}
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                return json.load(f) or {}
        except Exception:
            return {}

    # ---------- Patient folders / paths ----------
    def get_current_patient_root(self) -> str | None:
        return get_patient_root_dir(
            self.last_name_var.get(),
            self.first_name_var.get(),
            self.dob_var.get(),
            self.doi_var.get(),
        )

    def compute_exam_path(self, exam_name: str | None = None) -> str | None:
        exam_name = exam_name or self.current_exam.get()

        patient_root = self.get_current_patient_root()
        if not patient_root:
            return None

        ensure_patient_dirs(patient_root)

        filename = f"{safe_slug(exam_name)}.json"
        return os.path.join(patient_root, PATIENT_SUBDIR_EXAMS, filename)

    def autoload_last_case_on_startup(self):
    # HARD BLOCK: never autoload when launched as a fresh blank window
        if getattr(self, "_start_blank", False):
            self.status_var.set("Ready. (New blank form)")
            self._apply_exam_color_theme()
            return

        settings = self.read_settings()

        last_exam = settings.get("last_exam")
        if last_exam in EXAMS:
            self.current_exam.set(last_exam)
            self._refresh_exam_button_styles()

        last_path = settings.get("last_case_path")
        if last_path and os.path.exists(last_path):
            try:
                self.load_case_from_path(last_path)
                self.status_var.set(f"Loaded last file: {os.path.basename(last_path)}")
            except Exception as e:
                self.status_var.set(f"Could not load last file: {e}")
        else:
            self.status_var.set("Ready. (No last file found)")

        pdf_map = settings.get("last_exam_pdfs", {})
        if isinstance(pdf_map, dict):
            for exam in EXAMS:
                self.last_exam_pdf_paths[exam] = pdf_map.get(exam, "") or ""
        self.last_all_exams_pdf_path = settings.get("last_all_exams_pdf", "") or ""

        self._apply_exam_color_theme()

    def _wire_autosave_triggers(self):
        for v in (
            self.last_name_var, self.first_name_var,
            self.dob_var, self.doi_var, self.exam_date_var,
            self.claim_var, self.provider_var
        ):
            v.trace_add("write", lambda *_: self.schedule_autosave())



    def schedule_autosave(self):
        if self._loading:
            return
        if self._autosave_after_id is not None:
            try:
                self.after_cancel(self._autosave_after_id)
            except Exception:
                pass
        self._autosave_after_id = self.after(AUTOSAVE_DEBOUNCE_MS, self._autosave)

    def _current_exam_has_content(self) -> bool:
        # HOI (History of Injury)
        if hasattr(self, "hoi_page") and self.hoi_page.has_content():
            return True

        # Subjectives
        if self.subjectives_page.has_content():
            return True

        # Objectives
        if self.objectives_page.has_content():
            return True

        # Diagnosis
        if self.diagnosis_page.has_content():
            return True

        # Plan
        if self.plan_page.has_content():
            return True

        return False


    def _autosave(self, force: bool = False):
        if self._loading:
            return
        if not force:
            self._autosave_after_id = None

        path = self.compute_exam_path()
        if not path:
            self.status_var.set("Auto-save waiting: enter Last, First, DOB, and DOI.")
            return

        if not self._current_exam_has_content():
            self.status_var.set(f"Not auto-saving ({self.current_exam.get()}): no content yet.")
            return

        try:
            self.save_case_to_path(path)
            self.status_var.set(f"Auto-saved ({self.current_exam.get()}): {os.path.basename(path)}")
        except Exception as e:
            self.status_var.set(f"Auto-save failed: {e}")

    # ---------- Save / Load ----------
    def make_payload(self) -> dict:
        exam_date = normalize_mmddyyyy(self.exam_date_var.get()) or today_mmddyyyy()
        last = self.last_name_var.get()
        first = self.first_name_var.get()
        display = to_last_first(last, first)

        subj_struct = self.subjectives_page.to_dict()

        # --- HOI ---
        try:
            hoi_struct = self.hoi_page.to_dict() or {}
        except Exception:
            hoi_struct = {}

        # --- Objectives (normalize structured format for PDF export) ---
        obj_text = ""
        obj_struct = {"global": {}, "blocks": []}

        # Backward compat plain text (if your page supports it)
        try:
            obj_text = self.objectives_page.get_value() or ""
        except Exception:
            obj_text = ""

        # Structured from ObjectivesPage
        try:
            raw = self.objectives_page.to_dict() or {}
        except Exception:
            raw = {}

        # raw might be: {"globals": {...}, "blocks":[...]}  (legacy plural)
        # or already:   {"global": {...}, "blocks":[...]}  (preferred)
        if isinstance(raw, dict):
            g = raw.get("global")
            if g is None:
                g = raw.get("globals")

            obj_struct["global"] = g if isinstance(g, dict) else {}

            b = raw.get("blocks")
            obj_struct["blocks"] = b if isinstance(b, list) else []
        else:
            obj_struct = {"global": {}, "blocks": []}

        return {
            "schema_version": 1,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
            "exam": self.current_exam.get(),
            "patient": {
                "last_name": last,
                "first_name": first,
                "display_name": display,
                "dob": self.dob_var.get(),
                "doi": self.doi_var.get(),
                "exam_date": exam_date,
                "claim": self.claim_var.get(),
                "provider": self.provider_var.get(),
            },
            "soap": {
                "hoi_struct": hoi_struct,
                "subjectives": subj_struct,
                "objectives": obj_text,              # backward compat plain text
                "objectives_struct": obj_struct,     # normalized structured format
                "diagnosis": self.diagnosis_page.get_value(),
                "plan": self.plan_page.get_value(),
            }
        }



    def save_case_to_path(self, path: str):
        payload = self.make_payload()
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

        self.current_case_path = path
        self.write_settings({"last_case_path": path, "last_exam": self.current_exam.get()})

    def save_case_now(self):
        computed = self.compute_exam_path()
        if computed:
            self.save_case_to_path(computed)
            messagebox.showinfo("Saved", f"Saved ({self.current_exam.get()}):\n{computed}")
            return

        default_name = f"{safe_slug(self.current_exam.get())}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
            initialfile=default_name,
            initialdir=YEAR_CASES_ROOT,
            title="Save Exam As..."
        )
        if not path:
            return
        self.save_case_to_path(path)
        messagebox.showinfo("Saved", f"Saved:\n{path}")

    def load_case_manual(self):
        patient_root = self.get_current_patient_root()
        initialdir = YEAR_CASES_ROOT
        if patient_root:
            ensure_patient_dirs(patient_root)
            initialdir = os.path.join(patient_root, PATIENT_SUBDIR_EXAMS)

        path = filedialog.askopenfilename(
            filetypes=[("JSON files", "*.json")],
            initialdir=initialdir,
            title="Open Saved Exam..."
        )
        if not path:
            return
        try:
            self.load_case_from_path(path)
            messagebox.showinfo("Loaded", f"Loaded:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load:\n{e}")

    def load_case_from_path(self, path: str):
        self._loading = True
        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)

            file_exam = payload.get("exam")
            if file_exam in EXAMS:
                self.current_exam.set(file_exam)
                self._refresh_exam_button_styles()

            patient = payload.get("patient", {}) or {}

            # Backward compatibility: old files may have patient["name"]
            if not patient.get("last_name") and patient.get("name"):
                raw = (patient.get("name") or "").strip()
                if "," in raw:
                    parts = [p.strip() for p in raw.split(",", 1)]
                    self.last_name_var.set(parts[0])
                    self.first_name_var.set(parts[1] if len(parts) > 1 else "")
                else:
                    parts = [p for p in raw.split() if p]
                    if len(parts) >= 2:
                        self.first_name_var.set(" ".join(parts[:-1]))
                        self.last_name_var.set(parts[-1])
                    else:
                        self.last_name_var.set(raw)
                        self.first_name_var.set("")
            else:
                self.last_name_var.set(patient.get("last_name", ""))
                self.first_name_var.set(patient.get("first_name", ""))

            self.dob_var.set(patient.get("dob", ""))
            self.doi_var.set(patient.get("doi", ""))

            self.exam_date_var.set(normalize_mmddyyyy(patient.get("exam_date", "")) or today_mmddyyyy())
            self.claim_var.set(patient.get("claim", ""))
            self.provider_var.set(patient.get("provider", ""))

            soap = payload.get("soap", {}) or {}

            self.hoi_page.from_dict(soap.get("hoi_struct") or {})

            # Subjectives
            self.subjectives_page.from_dict(soap.get("subjectives") or {})

            # Objectives (prefer structured)
            obj_struct = soap.get("objectives_struct")
            if isinstance(obj_struct, dict):
                self.objectives_page.from_dict(obj_struct)
            else:
                self.objectives_page.set_value(soap.get("objectives", ""))

            self.diagnosis_page.set_value(soap.get("diagnosis", ""))
            self.plan_page.set_value(soap.get("plan", ""))

            self.current_case_path = path
            self.write_settings({"last_case_path": path, "last_exam": self.current_exam.get()})

            self._apply_exam_color_theme()
        finally:
            self._loading = False

    # ---------- Reset ----------
    def clear_exam_content_only(self):
        self.subjectives_page.reset()
        self.objectives_page.reset()
        self.diagnosis_page.reset()
        self.plan_page.reset()

    def reset_current_exam(self):
        if not messagebox.askyesno("Reset Exam", f"Clear ONLY the current exam ({self.current_exam.get()})?"):
            return
        self.clear_exam_content_only()
        self.current_case_path = None
        self.status_var.set(f"{self.current_exam.get()} cleared (not deleted on disk).")

    def reset_entire_form(self):
        if not messagebox.askyesno("RESET ENTIRE FORM", "Clear EVERYTHING (patient info + all sections) and return to Initial?"):
            return
        self.reset_entire_form_ui_only()

    def reset_entire_form_ui_only(self):
        """Clear everything with NO confirmation dialogs (used for --new)."""
        self._loading = True
        try:
            self.last_name_var.set("")
            self.first_name_var.set("")
            self.dob_var.set("")
            self.doi_var.set("")
            self.exam_date_var.set(today_mmddyyyy())
            self.claim_var.set("")
            self.provider_var.set("")

            self.current_exam.set("Initial")
            self._refresh_exam_button_styles()
            self.show_page("Subjectives")

            self.clear_exam_content_only()
            self.current_case_path = None

            # Do NOT wipe settings here; blank form should not destroy your ability to load old cases.
            self.status_var.set("Ready. (New blank form)")
        finally:
            self._loading = False

    # ---------- PDF export ----------
    def _ensure_reportlab(self) -> bool:
        if REPORTLAB_OK:
            return True
        messagebox.showerror(
            "Missing dependency: reportlab",
            "PDF export requires the 'reportlab' package.\n\nInstall it with:\n"
            "python -m pip install reportlab\n\n"
            "If you have multiple Pythons installed, run:\n"
            r'& "C:\Program Files\Python313\python.exe" -m pip install reportlab'
        )
        return False

    def _exam_payload_has_content(self, payload: dict) -> bool:
        soap = payload.get("soap", {}) or {}
        if (soap.get("objectives") or "").strip():
            return True
        if (soap.get("diagnosis") or "").strip():
            return True
        if (soap.get("plan") or "").strip():
            return True

        subj = soap.get("subjectives", {}) or {}
        for b in (subj.get("blocks") or []):
            region = (b.get("region") or "").strip()
            narrative = (b.get("narrative") or "").strip()
            if region in REGION_LABELS and narrative:
                return True
        return False

    def export_current_exam_to_pdf(self):
        if not self._ensure_reportlab():
            return

        patient_root = self.get_current_patient_root()
        initialdir = YEAR_CASES_ROOT
        if patient_root:
            ensure_patient_dirs(patient_root)
            initialdir = os.path.join(patient_root, PATIENT_SUBDIR_PDFS)

        display = to_last_first(self.last_name_var.get(), self.first_name_var.get()) or "Patient"
        dob = self.dob_var.get().strip()
        doi = self.doi_var.get().strip()

        default_name = (
            f"{safe_slug(self.current_exam.get())}_"
            f"{safe_slug(display)}_DOB_{safe_slug(dob)}_DOI_{safe_slug(doi)}_"
            f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        )

        path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile=default_name,
            initialdir=initialdir,
            title="Save CURRENT Exam PDF As..."
        )
        if not path:
            return

        payload = self.make_payload() or {}

        # -------------------------------
        # Ensure NEW Objectives structure
        # -------------------------------
        soap = payload.setdefault("soap", {})

        # If your ObjectivesPage now returns {"globals":..., "blocks":[...]} or similar,
        # normalize it into soap["objectives_struct"] = {"global":..., "blocks":[...]}.
        obj_struct = soap.get("objectives_struct")
        if not isinstance(obj_struct, dict):
            obj_struct = {}
            soap["objectives_struct"] = obj_struct

        # Try to pull from your UI directly (most reliable)
        global_panel = None
        blocks_list = None

        # Common names people use: self.objectives_page, self.objectives_tab, etc.
        # Adjust ONLY if your attribute name differs.
        if hasattr(self, "objectives_page"):
            try:
                # Preferred: global panel / global_block / global_panel
                if hasattr(self.objectives_page, "global_panel"):
                    global_panel = self.objectives_page.global_panel.to_dict()
                elif hasattr(self.objectives_page, "global_block"):
                    global_panel = self.objectives_page.global_block.to_dict()

                # Preferred: blocks list
                if hasattr(self.objectives_page, "blocks"):
                    blocks_list = [b.to_dict() for b in (self.objectives_page.blocks or [])]
            except Exception:
                # If UI structure isn't available for some reason, fall back to payload content below
                pass

        # Fall back to whatever is already in the payload (older saves / older make_payload)
        if global_panel is None:
            # You may have older key "globals" (plural) or "global"
            global_panel = obj_struct.get("global")
            if global_panel is None:
                global_panel = obj_struct.get("globals")  # legacy
            if not isinstance(global_panel, dict):
                global_panel = {}

        if blocks_list is None:
            blocks_list = obj_struct.get("blocks")
            if not isinstance(blocks_list, list):
                # legacy: if make_payload stored objectives struct in a different place
                blocks_list = []

        # Write normalized structure expected by pdf_export.py
        obj_struct["global"] = global_panel
        obj_struct["blocks"] = blocks_list
        # (Optional) remove legacy plural key to avoid confusion
        if "globals" in obj_struct:
            obj_struct.pop("globals", None)

        # Build PDF
        build_combined_pdf(path, [payload])

        self.last_exam_pdf_paths[self.current_exam.get()] = path
        self.write_settings({
            "last_exam_pdfs": self.last_exam_pdf_paths,
            "last_all_exams_pdf": self.last_all_exams_pdf_path
        })
        messagebox.showinfo("Success", f"PDF saved:\n{path}")


    def export_all_exams_to_one_pdf(self):
        if not self._ensure_reportlab():
            return

        if not (self.last_name_var.get().strip() and self.first_name_var.get().strip() and self.dob_var.get().strip() and self.doi_var.get().strip()):
            messagebox.showwarning("Missing info", "Enter Last, First, DOB, and DOI first (used to locate exam files).")
            return

        patient_root = self.get_current_patient_root()
        if not patient_root:
            messagebox.showwarning("Missing info", "Enter Last, First, DOB, and DOI first (used to locate exam files).")
            return

        ensure_patient_dirs(patient_root)

        payloads = []
        skipped_blank = []

        for exam in EXAMS:
            p = self.compute_exam_path(exam)
            if p and os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        payload = json.load(f)
                    if self._exam_payload_has_content(payload):
                        payloads.append(payload)
                    else:
                        skipped_blank.append(exam)
                except Exception:
                    pass

        if not payloads:
            messagebox.showwarning("No exams found", "No non-blank exam JSON files found for this patient.")
            return

        display = to_last_first(self.last_name_var.get(), self.first_name_var.get()) or "Patient"
        default_name = (
            f"ALL_EXAMS_{safe_slug(display)}_DOB_{safe_slug(self.dob_var.get())}_DOI_{safe_slug(self.doi_var.get())}_"
            f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        )

        path = filedialog.asksaveasfilename(
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            initialfile=default_name,
            initialdir=os.path.join(patient_root, PATIENT_SUBDIR_PDFS),
            title="Save ALL Exams PDF As..."
        )
        if not path:
            return

        build_combined_pdf(path, payloads)

        self.last_all_exams_pdf_path = path
        self.write_settings({
            "last_exam_pdfs": self.last_exam_pdf_paths,
            "last_all_exams_pdf": self.last_all_exams_pdf_path
        })

        note = ""
        if skipped_blank:
            note = "\n\nBlank/unused (skipped):\n- " + "\n- ".join(skipped_blank)

        messagebox.showinfo("Success", f"PDF saved:\n{path}{note}")

    # ---------- Start New Case ----------
    def start_new_case(self):
        """
        Start a new patient/case without deleting anything on disk.
        - Attempts an autosave of the current exam if possible
        - Clears UI fields to begin a new case
        """
        try:
            self._autosave(force=True)
        except Exception:
            pass

        if not messagebox.askyesno(
            "Start New Case",
            "This will clear the on-screen form so you can start a NEW case.\n\n"
            "It will NOT delete any saved JSON files or PDFs.\n\n"
            "Continue?"
        ):
            return

        self.reset_entire_form_ui_only()

        # Reset session pointers (UI-only, not files)
        self.current_case_path = None
        self.last_exam_pdf_paths = {e: "" for e in EXAMS}
        self.last_all_exams_pdf_path = ""
        self.status_var.set("New case started. Previous cases/files are unchanged.")


if __name__ == "__main__":
    ensure_year_root()
    App().mainloop()