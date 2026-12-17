"""Lobby presence, cooperative invitations, and pre-game party configuration management."""

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from ocd_lib.factory.PlayerFactory import PlayerFactory


class DifficultyMode(str, Enum):
    """Available map difficulty modes for a new game."""
    EASY = "EASY"
    MEDIUM = "MEDIUM"
    HARD = "HARD"
    PERSONALIZED = "PERSONALIZED"


class LaunchMode(str, Enum):
    """Game launch modes selectable by the party leader from the lobby."""
    NEW_GAME = "newGame"
    LOAD = "load"


@dataclass
class PendingInvite:
    """
    Represents a pending cooperative invitation sent from a party leader to another player.

    Attributes:
        invite_id (str): Short unique identifier for the invitation.
        sender (str): Username of the player who sent the invitation.
        receiver (str): Username of the invited player.
    """
    invite_id: str
    sender: str
    receiver: str


@dataclass
class Party:
    """
    Represents a player group (1 or 2 players) and its collaborative pre-game configuration.

    Attributes:
        party_id (str): Unique identifier of the party.
        leader (str): Username of the party leader authorized to configure launch settings.
        members (list[str]): Ordered list of member usernames (leader first).
        launch_mode (LaunchMode): Whether the party will start a new game or load a save.
        in_setup (bool): Whether the party has entered the game setup screen.
        difficulty (DifficultyMode): Selected difficulty or custom map mode (`newGame`).
        custom_map_data (dict[str, Any] | None): Parsed JSON map payload when difficulty is `PERSONALIZED`.
        selected_classes (dict[str, str | None]): Mapping of member username to chosen character class.
        save_id (str | None): Identifier of the save file to restore (`load` mode).
        save_data (dict[str, Any] | None): Serialized game save dictionary (`load` mode).
    """
    party_id: str
    leader: str
    members: list[str] = field(default_factory=list[str])
    launch_mode: LaunchMode = LaunchMode.NEW_GAME
    in_setup: bool = False
    # Configuration pour "newGame"
    difficulty: DifficultyMode = DifficultyMode.EASY
    custom_map_data: dict[str, Any] | None = None
    selected_classes: dict[str, str | None] = field(default_factory=dict[str, str| None])
    # Configuration pour "load"
    save_id: str | None = None
    save_data: dict[str, Any] | None = None

    def can_start(self) -> bool:
        """
        Check whether all preconditions are satisfied to start the game.

        Returns:
            bool: `True` if classes/custom map (in `NEW_GAME`) or `save_data` (in `LOAD`) are ready.
        """
        if self.launch_mode == LaunchMode.NEW_GAME:
            if self.difficulty == DifficultyMode.PERSONALIZED and not self.custom_map_data:
                return False
            return all(self.selected_classes.get(m) is not None for m in self.members)
        return self.save_data is not None

    def to_dict(self) -> dict[str, Any]:
        """
        Serialize the party state into a JSON-compatible dictionary for real-time lobby sync.

        Returns:
            dict[str, Any]: Public summary of the party configuration and readiness.
        """
        return {
            "party_id": self.party_id,
            "leader": self.leader,
            "members": self.members,
            "launch_mode": self.launch_mode.value,
            "in_setup": self.in_setup,
            "difficulty": self.difficulty.value,
            "has_custom_map": self.custom_map_data is not None,
            "selected_classes": self.selected_classes,
            "save_id": self.save_id,
            "can_start": self.can_start(),
        }

EmitFn = Callable[[str, dict[str, Any]], Awaitable[None]]

