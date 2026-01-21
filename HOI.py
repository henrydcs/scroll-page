# HOI.py
from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox

from HOIpdf import build_hoi_flowables


AUTO_MOI_TAG = "[AUTO:MOI]"



def _clean(s: str) -> str:
    return (s or "").strip()

def _join_with_and(items: list[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + ", and " + items[-1]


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


# ----------------------------
# Imaging block (multi-select types + multi-select body parts)
# ----------------------------
class ImagingBlock(ttk.Frame):
    """
    One imaging block associates:
      - imaging types (multi-select)
      - body parts (multi-select)
    """

    def __init__(self, parent, index: int, on_change, on_remove):
        super().__init__(parent)
        self.on_change = on_change
        self.on_remove = on_remove

        self.index = index
        self.title_var = tk.StringVar(value=f"Imaging Block #{index}")

        self.types_listbox: tk.Listbox | None = None
        self.parts_listbox: tk.Listbox | None = None

        self._types_all: list[str] = []
        self._parts_all: list[str] = []

        self._types_selected: list[str] = []
        self._parts_selected: list[str] = []

        self._build_ui()

    def _build_ui(self):
        header = ttk.Frame(self)
        header.pack(fill="x", padx=8, pady=(8, 6))

                
        
        
        ttk.Label(header, textvariable=self.title_var, font=("Segoe UI", 10, "bold")).pack(side="left")
        ttk.Button(header, text="Remove", command=self.on_remove).pack(side="right")

        grid = ttk.Frame(self)
        grid.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # Types
        types_frame = ttk.Frame(grid)
        types_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        ttk.Label(types_frame, text="Imaging type (select all):").pack(anchor="w")
        lb_types = tk.Listbox(types_frame, selectmode="multiple", height=6, exportselection=False)
        lb_types.pack(anchor="w", fill="x")
        self.types_listbox = lb_types

        # Parts
        parts_frame = ttk.Frame(grid)
        parts_frame.grid(row=0, column=1, sticky="nsew")
        ttk.Label(parts_frame, text="Body parts imaged (select all):").pack(anchor="w")
        lb_parts = tk.Listbox(parts_frame, selectmode="multiple", height=6, exportselection=False)
        lb_parts.pack(anchor="w", fill="x")
        self.parts_listbox = lb_parts

        lb_types.bind("<<ListboxSelect>>", lambda e: self._sync_from_widgets())
        lb_parts.bind("<<ListboxSelect>>", lambda e: self._sync_from_widgets())

        # nice border feel
        self.configure(padding=0)

    def set_number(self, n: int):
        self.index = n
        self.title_var.set(f"Imaging Block #{n}")

    def set_options(self, imaging_types: list[str], body_parts: list[str]):
        self._types_all = list(imaging_types or [])
        self._parts_all = list(body_parts or [])

        if self.types_listbox is not None:
            self.types_listbox.delete(0, "end")
            for x in self._types_all:
                self.types_listbox.insert("end", x)

        if self.parts_listbox is not None:
            self.parts_listbox.delete(0, "end")
            for x in self._parts_all:
                self.parts_listbox.insert("end", x)

        # re-apply selections
        self._restore_selection(self.types_listbox, self._types_all, self._types_selected)
        self._restore_selection(self.parts_listbox, self._parts_all, self._parts_selected)

    def _restore_selection(self, lb: tk.Listbox | None, all_items: list[str], selected_items: list[str]):
        if lb is None:
            return
        try:
            lb.selection_clear(0, "end")
            sel = {_clean(x).lower() for x in (selected_items or [])}
            for i, item in enumerate(all_items):
                if _clean(item).lower() in sel:
                    lb.selection_set(i)
        except Exception:
            pass

    def _sync_from_widgets(self):
        try:
            if self.types_listbox is not None:
                self._types_selected = [self.types_listbox.get(i) for i in self.types_listbox.curselection()]
            if self.parts_listbox is not None:
                self._parts_selected = [self.parts_listbox.get(i) for i in self.parts_listbox.curselection()]
        except Exception:
            pass

        if callable(self.on_change):
            self.on_change()

    def get_selected(self) -> tuple[list[str], list[str]]:
        return (list(self._types_selected), list(self._parts_selected))

    def to_dict(self) -> dict:
        return {"types": list(self._types_selected), "parts": list(self._parts_selected)}

    def from_dict(self, d: dict):
        d = d or {}
        self._types_selected = list(d.get("types") or [])
        self._parts_selected = list(d.get("parts") or [])
        # Actual widget selection is restored once options are set


class HOIPage(ttk.Frame):
    """
    HOI page with dropdowns/radio buttons that IMMEDIATELY regenerate the MOI paragraph.

    Key behavior:
    - Auto-generate toggle (default ON):
        Any structured change regenerates MOI immediately.
    - Auto-generate OFF:
        MOI becomes manual and will not be overwritten.

    MOI always displays:
      - Patient first name from demographics if provided (else "The patient")
      - Pronouns based on sex radio selection (Male/Female/Unknown)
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
    SF_CIRCUMSTANCES = ["(none)", "a Slip", "a Trip", "a Missed step", "an Uneven surface", "a Wet floor", "Other"]
    SF_LANDING = ["(none)", "Back", "Side", "Front", "Knees", "Hands/Wrists", "Other"]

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

    # -----------------------------
    # helpers for smoother sentences
    # -----------------------------
    
    def _ensure_period(self, s: str) -> str:
        s = (s or "").strip()
        if not s:
            return ""
        if s[-1] not in ".!?":
            return s + "."
        return s

    def _human_join(self, items: list[str]) -> str:
        items = [i.strip() for i in (items or []) if i and i.strip()]
        if not items:
            return ""
        if len(items) == 1:
            return items[0]
        if len(items) == 2:
            return f"{items[0]} and {items[1]}"
        return ", ".join(items[:-1]) + f", and {items[-1]}"

    def _normalize_img_type(self, t: str) -> str:
        t = (t or "").strip()
        if not t:
            return ""
        mapping = {
            "X-rays": "x-rays",
            "MRI": "MRI",
            "CT": "CT scans",
            "Ultrasound": "ultrasound",
            "Other": "other imaging",
        }
        return mapping.get(t, t.lower())

    def _imaging_sentence_from_blocks(self) -> str:
        """
        Returns ONE smooth sentence that includes ALL blocks.
        Example:
          Imaging studies were performed, including x-rays of the cervical spine, MRI of the lumbar spine, and CT scans of the elbow.
        """
        if self.imaging_done_var.get() != "Imaging performed":
            return ""

        phrases: list[str] = []

        # NEW blocks
        if self.imaging_blocks:
            for blk in self.imaging_blocks:
                types_raw, parts_raw = blk.get_selected()
                types = [self._normalize_img_type(x) for x in types_raw if _clean(x)]
                parts = [p.strip().lower() for p in parts_raw if _clean(p) and p != "(none)"]

                if not types and not parts:
                    continue

                type_txt = self._human_join(types) if types else "imaging"

                if parts:
                    part_txt = self._human_join(parts)
                    # "MRI of the lumbar spine"
                    if type_txt.lower() == "x-rays":
                        phrases.append(f"{type_txt} of the {part_txt}")
                    else:
                        phrases.append(f"{type_txt} of the {part_txt}")
                else:
                    phrases.append(f"{type_txt}")

        # Legacy fallback if no blocks exist
        if not phrases:
            legacy_types = [self._normalize_img_type(x) for x in (self._imaging_selected or []) if _clean(x)]
            legacy_bp = _clean(self.imaging_bodypart_var.get())
            if legacy_types and legacy_bp and legacy_bp != "(none)":
                phrases.append(f"{self._human_join(legacy_types)} of the {legacy_bp.lower()}")
            elif legacy_types:
                phrases.append(f"{self._human_join(legacy_types)}")
            elif legacy_bp and legacy_bp != "(none)":
                phrases.append(f"imaging of the {legacy_bp.lower()}")
            else:
                phrases.append("imaging studies")

        # if still nothing meaningful
        phrases = [p for p in phrases if _clean(p)]
        if not phrases:
            return ""

        return self._ensure_period("Imaging studies were performed, including " + self._human_join(phrases))

    # -----------------------------
    # init
    # -----------------------------
    def __init__(self, parent, on_change_callback):
        super().__init__(parent)
        self.on_change_callback = on_change_callback

        #Notes for Type of Injury
        self.course_notes_var = tk.StringVar(value="")  # type.course_notes (new)

        
        # Optional providers
        self._regions_provider = None
        self._patient_provider = None

        # Guards
        self._loading = False
        self._internal_set_moi = False  # prevent MOI typing from turning off auto during programmatic writes

        # Text widget bindings
        self._text_bindings: list[tuple[tk.Text, tk.StringVar]] = []
        self._moi_text: tk.Text | None = None

        # Auto toggle
        self.auto_moi_var = tk.BooleanVar(value=True)

        # ----------------
        # Vars (PDF-compatible keys)
        # ----------------
        self.active_block = tk.StringVar(value="History of Injury")

        self.moi_var = tk.StringVar(value="")               # history.moi
        self.doi_var = tk.StringVar(value="")               # doi.date
        self.injury_type_var = tk.StringVar(value="(none)") # type.injury_type

        self.prior_care_var = tk.StringVar(value="")        # prior_care.text
        self.meds_var = tk.StringVar(value="")              # meds.text
        self.diagnostics_var = tk.StringVar(value="")       # diagnostics.text
        self.other_notes_var = tk.StringVar(value="")       # other.text

        self.sex_var = tk.StringVar(value=self.SEX_OPTIONS[0])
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

        # NEW: imaging blocks (lateral)
        self.imaging_blocks: list[ImagingBlock] = []
        self.max_imaging_blocks = 6  # adjust as you like
        self._imaging_blocks_row: ttk.Frame | None = None

        # legacy (backward compat)
        self._imaging_selected: list[str] = []
        self.imaging_bodypart_var = tk.StringVar(value="(none)")

        # auto accident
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

        self._build_ui()
        self._wire_traces()
        self._show_block("History of Injury")
        self._regen_moi_now()

    # ---------------- Public hooks ----------------
    def set_regions_provider(self, fn):
        self._regions_provider = fn
        self._regen_moi_now()

    def set_patient_provider(self, fn):
        self._patient_provider = fn
        self._regen_moi_now()

    # ---------------- Change / autosave ----------------
    def _changed(self):
        if callable(self.on_change_callback):
            self.on_change_callback()

    def _wire_traces(self):
        regen_drivers = [
            self.doi_var,
            self.injury_type_var,
            self.sex_var,
            self.course_var,
            self.course_notes_var,   # ✅ required
            self.treatment_received_var,
            self.care_setting_var,
            self.facility_name_var,
            self.meds_prescribed_var,
            self.imaging_done_var,
            self.aa_moving_var, self.aa_other_part_var,
            self.aa_patient_side_var, self.aa_resembles_var,
            self.sf_circumstance_var, self.sf_landing_var,
            self.db_location_var, self.db_severity_var,
            self.auto_moi_var,
        ]
        for v in regen_drivers:
            v.trace_add("write", lambda *_: self._on_struct_changed())

        autosave_only = [
            self.moi_var,
            self.course_notes_var,      # ✅ new Clinical Course notes
            self.prior_care_var,
            self.meds_var,
            self.diagnostics_var,
            self.other_notes_var,
            self.active_block,
        ]

        for v in autosave_only:
            v.trace_add("write", lambda *_: self._changed())

    def _on_struct_changed(self):
        if self._loading:
            return

        # ✅ If user changes structured fields, force auto MOI ON
        if not self.auto_moi_var.get():
            self.auto_moi_var.set(True)

        self._regen_moi_now()
        self._changed()


    # ---------------- Text widget sync ----------------
    def _bind_text_to_var(self, widget: tk.Text, var: tk.StringVar, *, is_moi: bool = False):
        self._text_bindings.append((widget, var))

        def flush():
            try:
                var.set(widget.get("1.0", "end-1c"))
            except Exception:
                return

        def flush_and_changed(_evt=None):
            flush()
            if is_moi and (not self._internal_set_moi):
                if self.auto_moi_var.get():
                    self.auto_moi_var.set(False)
            self._changed()

        widget.bind("<KeyRelease>", flush_and_changed)
        widget.bind("<FocusOut>", flush_and_changed)
        widget.bind("<<Paste>>", lambda e: self.after(1, flush_and_changed))
        widget.bind("<<Cut>>", lambda e: self.after(1, flush_and_changed))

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
            except Exception:
                pass

    # ---------------- Patient helpers ----------------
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

        if _clean(self.sex_var.get()) not in ("", "(unknown)"):
            ctx["sex"] = _clean(self.sex_var.get())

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

    def _reports(self, first: str) -> str:
        return f"{first} reports" if first else "The patient reports"

    def _states(self, first: str) -> str:
        return f"{first} states" if first else "The patient states"

    def _injured_regions_from_provider(self) -> list[str]:
        if callable(self._regions_provider):
            try:
                vals = self._regions_provider() or []
                return _dedupe_preserve_order(vals)
            except Exception:
                return []
        return []

    # ---------------- Imaging blocks helpers ----------------
    def _add_imaging_block(self, from_dict: dict | None = None):
        if self._imaging_blocks_row is None:
            return
        if len(self.imaging_blocks) >= self.max_imaging_blocks:
            return

        idx = len(self.imaging_blocks) + 1

        block: ImagingBlock | None = None

        def remove_this():
            if block is not None:
                self._remove_imaging_block(block)

        block = ImagingBlock(
            self._imaging_blocks_row,
            index=idx,
            on_change=self._on_imaging_blocks_changed,
            on_remove=remove_this,
        )
        # Exclude "(none)" from parts in block UI
        block.set_options(self.IMAGING_TYPES, [x for x in self.IMAGING_BODYPART if x and x != "(none)"])

        if from_dict:
            block.from_dict(from_dict)

        self.imaging_blocks.append(block)
        self._layout_imaging_blocks()

        # reapply options to ensure selection restoration (safe even if redundant)
        if from_dict:
            block.set_options(self.IMAGING_TYPES, [x for x in self.IMAGING_BODYPART if x and x != "(none)"])

        self._on_imaging_blocks_changed()

    def _remove_imaging_block(self, block: ImagingBlock):
        if block not in self.imaging_blocks:
            return
        self.imaging_blocks.remove(block)
        try:
            block.destroy()
        except Exception:
            pass
        self._layout_imaging_blocks()
        self._on_imaging_blocks_changed()

    def _layout_imaging_blocks(self):
        if self._imaging_blocks_row is None:
            return

        # lateral packing
        for child in self._imaging_blocks_row.winfo_children():
            child.pack_forget()

        for i, blk in enumerate(self.imaging_blocks, start=1):
            blk.set_number(i)
            blk.pack(side="left", padx=(0, 12), pady=(0, 8), fill="y")

    def _on_imaging_blocks_changed(self):
        if self._loading:
            return

        # Update legacy fields from block #1 (compat)
        if self.imaging_blocks:
            types, parts = self.imaging_blocks[0].get_selected()
            self._imaging_selected = list(types)
            self.imaging_bodypart_var.set(parts[0] if parts else "(none)")
        else:
            self._imaging_selected = []
            self.imaging_bodypart_var.set("(none)")

        self._regen_moi_now()
        self._changed()
    
    # ---------------- MOI generation ----------------
    def _regen_moi_now(self):
        if self._loading:
            return
        if not self.auto_moi_var.get():
            return

        injury = _clean(self.injury_type_var.get())
        if not injury or injury == "(none)":
            self._set_moi_text("")
            return

        ctx = self._patient_ctx()
        first = ctx.get("first", "")
        sex = ctx.get("sex", "")
        pro = self._pronouns(sex)

        doi = _clean(ctx.get("doi", "")) or "____/____/________"

        reports = self._reports(first)
        states = self._states(first)

        # -------------------------
       # -------------------------
        # PARAGRAPH 1 – ACCIDENT / MECHANISM
        # -------------------------
        if injury == "Auto Accident":
            p1_parts = [
                f"{reports} {pro['subj']} was involved in a {self.aa_moving_var.get().strip().lower()} "
                f"on {doi}. The patient states the {self.aa_other_part_var.get().strip().lower()} portion of the "
                f"other vehicle struck {pro['poss']} vehicle on the "
                f"{self.aa_patient_side_var.get().strip().lower()}, and the mechanism of injury "
                f"most closely resembles a {self.aa_resembles_var.get().strip().lower()} collision."
            ]

            typed_course = _clean(self.course_notes_var.get())
            if typed_course:
                p1_parts.append(self._ensure_period(typed_course))

            p1 = " ".join(p1_parts)

        elif injury == "Slip and Fall":
            parts = [f"{reports} {pro['subj']} sustained a slip and fall injury on {doi}."]

            if self.sf_circumstance_var.get() != "(none)":
                parts.append(f"The patient states the incident involved {self.sf_circumstance_var.get().lower()}")
            if self.sf_landing_var.get() != "(none)":
                parts.append(f"and that {pro['subj']} landed primarily on the {self.sf_landing_var.get().lower()}.")

            typed_course = _clean(self.course_notes_var.get())
            if typed_course:
                parts.append(self._ensure_period(typed_course))

            p1 = " ".join(parts)

        elif injury == "Dog Bite":
            parts = [f"{reports} {pro['subj']} sustained injuries due to a dog bite on {doi}."]

            if self.db_location_var.get() != "(none)":
                parts.append(f"The patient states the bite involved the {self.db_location_var.get().lower()}")
            if self.db_severity_var.get() != "(none)":
                parts.append(f"and describes the bite as a {self.db_severity_var.get().lower()} type of wound.")

            typed_course = _clean(self.course_notes_var.get())
            if typed_course:
                parts.append(self._ensure_period(typed_course))

            p1 = " ".join(parts)

        else:
            parts = [f"{reports} sustained the following mechanism of injury on {doi}."]

            typed_course = _clean(self.course_notes_var.get())
            if typed_course:
                parts.append(self._ensure_period(typed_course))

            p1 = " ".join(parts)


        # -------------------------
        # PARAGRAPH 2 – MEDICAL
        # -------------------------
        medical_parts: list[str] = []

        if self.treatment_received_var.get() == "Did receive":
            setting = _clean(self.care_setting_var.get())
            facility = _clean(self.facility_name_var.get())
            if setting and setting != "(none)":
                line = f"The patient sought medical care at a {setting.lower()}"
                line += f", specifically at {facility}." if facility else "."
                medical_parts.append(line)
            typed_prior = _clean(self.prior_care_var.get())
            if typed_prior:
                medical_parts.append(self._ensure_period(typed_prior))
        else:
            medical_parts.append("The patient did not receive medical treatment immediately following the incident.")

        if self.meds_prescribed_var.get() == "Was prescribed" and self._meds_selected:
            meds = ", ".join([_clean(x).lower() for x in self._meds_selected if _clean(x)])
            if meds:
                medical_parts.append(f"The patient was prescribed medications including {meds}.")

        typed_meds = _clean(self.meds_var.get())
        if typed_meds and self.meds_prescribed_var.get() == "Was prescribed":
            medical_parts.append(self._ensure_period(typed_meds))

        img_sentence = _clean(self._imaging_sentence_from_blocks())
        if img_sentence:
            medical_parts.append(img_sentence)

        # Typed diagnostics notes flow as part of paragraph 2
        # Typed prior care notes (legacy textbox) as part of paragraph 2
        # Typed diagnostics notes flow as part of paragraph 2  ✅ MUST REMAIN LAST
        typed_diag = _clean(self.diagnostics_var.get())
        if typed_diag:
            medical_parts.append(self._ensure_period(typed_diag))


        p2 = " ".join([x for x in medical_parts if _clean(x)])

        # -------------------------
        # PARAGRAPH 3 – COURSE & REGIONS
        # -------------------------
        
        
        course = _clean(self.course_var.get()).lower()
        regions = self._injured_regions_from_provider()

        p3_parts: list[str] = []
        if course:
            p3_parts.append(f"Since the date of injury, the patient reports that the condition has been {course}.")
        #if regions:
            #p3_parts.append("The patient reports injuries involving the following body regions: " + ", ".join(regions) + ".")
        if regions:
            p3_parts.append(
                "The patient reports injuries to the following area or body regions: "
                + _join_with_and(regions) + "."
            )


        # ✅ NEW: typed course notes (final sentence of this paragraph area)
        #typed_course = _clean(self.course_notes_var.get())
        #if typed_course:
            #p3_parts.append(self._ensure_period(typed_course))


        p3 = " ".join([x for x in p3_parts if _clean(x)])

        # -------------------------
        # FINAL MOI
        # -------------------------
        final_moi = "\n\n".join(p for p in (p1, p2, p3, AUTO_MOI_TAG) if _clean(p))    
        self._set_moi_text(final_moi)       


    def _set_moi_text(self, text: str):
        text = text or ""
        self._internal_set_moi = True
        try:
            self.moi_var.set(text)
            if self._moi_text is not None and self._moi_text.winfo_exists():
                self._moi_text.delete("1.0", "end")
                self._moi_text.insert("1.0", text)
        finally:
            self._internal_set_moi = False

    # ---------------- UI ----------------
    def _build_ui(self):
        padx = 10

        self._section_buttons = {}

        style = ttk.Style()

        style.configure(
            "HOI.Section.TButton",
            font=("Segoe UI", 10, "normal")
        )

        style.configure(
            "HOI.Section.Active.TButton",
            font=("Segoe UI", 10, "bold")
        )

        # block buttons
        top = ttk.Frame(self)
        top.pack(fill="x", padx=padx, pady=(10, 6))

        ttk.Label(top, text="HOI Blocks:").pack(side="left", padx=(0, 8))

        self.block_buttons = ttk.Frame(top)
        self.block_buttons.pack(side="left", fill="x", expand=True)

        def add_btn(name):
            btn = tk.Button(
                self.block_buttons,
                text=name,
                font=("Segoe UI", 10),
                relief="raised",
                bd=1,
                command=lambda n=name: self._show_block(n),
            )
            btn.pack(side="left", padx=4)
            self._section_buttons[name] = btn



        add_btn("History of Injury")
        add_btn("Date of Injury")
        add_btn("Type of Injury")
        add_btn("Prior Care")
        add_btn("Medications")
        add_btn("Diagnostics")
        add_btn("Review of Findings")

        # container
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
            "Review of Findings": self._build_rof_block(self.container),

        }

        for f in self.frames.values():
            f.grid(row=0, column=0, sticky="nsew")

    def _show_block(self, name: str):
        if name in self.frames:
            self.active_block.set(name)
            self.frames[name].tkraise()

            for key, btn in self._section_buttons.items():
                btn.configure(font=("Segoe UI", 10, "bold") if key == name else ("Segoe UI", 10))

            self._changed()



    # ---------------- Blocks ----------------
    def _build_history_block(self, parent):
        f = ttk.LabelFrame(parent, text="History of Injury")

        toggle_row = ttk.Frame(f)
        toggle_row.pack(fill="x", padx=10, pady=(10, 6))

        ttk.Checkbutton(
            toggle_row,
            text="Auto-generate MOI from dropdowns (recommended)",
            variable=self.auto_moi_var,
            command=self._regen_moi_now,
        ).pack(side="left")

        ttk.Button(toggle_row, text="Regenerate now", command=self._regen_moi_now).pack(side="left", padx=(10, 0))

        ttk.Label(f, text="Mechanism of Injury (MOI):").pack(anchor="w", padx=10, pady=(6, 4))

        txt = tk.Text(f, height=12, wrap="word")
        txt.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self._moi_text = txt
        txt.insert("1.0", self.moi_var.get() or "")
        self._bind_text_to_var(txt, self.moi_var, is_moi=True)
        return f

    def _build_doi_block(self, parent):
        f = ttk.LabelFrame(parent, text="Date of Injury / Patient Info")

        ttk.Label(f, text="Date of Injury (MM/DD/YYYY):").grid(row=0, column=0, sticky="w", padx=10, pady=10)
        ttk.Entry(f, textvariable=self.doi_var, width=18).grid(row=0, column=1, sticky="w", padx=10, pady=10)

        ttk.Label(f, text="Sex (for pronouns in MOI):").grid(row=1, column=0, sticky="w", padx=10, pady=(0, 10))
        ttk.Combobox(f, textvariable=self.sex_var, values=self.SEX_OPTIONS, state="readonly", width=18)\
            .grid(row=1, column=1, sticky="w", padx=10, pady=(0, 10))

        f.grid_columnconfigure(2, weight=1)
        return f

    def _build_type_block(self, parent):
        f = ttk.LabelFrame(parent, text="Type of Injury (Structured)")

        ttk.Label(f, text="Sex (pronouns):").grid(row=0, column=0, sticky="w", padx=10, pady=(10, 4))
        sex_row = ttk.Frame(f)
        sex_row.grid(row=0, column=1, sticky="w", padx=10, pady=(10, 4))

        ttk.Radiobutton(sex_row, text="Male", value="Male", variable=self.sex_var).pack(side="left")
        ttk.Radiobutton(sex_row, text="Female", value="Female", variable=self.sex_var).pack(side="left", padx=(10, 0))
        ttk.Radiobutton(sex_row, text="Unknown", value="(unknown)", variable=self.sex_var).pack(side="left", padx=(10, 0))

        ttk.Label(f, text="Type:").grid(row=1, column=0, sticky="w", padx=10, pady=10)
        ttk.Combobox(f, textvariable=self.injury_type_var, values=self.INJURY_TYPES, state="readonly", width=18)\
            .grid(row=1, column=1, sticky="w", padx=10, pady=10)

        panel = ttk.Frame(f)
        panel.grid(row=2, column=0, columnspan=4, sticky="ew", padx=10, pady=(0, 10))
        panel.grid_columnconfigure(1, weight=1)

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

        sf = ttk.LabelFrame(panel, text="Slip and Fall Details")
        sf.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(0, 10))
        sf.grid_columnconfigure(1, weight=1)

        ttk.Label(sf, text="Circumstance:").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(sf, textvariable=self.sf_circumstance_var, values=self.SF_CIRCUMSTANCES, state="readonly", width=26)\
            .grid(row=0, column=1, sticky="w", padx=8, pady=6)

        ttk.Label(sf, text="Primary landing area:").grid(row=1, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(sf, textvariable=self.sf_landing_var, values=self.SF_LANDING, state="readonly", width=26)\
            .grid(row=1, column=1, sticky="w", padx=8, pady=6)

        db = ttk.LabelFrame(panel, text="Dog Bite Details")
        db.grid(row=2, column=0, columnspan=4, sticky="ew")
        db.grid_columnconfigure(1, weight=1)

        ttk.Label(db, text="Bite location:").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(db, textvariable=self.db_location_var, values=self.DB_LOCATION, state="readonly", width=26)\
            .grid(row=0, column=1, sticky="w", padx=8, pady=6)

        ttk.Label(db, text="Bite severity:").grid(row=1, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(db, textvariable=self.db_severity_var, values=self.DB_SEVERITY, state="readonly", width=26)\
            .grid(row=1, column=1, sticky="w", padx=8, pady=6)

        course = ttk.LabelFrame(panel, text="Clinical Course (Common)")
        course.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(10, 0))
        course.grid_columnconfigure(1, weight=1)

        ttk.Label(course, text="Course:").grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ttk.Combobox(
            course,
            textvariable=self.course_var,
            values=self.COURSE,
            state="readonly",
            width=26
        ).grid(row=0, column=1, sticky="w", padx=8, pady=6)

        # ✅ NEW: small textbox appended to paragraph 3 (like Diagnostics behavior)
        ttk.Label(course, text="(Optional) Course notes (adds last sentence):", foreground="gray")\
            .grid(row=1, column=0, columnspan=2, sticky="w", padx=8, pady=(6, 2))

        txt_course = tk.Text(course, height=3, wrap="word")  # small so it won’t hide bottom buttons
        txt_course.grid(row=2, column=0, columnspan=2, sticky="ew", padx=8, pady=(0, 8))
        txt_course.insert("1.0", self.course_notes_var.get() or "")
        self._bind_text_to_var(txt_course, self.course_notes_var)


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
        ttk.Combobox(f, textvariable=self.treatment_received_var, values=self.TREATMENT_RECEIVED, state="readonly", width=18)\
            .grid(row=0, column=1, sticky="w", padx=10, pady=10)

        ttk.Label(f, text="Treatment setting:").grid(row=1, column=0, sticky="w", padx=10, pady=(0, 10))
        ttk.Combobox(f, textvariable=self.care_setting_var, values=self.CARE_SETTING, state="readonly", width=18)\
            .grid(row=1, column=1, sticky="w", padx=10, pady=(0, 10))

        ttk.Label(f, text="Facility name (optional):").grid(row=2, column=0, sticky="w", padx=10, pady=(0, 10))
        ttk.Entry(f, textvariable=self.facility_name_var, width=32).grid(row=2, column=1, sticky="w", padx=10, pady=(0, 10))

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
        ttk.Combobox(f, textvariable=self.meds_prescribed_var, values=self.MEDS_PRESCRIBED, state="readonly", width=18)\
            .grid(row=0, column=1, sticky="w", padx=10, pady=10)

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
            self._regen_moi_now()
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
        ttk.Combobox(f, textvariable=self.imaging_done_var, values=self.IMAGING_DONE, state="readonly", width=18)\
            .grid(row=0, column=1, sticky="w", padx=10, pady=10)

        # controls row
        ctrls = ttk.Frame(f)
        ctrls.grid(row=1, column=0, columnspan=3, sticky="ew", padx=10, pady=(0, 8))
        ttk.Button(ctrls, text="Add Imaging Block", command=self._add_imaging_block).pack(side="left")

        ttk.Label(ctrls, text="(Each block links imaging types to one or more body parts.)", foreground="gray")\
            .pack(side="left", padx=(10, 0))

        # lateral row
        row = ttk.Frame(f)
        row.grid(row=2, column=0, columnspan=3, sticky="ew", padx=10, pady=(0, 10))
        self._imaging_blocks_row = row

        # start with one block
        if not self.imaging_blocks:
            self._add_imaging_block()

        ttk.Separator(f).grid(row=3, column=0, columnspan=3, sticky="ew", padx=10, pady=(10, 10))
        ttk.Label(f, text="(Optional) Diagnostics notes (legacy):", foreground="gray")\
            .grid(row=4, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 4))

        txt = tk.Text(f, height=6, wrap="word")
        txt.grid(row=5, column=0, columnspan=3, sticky="nsew", padx=10, pady=(0, 10))
        txt.insert("1.0", self.diagnostics_var.get() or "")
        self._bind_text_to_var(txt, self.diagnostics_var)

        f.grid_columnconfigure(2, weight=1)
        f.grid_rowconfigure(5, weight=1)
        return f

    def _build_rof_block(self, parent):
        f = ttk.LabelFrame(parent, text="Review of Findings")

        ttk.Label(f, text="Clinical review of findings:").pack(
            anchor="w", padx=10, pady=(10, 4)
        )

        self.rof_text = tk.Text(f, height=10, wrap="word")
        self.rof_text.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # Restore saved value (if any)
        initial = ""
        if hasattr(self, "_hoi_struct"):
            initial = (self._hoi_struct.get("rof_text") or "")
        self.rof_text.insert("1.0", initial)

        # Ensure autosave triggers
        self.rof_text.bind("<KeyRelease>", lambda e: self._changed())
        self.rof_text.bind("<<Paste>>", lambda e: self.after(1, self._changed))
        self.rof_text.bind("<<Cut>>", lambda e: self.after(1, self._changed))

        return f


    # ---------------- Export ----------------
    def to_dict(self) -> dict:
        self._flush_all_text_widgets()

        imaging_blocks_struct = [b.to_dict() for b in self.imaging_blocks] if self.imaging_blocks else []

        return {
            "active_block": self.active_block.get(),
            # ✅ REVIEW OF FINDINGS (NEW, FIRST-CLASS FIELD)
            "rof_text": self.rof_text.get("1.0", "end-1c").strip(),
            "history": {"moi": self.moi_var.get()},
            "doi": {"date": self.doi_var.get()},
            "type": {"injury_type": self.injury_type_var.get()},
            "prior_care": {"text": self.prior_care_var.get()},
            "meds": {"text": self.meds_var.get()},
            "diagnostics": {"text": self.diagnostics_var.get()},
            "other": {"text": self.other_notes_var.get()},
            "struct": {
                "auto_moi": bool(self.auto_moi_var.get()),
                "sex": self.sex_var.get(),
                "course": self.course_var.get(),
                "course_notes": self.course_notes_var.get(),  # ✅ NEW (best place)
                "treatment_received": self.treatment_received_var.get(),
                "care_setting": self.care_setting_var.get(),
                "facility_name": self.facility_name_var.get(),
                "meds_prescribed": self.meds_prescribed_var.get(),
                "med_classes": list(self._meds_selected),

                "imaging_done": self.imaging_done_var.get(),
                "imaging_blocks": imaging_blocks_struct,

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
            rof = (data.get("rof_text") or "")
            if hasattr(self, "rof_text") and self.rof_text is not None and self.rof_text.winfo_exists():
                self.rof_text.delete("1.0", "end")
                self.rof_text.insert("1.0", rof)
            self.moi_var.set(((data.get("history") or {}).get("moi")) or "")
            self.doi_var.set(((data.get("doi") or {}).get("date")) or "")
            self.injury_type_var.set(((data.get("type") or {}).get("injury_type")) or "(none)")
            self.prior_care_var.set(((data.get("prior_care") or {}).get("text")) or "")
            self.meds_var.set(((data.get("meds") or {}).get("text")) or "")
            self.diagnostics_var.set(((data.get("diagnostics") or {}).get("text")) or "")
            self.other_notes_var.set(((data.get("other") or {}).get("text")) or "")

            struct = data.get("struct") or {}
            self.course_notes_var.set(struct.get("course_notes", ""))
            self.auto_moi_var.set(bool(struct.get("auto_moi", True)))

            self.sex_var.set(struct.get("sex", self.SEX_OPTIONS[0]))
            self.course_var.set(struct.get("course", self.COURSE[0]))

            self.treatment_received_var.set(struct.get("treatment_received", self.TREATMENT_RECEIVED[0]))
            self.care_setting_var.set(struct.get("care_setting", "(none)"))
            self.facility_name_var.set(struct.get("facility_name", ""))

            self.meds_prescribed_var.set(struct.get("meds_prescribed", self.MEDS_PRESCRIBED[0]))
            self._meds_selected = list(struct.get("med_classes") or [])

            self.imaging_done_var.set(struct.get("imaging_done", self.IMAGING_DONE[0]))

            # imaging blocks
            blocks = list(struct.get("imaging_blocks") or [])
            legacy_types = list(struct.get("imaging_types") or [])
            legacy_bp = _clean(struct.get("imaging_bodypart", "")) or "(none)"

            # Clear existing blocks
            for b in list(self.imaging_blocks):
                try:
                    b.destroy()
                except Exception:
                    pass
            self.imaging_blocks.clear()

            # Rebuild
            if blocks:
                for bd in blocks:
                    self._add_imaging_block(from_dict=bd or {})
            else:
                self._add_imaging_block(from_dict={
                    "types": legacy_types,
                    "parts": [legacy_bp] if legacy_bp not in ("", "(none)") else []
                })

            # update legacy vars too
            self._imaging_selected = legacy_types
            self.imaging_bodypart_var.set(legacy_bp)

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

            self._push_vars_into_text_widgets()
            self._restore_listbox_selection(self._meds_listbox, self.MED_CLASSES, self._meds_selected)

            if self._moi_text is not None and self._moi_text.winfo_exists():
                self._internal_set_moi = True
                try:
                    self._moi_text.delete("1.0", "end")
                    self._moi_text.insert("1.0", self.moi_var.get() or "")
                finally:
                    self._internal_set_moi = False

        finally:
            self._loading = False

        self._regen_moi_now()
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

            self.auto_moi_var.set(True)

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

            # reset imaging blocks to 1 empty
            for b in list(self.imaging_blocks):
                try:
                    b.destroy()
                except Exception:
                    pass
            self.imaging_blocks.clear()
        finally:
            self._loading = False

        # recreate one empty imaging block (after loading guard ends)
        if self._imaging_blocks_row is not None:
            self._add_imaging_block()

        # legacy reset
        self._imaging_selected = []
        self.imaging_bodypart_var.set("(none)")

        self.aa_moving_var.set(self.AA_ACCIDENT_TYPES[0])
        self.aa_other_part_var.set(self.AA_OTHER_VEHICLE_PART[0])
        self.aa_patient_side_var.set(self.AA_PATIENT_SIDE[0])
        self.aa_resembles_var.set(self.AA_RESEMBLES[0])

        self.sf_circumstance_var.set(self.SF_CIRCUMSTANCES[0])
        self.sf_landing_var.set(self.SF_LANDING[0])

        self.db_location_var.set(self.DB_LOCATION[0])
        self.db_severity_var.set(self.DB_SEVERITY[0])

        self._push_vars_into_text_widgets()

        self._regen_moi_now()
        self._show_block("History of Injury")
        self._changed()
