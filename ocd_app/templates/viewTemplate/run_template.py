"""Launch the app directly on the template view, with the redraw debugger enabled.

From the repository root (the venv having ocd_app installed, see the Makefile):
    python ocd_app/templates/viewTemplate/run_template.py

Copy this file next to a new view to try it on its own while building it.
"""

import os

# Show the redrawn regions from the start (F3 still toggles it).
os.environ.setdefault("OCD_DEBUG_REDRAW", "1")

from ocd_app.app import main
from TemplateView import TemplateView

if __name__ == "__main__":
    main(TemplateView)