class LobbyManager:
    """
    In-memory manager for connected lobby players, invitations, and cooperative parties.

    Attributes:
        online_players (dict[str, WebSocket]): Active lobby WebSockets indexed by username.
        pending_invites (dict[str, PendingInvite]): Unanswered invitations indexed by `invite_id`.
        parties (dict[str, Party]): Active parties indexed by `party_id`.
        player_party (dict[str, str]): Mapping from player username to their current `party_id`.
    """
    def __init__(self) -> None:
        """Initialize empty registries for online players, invites, and parties."""
        self.online_players: dict[str, str] = {}
        self.sid_to_pseudo: dict[str, str] = {}
        self.pending_invites: dict[str, PendingInvite] = {}
        self.parties: dict[str, Party] = {}
        self.player_party: dict[str, str] = {}
        self._emit: EmitFn | None = None

    @staticmethod
    def available_classes() -> list[str]:
        """
        Retrieve playable character class names dynamically registered in `ocd_lib`.

        Returns:
            list[str]: Available class identifiers, `PlayerBase` included (it is playable, like in solo).
        """
        return PlayerFactory.available_types()

    # ---------------------------------------------------------
    # 1. CONNEXION & PRÉSENCE
    # ---------------------------------------------------------
    
    def set_emitter(self, emit_fn: EmitFn) -> None:
        self._emit = emit_fn

    async def disconnect_by_sid(self, sid: str) -> None:
        """
        Disconnect the player of this socket.

        A cut connection comes back with a new socket, often before the server sees the old one
        closed: the end of the old socket is then ignored, the player is still online.
        """
        pseudo = self.sid_to_pseudo.pop(sid, None)
        if pseudo and self.online_players.get(pseudo) == sid:
            await self.disconnect(pseudo)

    async def connect(self, pseudo: str, sid: str) -> Party:
        """Put the player online; a player coming back (new socket) keeps their party."""
        self.online_players[pseudo] = sid
        self.sid_to_pseudo[sid] = pseudo
        party = self.get_party_by_player(pseudo)
        if party is not None:
            return party
        return self._ensure_solo_party(pseudo)

    def _ensure_solo_party(self, pseudo: str) -> Party:
        """
        Create and register a single-player party with a default character class.

        Args:
            pseudo (str): Username of the solo player.

        Returns:
            Party: The newly created solo `Party`.
        """
        party_id = str(uuid.uuid4())[:8]
        classes = self.available_classes()
        default_class = classes[0] if classes else None

        party = Party(
            party_id=party_id,
            leader=pseudo,
            members=[pseudo],
            selected_classes={pseudo: default_class},
        )
        self.parties[party_id] = party
        self.player_party[pseudo] = party_id
        return party

    async def disconnect(self, pseudo: str) -> None:
        """
        Remove a disconnected player, expire their outgoing invites, and disband their party.

        Any remaining partner is moved back into a fresh solo party and notified via WebSocket.

        Args:
            pseudo (str): Username of the player who disconnected.
        """
        self.online_players.pop(pseudo, None)

        # Nettoie les invitations envoyées par le joueur déconnecté
        expired_invites = [
            inv_id for inv_id, inv in self.pending_invites.items()
            if inv.sender == pseudo
        ]
        for inv_id in expired_invites:
            self.pending_invites.pop(inv_id, None)

        # Gestion de l'équipe si le joueur était dans un groupe
        party = self.get_party_by_player(pseudo)
        if party:
            self.parties.pop(party.party_id, None)
            remaining = [m for m in party.members if m != pseudo]
            for member in remaining:
                new_solo_party = self._ensure_solo_party(member)
                await self.notify_player(member, {
                    "type": "PARTY_UPDATED",
                    "party": new_solo_party.to_dict(),
                    "info": f"{pseudo} a quitté le groupe.",
                })
        self.player_party.pop(pseudo, None)

    async def leave_party(self, pseudo: str) -> None:
        """Disband the player's party and put every member in a fresh solo party."""
        party = self.get_party_by_player(pseudo)
        if party is None or len(party.members) < 2:
            raise ValueError("NOT_IN_PARTY")

        self.parties.pop(party.party_id, None)
        for member in party.members:
            solo_party = self._ensure_solo_party(member)
            await self.notify_player(member, {
                "type": "PARTY_UPDATED",
                "party": solo_party.to_dict(),
                "info": f"{pseudo} a quitté le groupe.",
            })

    async def restore_party(self, members: list[str], classes: list[str]) -> Party:
        """
        Put the players of a game back in one party, and tell them.

        A player who crashed during a game comes back alone (a solo party), and the other one
        was left alone too: their party is made again, in the order of the game.

        Args:
            members (list[str]): The pseudos of the players of the game, in player order.
            classes (list[str]): The classes of the players, in the same order.

        Returns:
            Party: The party of the game.
        """
        for member in members:
            old = self.get_party_by_player(member)
            if old is None:
                continue
            self.parties.pop(old.party_id, None)
            for other in old.members:
                if other not in members:  # someone who joined meanwhile goes back alone
                    await self.notify_player(other, {
                        "type": "PARTY_UPDATED",
                        "party": self._ensure_solo_party(other).to_dict(),
                    })

        party = Party(
            party_id=str(uuid.uuid4())[:8],
            leader=members[0],
            members=list(members),
            selected_classes={member: cls for member, cls in zip(members, classes, strict=False)},
        )
        self.parties[party.party_id] = party
        for member in members:
            self.player_party[member] = party.party_id
        await self.broadcast_party(party)
        return party

    def search_online(self, text: str, exclude: str | None = None) -> list[str]:
        """
        Search connected players whose usernames contain `text` (case-insensitive).

        Args:
            text (str): Substring filter to match against online usernames.
            exclude (str | None): Optional username to omit from results (typically the requester).

        Returns:
            list[str]: Matching online usernames.
        """
        return [
            p for p in self.online_players
            if text.lower() in p.lower() and p != exclude
        ]

    def get_party(self, party_id: str) -> Party | None:
        """
        Retrieve an active party by its unique ID.

        Args:
            party_id (str): Identifier of the party.

        Returns:
            Party | None: Matching `Party` if found, otherwise `None`.
        """
        return self.parties.get(party_id)

    def get_party_by_player(self, pseudo: str) -> Party | None:
        """
        Retrieve the party currently containing the specified player.

        Args:
            pseudo (str): Player username.

        Returns:
            Party | None: The player's current `Party` if found, otherwise `None`.
        """
        party_id = self.player_party.get(pseudo)
        return self.parties.get(party_id) if party_id else None

    # ---------------------------------------------------------
    # 2. INVITATIONS COOP (JOUEUR 1 -> JOUEUR 2)
    # ---------------------------------------------------------
    async def send_invite(self, sender: str, receiver: str) -> PendingInvite:
        """
        Create and send a cooperative party invitation to an online player.

        Args:
            sender (str): Username of the inviting player.
            receiver (str): Username of the target player.

        Returns:
            PendingInvite: The created invitation record.

        Raises:
            ValueError: With `"CANNOT_INVITE_SELF"`, `"PLAYER_OFFLINE"`, or `"PARTY_FULL"`.
        """
        if receiver == sender:
            raise ValueError("CANNOT_INVITE_SELF")

        receiver_ws = self.online_players.get(receiver)
        if not receiver_ws:
            raise ValueError("PLAYER_OFFLINE")

        sender_party = self.get_party_by_player(sender)
        if sender_party and len(sender_party.members) >= 2:
            raise ValueError("PARTY_FULL")

        invite_id = str(uuid.uuid4())[:8]
        invite = PendingInvite(invite_id=invite_id, sender=sender, receiver=receiver)
        self.pending_invites[invite_id] = invite

        await self.notify_player(receiver,{
            "type": "PARTY_INVITE",
            "invite_id": invite_id,
            "from": sender,
        })
        return invite

    async def accept_invite(self, invite_id: str, receiver: str) -> Party:
        """
        Accept a pending invitation, merge `receiver` into `sender`'s party, and broadcast updates.

        Args:
            invite_id (str): Identifier of the invitation being accepted.
            receiver (str): Username of the player accepting the invitation.

        Returns:
            Party: The updated two-player `Party`.

        Raises:
            ValueError: If the invitation is expired/invalid or the sender's party is already full.
        """
        invite = self.pending_invites.pop(invite_id, None)
        if not invite or invite.receiver != receiver:
            raise ValueError("Invitation expirée ou invalide.")

        party = self.get_party_by_player(invite.sender)
        if not party:
            party = self._ensure_solo_party(invite.sender)

        if len(party.members) >= 2:
            raise ValueError("L'équipe du chef est déjà complète.")

        # Supprime l'ancienne équipe solo de l'invité
        old_party_id = self.player_party.get(receiver)
        if old_party_id and old_party_id != party.party_id:
            self.parties.pop(old_party_id, None)

        classes = self.available_classes()
        default_guest_class = classes[1] if len(classes) > 1 else (classes[0] if classes else None)

        party.members.append(receiver)
        party.selected_classes[receiver] = default_guest_class
        self.player_party[receiver] = party.party_id

        await self.broadcast_party(party)
        return party

    async def decline_invite(self, invite_id: str, receiver: str) -> None:
        """
        Decline a pending invitation and notify the original sender if valid.

        Args:
            invite_id (str): Identifier of the invitation being declined.
            receiver (str): Username of the player declining the invitation.
        """
        invite = self.pending_invites.pop(invite_id, None)
        if invite and invite.receiver == receiver:
            await self.notify_player(invite.sender, {
                "type": "INVITE_DECLINED",
                "invite_id": invite_id,
                "by": receiver,
            })

    # ---------------------------------------------------------
    # 3. CONFIGURATION COLLABORATIVE DU SALON
    # ---------------------------------------------------------
    async def set_launch_mode(
        self,
        pseudo: str,
        launch_mode: LaunchMode | str,
        save_id: str | None = None,
        save_data: dict[str, Any] | None = None,
    ) -> Party:
        """
        Configure whether the party will launch a new game or restore a saved game (leader only).

        Args:
            pseudo (str): Username of the player requesting the mode change (must be party leader).
            launch_mode (LaunchMode | str): Target mode (`"newGame"` or `"load"`).
            save_id (str | None): Optional save identifier when `launch_mode` is `LOAD`.
            save_data (dict[str, Any] | None): Serialized save payload required when `launch_mode` is `LOAD`.

        Returns:
            Party: The updated `Party`.

        Raises:
            ValueError: If the player has no party, is not the leader, passes an invalid mode,
                or provides missing/unauthorized save data.
        """
        party = self.get_party_by_player(pseudo)
        if not party:
            raise ValueError("Aucune équipe active.")
        if pseudo != party.leader:
            raise ValueError("Seul le chef d'équipe peut choisir entre Nouvelle Partie et Charger.")

        try:
            mode = LaunchMode(launch_mode)
        except ValueError:
            raise ValueError(f"Mode invalide : {launch_mode}. Attendu : {[m.value for m in LaunchMode]}")

        party.launch_mode = mode
        party.in_setup = True
        if mode == LaunchMode.LOAD:
            if not save_data:
                raise ValueError("Les données de sauvegarde sont requises.")

            saved_pseudos = save_data.get("player_pseudos")
            if saved_pseudos and pseudo not in saved_pseudos:
                raise ValueError("Tu ne faisais pas partie de cette sauvegarde.")

            party.save_id = save_id
            party.save_data = save_data

            # Pré-remplit les classes affichées depuis la sauvegarde
            # (Joueur 2 actuel reprend automatiquement le slot 1 de la sauvegarde)
            loaded_players = save_data.get("players", [])
            for idx, member in enumerate(party.members):
                if idx < len(loaded_players):
                    party.selected_classes[member] = loaded_players[idx].get("name")
        else:
            party.save_id = None
            party.save_data = None

        await self.broadcast_party(party)
        return party

    async def select_class(self, pseudo: str, player_class: str) -> Party:
        """
        Update a party member's selected character class in `NEW_GAME` mode and broadcast to the party.

        Args:
            pseudo (str): Username of the player selecting their class.
            player_class (str): Name of a valid playable class from `available_classes()`.

        Returns:
            Party: The updated `Party`.

        Raises:
            ValueError: If the player has no party, the party is in `LOAD` mode, or the class is invalid.
        """
        party = self.get_party_by_player(pseudo)
        if not party:
            raise ValueError("Aucune équipe active.")
        if party.launch_mode != LaunchMode.NEW_GAME:
            raise ValueError("Impossible de changer de classe en mode chargement de sauvegarde.")

        valid_classes = self.available_classes()
        if player_class not in valid_classes:
            raise ValueError(f"Classe '{player_class}' inconnue. Disponibles : {valid_classes}")

        party.selected_classes[pseudo] = player_class
        await self.broadcast_party(party)
        return party

    async def set_difficulty(
        self,
        pseudo: str,
        difficulty: DifficultyMode | str,
        custom_map_data: dict[str, Any] | None = None,
    ) -> Party:
        """
        Set the game difficulty (or custom map JSON) in `NEW_GAME` mode and broadcast to the party.

        Args:
            pseudo (str): Username of the player updating the difficulty.
            difficulty (DifficultyMode | str): Difficulty level or `"PERSONALIZED"`.
            custom_map_data (dict[str, Any] | None): Custom grid data required when difficulty is `PERSONALIZED`.

        Returns:
            Party: The updated `Party`.

        Raises:
            ValueError: If the player has no party, the party is in `LOAD` mode, the difficulty is invalid,
                or `PERSONALIZED` is selected without `custom_map_data`.
        """
        party = self.get_party_by_player(pseudo)
        if not party:
            raise ValueError("Aucune équipe active.")
        if party.launch_mode != LaunchMode.NEW_GAME:
            raise ValueError("Impossible de changer la difficulté en mode chargement de sauvegarde.")

        try:
            diff_enum = DifficultyMode(difficulty)
        except ValueError:
            raise ValueError(f"Difficulté invalide : {difficulty}. Attendu : {[d.value for d in DifficultyMode]}")

        if diff_enum == DifficultyMode.PERSONALIZED and not custom_map_data:
            raise ValueError("La carte personnalisée est requise pour la difficulté 'Perso'.")

        party.difficulty = diff_enum
        party.custom_map_data = custom_map_data if diff_enum == DifficultyMode.PERSONALIZED else None
        await self.broadcast_party(party)
        return party

    # ---------------------------------------------------------
    # 4. OUTILS DE DIFFUSION
    # ---------------------------------------------------------
    async def broadcast_party(self, party: Party) -> None:
        """
        Send a `PARTY_UPDATED` event containing the serialized party state to every member.

        Args:
            party (Party): Target party whose members should receive the update.
        """
        payload: dict[str, Any] = {"type": "PARTY_UPDATED", "party": party.to_dict()}
        for member in party.members:
            await self.notify_player(member, payload)

    async def notify_player(self, pseudo: str, payload: dict[str, Any]) -> None:
        """

        Args:
            pseudo (str): Target player username.
            payload (dict[str, Any]): JSON-serializable message to send.
        """
        sid = self.online_players.get(pseudo)
        if sid and self._emit:
            await self._emit(sid, payload)