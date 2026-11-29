"""What the login screen does with the pseudo and the password."""

from enum import Enum


class AuthMode(Enum):
    """Whether the login screen logs in an account or creates one. The value is the title of the screen."""

    LOGIN = "login_title"
    REGISTER = "register_title" 
