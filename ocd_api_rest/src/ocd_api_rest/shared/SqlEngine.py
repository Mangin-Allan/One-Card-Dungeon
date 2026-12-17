"""Central management of the SQLAlchemy engine and SQLModel sessions."""

import os
from typing import ClassVar

from ocd_api_rest.entitys.PlayerEntity import Player
from ocd_api_rest.entitys.RefreshTokenEntity import RefreshToken
from ocd_api_rest.entitys.SaveEntity import Save
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, create_engine


class SqlEngine:
    """Builds the SQL engine and provides a reusable session.

    Attributes:
        engine (Engine | None): Shared SQLAlchemy engine, created from ``DATABASE_URL``.
        session (Session | None): SQLModel session reused by repositories.
    """

    engine: ClassVar[Engine | None] = None
    session: Session | None = None
    models: ClassVar[tuple[type[SQLModel], ...]] = (Player, Save, RefreshToken)

    @classmethod
    def initialize_database(cls) -> Engine:
        """Creates the engine from ``DATABASE_URL`` and creates SQLModel tables.

        Returns:
            Engine: Initialized SQLAlchemy engine.

        Raises:
            EnvironmentError: If the ``DATABASE_URL`` variable is missing.
        """
        link = os.getenv("DATABASE_URL")
        if link is None:
            raise OSError("DATABASE_URL is not set")

        if cls.engine is None:
            cls.engine = create_engine(link)

        # Importing the entity modules above registers every table with SQLModel.
        SQLModel.metadata.create_all(cls.engine)
        return cls.engine

    @classmethod
    def getSession(cls) -> Session:
        """Returns the shared SQL session, initializing it when necessary.

        Returns:
            Session: SQLModel session bound to the configured engine.
        """
        if cls.session is None:
            cls.session = Session(cls.initialize_database())

        return cls.session
