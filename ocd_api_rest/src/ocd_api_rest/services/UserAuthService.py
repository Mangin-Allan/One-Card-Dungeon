"""Application service handling player registration and login."""

from ocd_api_rest.dtos.PlayerDTOOut import PlayerDTOOut
from ocd_api_rest.dtos.UserAuthDTOIn import UserAuthDTOIn
from ocd_api_rest.entitys.PlayerEntity import Player
from ocd_api_rest.repositorys.UserAuthRepository import UserAuthRepository
from ocd_api_rest.shared.AuthManager import AuthManager


class UserAuthService:
    """Creates players and exchanges their credentials for a token.

    Attributes:
        _repository (UserAuthRepository): SQL repository containing players.
        _authManager (AuthManager): Password hashing and token manager.
    """

    def __init__(
        self,
        repository: UserAuthRepository | None = None,
        auth_manager: AuthManager | None = None,
    ) -> None:
        """Injects dependencies or uses their default implementations.

        Args:
            repository (UserAuthRepository | None): Injectable SQL repository;
                creates a ``UserAuthRepository`` by default.
            auth_manager (AuthManager | None): Injectable manager; uses
                ``AuthManager.getInstance()`` by default.
        """
        self._repository = (
            repository if repository is not None else UserAuthRepository()
        )
        self._authManager = (
            auth_manager if auth_manager is not None else AuthManager.getInstance()
        )

    async def register(self, data: UserAuthDTOIn) -> PlayerDTOOut:
        """Creates a player with a hashed password.

        Args:
            data (UserAuthDTOIn): Username and plain password.

        Returns:
            PlayerDTOOut: Created player with its generated identifier.

        Raises:
            ValueError: If the username is already taken.
            RuntimeError: If SQL does not return an identifier.
        """
        if await self._repository.get_by_username(data.username) is not None:
            raise ValueError(f"Username {data.username} already exists")

        player = await self._repository.create(Player(
            username=data.username,
            pwd_hash=self._authManager.hash_password(data.password),
        ))
        if player.id is None:
            raise RuntimeError(f"The id of the player {player.username} is None")

        return PlayerDTOOut(id=player.id, username=player.username)

    async def get_by_username(self, username: str) -> PlayerDTOOut | None:
        """Finds a player by username.

        Args:
            username (str): Unique player name.

        Returns:
            PlayerDTOOut | None: The player, or ``None`` if no account has this name.
        """
        player = await self._repository.get_by_username(username)
        if player is None or player.id is None:
            return None
        return PlayerDTOOut(id=player.id, username=player.username)

    async def getToken(self, username: str, password: str) -> str | None:
        """Checks credentials and returns an access token.

        Args:
            username (str): Player name.
            password (str): Plain password.

        Returns:
            str | None: Token whose subject is the player id, or ``None`` if
                the credentials are wrong.
        """
        player = await self._repository.get_by_username(username)
        if player is None or player.id is None:
            return None
        if not self._authManager.verify_password(password, player.pwd_hash):
            return None
        return self._authManager.create_acces_token(str(player.id))

    async def refresh_token(self, player_id: int) -> str | None:
        """Gives a new access token to a player whose token is still valid.

        Args:
            player_id (int): Player of the current token.

        Returns:
            str | None: New token, or ``None`` if the player no longer exists.
        """
        if await self._repository.get(player_id) is None:
            return None
        return self._authManager.create_acces_token(str(player_id))
