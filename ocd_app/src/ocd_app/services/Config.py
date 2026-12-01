"""The constants of the application: window size, where its files are kept and the API address."""

import os


class Config:
    """
    The constants of the application.

    Attributes:
        WINDOW_ASPECT_RATIO (float): The width / height ratio of the game screen.
        MIN_WINDOW_SIZE (tuple[int, int]): The smallest size of the window, in pixels.
        PREFERENCES_FILE (str): The JSON file of the preferences of the player.
        API_URL (str): The address of the REST API, from OCD_API_URL (the deployed API by default).
        GAME_SERVER_URL (str): The HTTP address of the multiplayer server (rooms), from
            OCD_GAME_SERVER_URL (the deployed server by default).
        GAME_SOCKET_URL (str): The Socket.IO address of the multiplayer server (lobby, games), from
            OCD_GAME_SOCKET_URL (the deployed server by default).
        BOT_GENOME_FILE (str): The genome (best_genome.json of a training) the bot plays with, from
            OCD_BOT_GENOME; empty for the genome shipped with the game for the class of the player.
    """

    WINDOW_ASPECT_RATIO = 9 / 7
    MIN_WINDOW_SIZE = (600, 466)

    SOUNDS_FOLDER = "ocd_app/assets/sounds"  # like AssetManager: the game is run from the repository root
    PREFERENCES_FILE = "./preferences.json"  # not settings.json: that name is the VS Code one

    API_URL = os.getenv("OCD_API_URL", "https://codefirst.iut.uca.fr/kubernetes/iut-inf63-projets-etudiants-onecarddungeon/api-rest")
    GAME_SERVER_URL = os.getenv(
        "OCD_GAME_SERVER_URL",
        "https://codefirst.iut.uca.fr/kubernetes/iut-inf63-projets-etudiants-onecarddungeon/api-websocket",
    )
    GAME_SOCKET_URL = os.getenv(
        "OCD_GAME_SOCKET_URL",
        "wss://codefirst.iut.uca.fr/kubernetes/web-socket/iut-inf63-projets-etudiants-onecarddungeon/api-websocket",
    )
    # Le bot joue avec ce génome : changer de génome, c'est juste changer ce chemin
    BOT_GENOME_FILE = os.getenv("OCD_BOT_GENOME", "")
