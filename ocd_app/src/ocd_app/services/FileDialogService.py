"""Ask the player to pick a file with the operating system's own dialog."""

import shutil
import subprocess
import sys
from pathlib import Path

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


class FileDialogRequest:
    """
    A file dialog open in its own process, so it never blocks the game.

    The dialog is zenity on Linux when it is installed, otherwise the tkinter one.
    The caller asks is_done on each frame, then reads the result.

    Methods:
        is_done(self) -> bool:
            Tell whether the player has chosen a file or closed the dialog.
        result(self) -> Path | None:
            Get the chosen file.
    """

    def __init__(self, initial_directory: Path | None = None) -> None:
        """
        Open the dialog, only showing the JSON files.

        Args:
            initial_directory (Path | None): The directory shown first, the user's home by default.
        """
        start = str(initial_directory or Path.home())
        if sys.platform.startswith("linux") and shutil.which("zenity"):
            command = [
                "zenity", "--file-selection", "--title=Select a map file",
                f"--filename={start}/", "--file-filter=JSON files | *.json",
            ]
        else:
            command = [sys.executable, "-I", "-c", _TK_SCRIPT, start]
        self._process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
        )

    @property
    def is_done(self) -> bool:
        """Tell whether the player has chosen a file or closed the dialog."""
        return self._process.poll() is not None

    def result(self) -> Path | None:
        """
        Get the chosen file.

        Returns:
            Path | None: The file, or None if the dialog is not finished yet, was cancelled
                or is unavailable (for example tkinter is not installed).
        """
        if not self.is_done or self._process.returncode != 0:
            return None
        output = (self._process.stdout.read() if self._process.stdout else "").strip()
        return Path(output) if output else None
