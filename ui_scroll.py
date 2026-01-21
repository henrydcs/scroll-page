# import tkinter as tk
# from tkinter import ttk

# class ScrollFrame(ttk.Frame):
#     def __init__(self, parent):
#         super().__init__(parent)

#         canvas = tk.Canvas(self, highlightthickness=0)
#         scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)

#         self.content = ttk.Frame(canvas)

#         self.content.bind(
#             "<Configure>",
#             lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
#         )

#         canvas.create_window((0, 0), window=self.content, anchor="nw")
#         canvas.configure(yscrollcommand=scrollbar.set)

#         canvas.pack(side="left", fill="both", expand=True)
#         scrollbar.pack(side="right", fill="y")
        
# import platform

import tkinter as tk
from tkinter import ttk
import platform


class ScrollFrame(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)

        self.canvas = tk.Canvas(self, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)

        self.content = ttk.Frame(self.canvas)

        self.content.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        # ✅ Bind wheel only when mouse is over the scroll area
        self._bind_wheel_on_hover()

    def _bind_wheel_on_hover(self):
        # Hover detection: entering canvas or its inner content enables wheel scroll
        self.canvas.bind("<Enter>", self._enable_mousewheel)
        self.canvas.bind("<Leave>", self._disable_mousewheel)
        self.content.bind("<Enter>", self._enable_mousewheel)
        self.content.bind("<Leave>", self._disable_mousewheel)

    def _enable_mousewheel(self, event=None):
        sys = platform.system()

        if sys in ("Windows", "Darwin"):  # Windows / macOS
            self.bind_all("<MouseWheel>", self._on_mousewheel)
        else:  # Linux
            self.bind_all("<Button-4>", self._on_mousewheel)
            self.bind_all("<Button-5>", self._on_mousewheel)

    def _disable_mousewheel(self, event=None):
        sys = platform.system()

        if sys in ("Windows", "Darwin"):
            self.unbind_all("<MouseWheel>")
        else:
            self.unbind_all("<Button-4>")
            self.unbind_all("<Button-5>")

    def _on_mousewheel(self, event):
        # Linux (Button-4/5)
        if getattr(event, "num", None) == 4:
            self.canvas.yview_scroll(-1, "units")
            return
        if getattr(event, "num", None) == 5:
            self.canvas.yview_scroll(1, "units")
            return

        # Windows/macOS: MouseWheel with delta
        delta = event.delta

        # macOS delta is often smaller; normalize a bit
        if platform.system() == "Darwin":
            step = -1 if delta > 0 else 1
        else:
            step = -1 * int(delta / 120)

        if step != 0:
            self.canvas.yview_scroll(step, "units")
