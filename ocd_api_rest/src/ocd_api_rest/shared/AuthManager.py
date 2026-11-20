"""Singleton handling password hashes and JWT access tokens."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from typing import ClassVar

import jwt
from pwdlib import PasswordHash


class AuthManager:
    """Hashes passwords (Argon2) and creates or decodes signed access tokens.

    Attributes:
        secret_key (str): Key used to sign tokens, read from ``AUTH_SECRET_KEY``.
    """

    _instance: ClassVar[AuthManager | None] = None
    _ALGORITHM: ClassVar[str] = "HS256"
    _TOKEN_LIFETIME: ClassVar[timedelta] = timedelta(hours=24)
    _password_hash: ClassVar[PasswordHash] = PasswordHash.recommended()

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

    def create_acces_token(self, data: str) -> str:
        """Creates a signed token whose subject is ``data``.

        Args:
            data (str): Subject stored in the token (the player id).

        Returns:
            str: Encoded JWT, valid for ``_TOKEN_LIFETIME``.
        """
        expire = datetime.now(UTC) + self._TOKEN_LIFETIME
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
