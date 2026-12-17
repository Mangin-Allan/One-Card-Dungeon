"""Ask the player to pick a file with the operating system's own dialog."""

import shutil
import subprocess
import sys
from pathlib import Path
from subprocess import Popen

# Tk fallback, run in its own process so it never shares a display connection with pygame.
_TK_SCRIPT = """
import sys
from tkinter import Tk, filedialog

root = Tk()
root.withdraw()
root.attributes("-topmost", True)
chosen = filedialog.askopenfilename(
    parent=root,
    title="Select a map file",
    initialdir=sys.argv[1],
    filetypes=[("JSON files", "*.json")],
)
if chosen:  # a cancelled dialog returns an empty value (sometimes an empty tuple)
    print(chosen)
"""


class FileDialogService:
    """
    Ask the player for a file with the operating system's dialog.

    The dialog is zenity on Linux when it is installed, otherwise the tkinter one. It runs in its
    own process (it never shares a display connection with pygame), and ``choose_json_file`` waits
    for it to close: call it from ``Tasks.run``, so the game goes on meanwhile.

    Methods:
        choose_json_file(initial_directory: Path | None = None) -> Path | None:
            Open the dialog and wait for the chosen file.
    """

    @staticmethod
    def choose_json_file(initial_directory: Path | None = None) -> Path | None:
        """
        Open a dialog to choose a JSON file, and wait until it is closed (in a background thread).

        Args:
            initial_directory (Path | None): The directory shown first, the user's home by default.

        Returns:
            Path | None: The chosen file, None if the dialog was cancelled or is unavailable (for
                example tkinter is not installed).
        """
        start = str(initial_directory or Path.home())
        if sys.platform.startswith("linux") and shutil.which("zenity"):
            command = [
                "zenity", "--file-selection", "--title=Select a map file",
                f"--filename={start}/", "--file-filter=JSON files | *.json",
            ]
        else:
            command = [sys.executable, "-I", "-c", _TK_SCRIPT, start]
        process = Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        output, _ = process.communicate()
        chosen = output.strip()
        return Path(chosen) if process.returncode == 0 and chosen else None
