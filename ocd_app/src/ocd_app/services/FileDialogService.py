"""Ask the player to pick a file with the operating system's own dialog."""

import shutil
import subprocess
import sys
from pathlib import Path
from subprocess import Popen
from threading import Thread

import pygame

# Posted when the dialog is closed; the event has a `path` attribute: the chosen file or None.
FILE_DIALOG_CLOSED = pygame.event.custom_type()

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
    Open the operating system's file dialog without blocking the game.

    The dialog is zenity on Linux when it is installed, otherwise the tkinter one. It runs in its
    own process, watched by a thread which posts a FILE_DIALOG_CLOSED pygame event once it is closed.

    Attributes:
        None

    Methods:
        open_json_file(initial_directory: Path | None = None) -> None:
            Open the dialog, the answer comes as a FILE_DIALOG_CLOSED event.
    """

    @staticmethod
    def open_json_file(initial_directory: Path | None = None) -> None:
        """
        Open a dialog to choose a JSON file.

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
        process = Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        Thread(target=FileDialogService._post_when_closed, args=(process,), daemon=True).start()

    @staticmethod
    def _post_when_closed(process: Popen[str]) -> None:
        """
        Wait for the dialog to close, then post FILE_DIALOG_CLOSED.

        The path is None if the dialog was cancelled or is unavailable (for example tkinter
        is not installed).

        Args:
            process (Popen[str]): The dialog process.
        """
        output, _ = process.communicate()
        chosen = output.strip()
        path = Path(chosen) if process.returncode == 0 and chosen else None
        try:
            pygame.event.post(pygame.event.Event(FILE_DIALOG_CLOSED, path=path))
        except pygame.error:  # pygame has been shut down while the dialog was open
            pass
