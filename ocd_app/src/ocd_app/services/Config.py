"""The constants of the application: window size, where its files are kept and the API address."""

import os


class Config:
    """
    The constants of the application.

    Attributes:
        WINDOW_ASPECT_RATIO (float): The width / height ratio of the game screen.
        MIN_WINDOW_SIZE (tuple[int, int]): The smallest size of the window, in pixels.
        SAVED_GAME_FOLDER (str): The folder of the saved games.
        PREFERENCES_FILE (str): The JSON file of the preferences of the player.
        API_URL (str): The address of the REST API, from OCD_API_URL (the local API by default).
    """

    WINDOW_ASPECT_RATIO = 9 / 7
    MIN_WINDOW_SIZE = (600, 466)

    SAVED_GAME_FOLDER = "./games"
    SOUNDS_FOLDER = "ocd_app/assets/sounds"  # like AssetManager: the game is run from the repository root
    PREFERENCES_FILE = "./preferences.json"  # not settings.json: that name is the VS Code one

    API_URL = os.getenv("OCD_API_URL", "http://localhost:3000")
