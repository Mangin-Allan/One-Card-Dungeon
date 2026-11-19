import os
from typing import ClassVar
from sqlalchemy import Engine, create_engine
from sqlmodel import Session


class SqlEngine:
    
    engine: ClassVar[Engine | None] = None
    session: Session | None = None

    @classmethod
    def getSession(cls) -> Session:
        if cls.session is None:
            link = os.getenv("BDDLINK")
            if link is None:
                raise EnvironmentError("BDDLINK is not set")
            cls.engine = create_engine(link)
            cls.session = Session(cls.engine)
        
        return cls.session
