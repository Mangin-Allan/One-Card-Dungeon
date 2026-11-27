"""Singleton handling password hashes, JWT access tokens and refresh tokens."""

from __future__ import annotations

import hashlib
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import ClassVar

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher


class AuthManager:
    """Hashes passwords (Argon2), creates or decodes signed access tokens, and creates refresh tokens.

    The access token is a short JWT sent with every request. The refresh token is a long
    random value, stored hashed in the database, that only gives new tokens: a stolen access
    token is soon useless, and deleting the refresh token ends the session.

    Attributes:
        secret_key (str): Key used to sign tokens, read from ``AUTH_SECRET_KEY``.
        ACCESS_TOKEN_LIFETIME (timedelta): Lifetime of an access token.
        REFRESH_TOKEN_LIFETIME (timedelta): Lifetime of a refresh token.
    """

    _instance: ClassVar[AuthManager | None] = None
    _ALGORITHM: ClassVar[str] = "HS256"
    ACCESS_TOKEN_LIFETIME: ClassVar[timedelta] = timedelta(minutes=15)
    REFRESH_TOKEN_LIFETIME: ClassVar[timedelta] = timedelta(hours=24)
    # The minimum of OWASP for Argon2id (19 MiB, 2 passes, 1 thread), and not the default of pwdlib
    # (64 MiB, 3 passes, 4 threads): with the little CPU of the deployed API, the default took
    # about 4.5 s per login. The hashes made with other settings are made again at login.
    _password_hash: ClassVar[PasswordHash] = PasswordHash(
        (Argon2Hasher(time_cost=2, memory_cost=19456, parallelism=1),)
    )

    def __init__(self, secret_key: str) -> None:
        """Stores the token signing key.

        Args:
            secret_key (str): Key used to sign and verify tokens.
        """
        self.secret_key = secret_key

    @classmethod
    def getInstance(cls) -> AuthManager:
        """Returns the shared manager, built from ``AUTH_SECRET_KEY``.

        Returns:
            AuthManager: Process-wide authentication manager.

        Raises:
            OSError: If ``AUTH_SECRET_KEY`` is not set.
        """
        if cls._instance is None:
            secret_key = os.getenv("AUTH_SECRET_KEY")
            if not secret_key:
                raise OSError("AUTH_SECRET_KEY is not set")
            cls._instance = AuthManager(secret_key)
        return cls._instance

    def hash_password(self, plain_password: str) -> str:
        """Hashes a password with a random salt.

        Args:
            plain_password (str): Password sent by the client.

        Returns:
            str: Argon2 hash, salt included.
        """
        return self._password_hash.hash(plain_password)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Checks a password against a hash made by ``hash_password``.

        Args:
            plain_password (str): Password sent by the client.
            hashed_password (str): Stored hash.

        Returns:
            bool: ``True`` if the password matches the hash.
        """
        return self._password_hash.verify(plain_password, hashed_password)

    def verify_and_update(self, plain_password: str, hashed_password: str) -> tuple[bool, str | None]:
        """Checks a password, and hashes it again if its hash was made with other settings.

        Args:
            plain_password (str): Password sent by the client.
            hashed_password (str): Stored hash.

        Returns:
            tuple[bool, str | None]: Whether the password matches the hash, and the new hash to
                store if the old one must be replaced (None otherwise).
        """
        return self._password_hash.verify_and_update(plain_password, hashed_password)

    def create_acces_token(self, data: str) -> str:
        """Creates a signed token whose subject is ``data``.

        Args:
            data (str): Subject stored in the token (the player id).

        Returns:
            str: Encoded JWT, valid for ``ACCESS_TOKEN_LIFETIME``.
        """
        expire = datetime.now(UTC) + self.ACCESS_TOKEN_LIFETIME
        return jwt.encode(
            {"sub": data, "exp": expire}, self.secret_key, algorithm=self._ALGORITHM
        )

    def decode_token(self, token: str) -> str:
        """Verifies a token and returns its subject.

        Args:
            token (str): Encoded JWT.

        Returns:
            str: Subject stored in the token.

        Raises:
            ValueError: If the token is invalid, expired, or has no subject.
        """
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self._ALGORITHM],
                options={"require": ["sub", "exp"]},
            )
        except jwt.InvalidTokenError as error:
            raise ValueError("Invalid token") from error
        return payload["sub"]

    @staticmethod
    def create_refresh_token() -> str:
        """Creates a new random refresh token.

        Returns:
            str: Unguessable token (256 random bits), to give to the client only.
        """
        return secrets.token_urlsafe(32)

    @staticmethod
    def hash_refresh_token(token: str) -> str:
        """Hashes a refresh token before storing or searching it.

        SHA-256 is enough here, unlike passwords: the token is random and long, so it
        can't be guessed from its hash, and the same token always gives the same hash
        to find its row.

        Args:
            token (str): Refresh token sent by the client.

        Returns:
            str: Hexadecimal SHA-256 hash.
        """
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
