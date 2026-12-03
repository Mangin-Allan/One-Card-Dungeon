"""Application service handling player registration, login, token renewal and logout."""

import asyncio
from datetime import UTC, datetime

from ocd_api_rest.dtos.AdminPlayerDTOOut import AdminPlayerDTOOut
from ocd_api_rest.dtos.PlayerDTOOut import PlayerDTOOut
from ocd_api_rest.dtos.TokenDTOOut import TokenDTOOut
from ocd_api_rest.dtos.UserAuthDTOIn import UserAuthDTOIn
from ocd_api_rest.entitys.PlayerEntity import Player
from ocd_api_rest.entitys.RefreshTokenEntity import RefreshToken
from ocd_api_rest.repositorys.RefreshTokenRepository import RefreshTokenRepository
from ocd_api_rest.repositorys.UserAuthRepository import UserAuthRepository
from ocd_api_rest.services.SaveService import SaveService
from ocd_api_rest.shared.AuthManager import AuthManager
from ocd_api_rest.shared.FilterOption import FilterCondition, FilterOption


class PlayerNotFoundError(LookupError):
    """Raised when an administrator targets a player that does not exist."""


class PlayerAdminActionError(PermissionError):
    """Raised when an administrator action violates an account-protection rule."""


class UserAuthService:
    """Creates players, exchanges their credentials for tokens, renews and revokes them.

    Attributes:
        _repository (UserAuthRepository): SQL repository containing players.
        _refreshRepository (RefreshTokenRepository): SQL repository containing refresh tokens.
        _authManager (AuthManager): Password hashing and token manager.
    """

    def __init__(
        self,
        repository: UserAuthRepository | None = None,
        auth_manager: AuthManager | None = None,
        refresh_repository: RefreshTokenRepository | None = None,
        save_service: SaveService | None = None,
    ) -> None:
        """Injects dependencies or uses their default implementations.

        Args:
            repository (UserAuthRepository | None): Injectable SQL repository;
                creates a ``UserAuthRepository`` by default.
            auth_manager (AuthManager | None): Injectable manager; uses
                ``AuthManager.getInstance()`` by default.
            refresh_repository (RefreshTokenRepository | None): Injectable SQL repository;
                creates a ``RefreshTokenRepository`` by default.
            save_service (SaveService | None): Save cleanup service, created only when needed.
        """
        self._repository = (
            repository if repository is not None else UserAuthRepository()
        )
        self._refreshRepository = (
            refresh_repository if refresh_repository is not None else RefreshTokenRepository()
        )
        self._authManager = (
            auth_manager if auth_manager is not None else AuthManager.getInstance()
        )
        self._saveService = save_service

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
            # Hashing takes the CPU for a while: in a thread, the other requests go on meanwhile.
            pwd_hash=await asyncio.to_thread(self._authManager.hash_password, data.password),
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

    async def get_admin_players(self) -> list[AdminPlayerDTOOut]:
        """Returns player identifiers, usernames and admin status for the admin screen."""
        filters = FilterOption(order={"username": "ASC"}, count=100)
        page = await self._repository.getAll(filters)
        players = list(page.data)
        while page.page < page.total_page:
            filters = filters.model_copy(update={"page": page.page + 1})
            page = await self._repository.getAll(filters)
            players.extend(page.data)
        if any(player.id is None for player in players):
            raise RuntimeError("A persisted player has no identifier")
        return [
            AdminPlayerDTOOut(id=player.id, username=player.username, is_admin=player.is_admin)
            for player in players
            if player.id is not None
        ]

    async def change_password(self, player_id: int, password: str) -> None:
        """Sets a player's password and revokes their refresh tokens."""
        player = await self._repository.get(player_id)
        if player is None:
            raise PlayerNotFoundError(f"Player {player_id} not found")
        player.pwd_hash = await asyncio.to_thread(self._authManager.hash_password, password)
        await self._repository.update(player_id, player)
        await self._refreshRepository.delete_for_player(player_id)

    async def set_admin_role(
        self, player_id: int, is_admin: bool, admin_id: int
    ) -> None:
        """Changes another player's administrator role without removing the last admin."""
        if player_id == admin_id:
            raise PlayerAdminActionError("Administrators cannot change their own role")

        player = await self._repository.get(player_id)
        if player is None:
            raise PlayerNotFoundError(f"Player {player_id} not found")

        if player.is_admin and not is_admin:
            admins = await self._repository.getAll(
                FilterOption(
                    filters=FilterCondition(field="is_admin", value="true"),
                    count=2,
                )
            )
            if len(admins.data) <= 1:
                raise PlayerAdminActionError("The last administrator cannot be demoted")

        player.is_admin = is_admin
        await self._repository.update(player_id, player)

    async def delete_player(self, player_id: int, admin_id: int) -> None:
        """Deletes a player, their saves and sessions, while preserving the last admin."""
        if player_id == admin_id:
            raise PlayerAdminActionError("Administrators cannot delete their own account")

        player = await self._repository.get(player_id)
        if player is None:
            raise PlayerNotFoundError(f"Player {player_id} not found")

        if player.is_admin:
            admins = await self._repository.getAll(
                FilterOption(
                    filters=FilterCondition(field="is_admin", value="true"),
                    count=2,
                )
            )
            if len(admins.data) <= 1:
                raise PlayerAdminActionError("The last administrator cannot be deleted")

        if self._saveService is None:
            self._saveService = SaveService()
        await self._saveService.delete_for_player(player_id)
        await self._refreshRepository.delete_for_player(player_id)
        if not await self._repository.delete(player_id):
            raise PlayerNotFoundError(f"Player {player_id} not found")

    async def getToken(self, username: str, password: str) -> TokenDTOOut | None:
        """Checks credentials and opens a session: an access token and a refresh token.

        Args:
            username (str): Player name.
            password (str): Plain password.

        Returns:
            TokenDTOOut | None: Tokens of the player, or ``None`` if the credentials are wrong.
        """
        player = await self._repository.get_by_username(username)
        if player is None or player.id is None:
            return None
        valid, new_hash = await asyncio.to_thread(
            self._authManager.verify_and_update, password, player.pwd_hash
        )
        if not valid:
            return None
        if new_hash is not None:  # made with the old, slower settings: replaced by a lighter one
            player.pwd_hash = new_hash
            await self._repository.update(player.id, player)
        return await self._new_tokens(player)

    async def refresh(self, refresh_token: str) -> TokenDTOOut | None:
        """Exchanges a valid refresh token for new tokens.

        The refresh token is used once: it is deleted and replaced by a new one (rotation),
        so a stolen copy stops working as soon as the player renews their tokens.

        Args:
            refresh_token (str): Refresh token sent by the client.

        Returns:
            TokenDTOOut | None: New tokens, or ``None`` if the refresh token is unknown,
                already used, or expired.
        """
        stored = await self._refreshRepository.get_by_hash(
            self._authManager.hash_refresh_token(refresh_token)
        )
        if stored is None:
            return None
        await self._refreshRepository.delete(stored)
        if stored.expires_at <= datetime.now(UTC):
            return None
        player = await self._repository.get(stored.id_player)
        if player is None or player.id is None:
            return None
        return await self._new_tokens(player)

    async def logout(self, refresh_token: str) -> None:
        """Ends a session: its refresh token is deleted and can no longer give tokens.

        The access token stays valid until it expires (``ACCESS_TOKEN_LIFETIME``).

        Args:
            refresh_token (str): Refresh token of the session.
        """
        stored = await self._refreshRepository.get_by_hash(
            self._authManager.hash_refresh_token(refresh_token)
        )
        if stored is not None:
            await self._refreshRepository.delete(stored)

    async def _new_tokens(self, player: Player) -> TokenDTOOut:
        """Creates an access token and a stored refresh token for a player.

        Args:
            player (Player): Player of the session.

        Returns:
            TokenDTOOut: Tokens to give to the client.
        """
        if player.id is None:
            raise RuntimeError(f"The id of the player {player.username} is None")
        manager = self._authManager
        refresh_token = manager.create_refresh_token()
        await self._refreshRepository.create(RefreshToken(
            id_player=player.id,
            token_hash=manager.hash_refresh_token(refresh_token),
            expires_at=datetime.now(UTC) + manager.REFRESH_TOKEN_LIFETIME,
        ))
        return TokenDTOOut(
            access_token=manager.create_acces_token(str(player.id)),
            refresh_token=refresh_token,
            expires_in=int(manager.ACCESS_TOKEN_LIFETIME.total_seconds()),
            is_admin=player.is_admin,
        )
