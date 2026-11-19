import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from fastapi import WebSocket
from ocd_lib.factory.PlayerFactory import PlayerFactory


class DifficultyMode(str, Enum):
    EASY = "EASY"
    MEDIUM = "MEDIUM"
    HARD = "HARD"
    PERSONALIZED = "PERSONALIZED"


class LaunchMode(str, Enum):
    """Modes de lancement d'une partie depuis le salon."""
    NEW_GAME = "newGame"
    LOAD = "load"


@dataclass
class PendingInvite:
    """Représente une invitation en attente entre le chef (sender) et l'invité (receiver)."""
    invite_id: str
    sender: str
    receiver: str


@dataclass
class Party:
    """Représente l'équipe et sa configuration collaborative avant le lancement."""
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
        """Vérifie si toutes les conditions sont réunies pour lancer la partie."""
        if self.launch_mode == LaunchMode.NEW_GAME:
            if self.difficulty == DifficultyMode.PERSONALIZED and not self.custom_map_data:
                return False
            return all(self.selected_classes.get(m) is not None for m in self.members)
        return self.save_data is not None

    def to_dict(self) -> dict[str, Any]:
        """Sérialise l'état de l'équipe pour synchronisation temps réel."""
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


class LobbyManager:
    """Gère les joueurs connectés au lobby, les invitations et les équipes (Party)."""

    def __init__(self) -> None:
        self.online_players: dict[str, WebSocket] = {}
        self.pending_invites: dict[str, PendingInvite] = {}
        self.parties: dict[str, Party] = {}
        self.player_party: dict[str, str] = {}

    @staticmethod
    def available_classes() -> list[str]:
        """Récupère dynamiquement les classes jouables exposées par ocd_lib."""
        return [
            cls_name for cls_name in PlayerFactory.available_types()
            if cls_name != "PlayerBase"
        ]

    # ---------------------------------------------------------
    # 1. CONNEXION & PRÉSENCE
    # ---------------------------------------------------------
    async def connect(self, pseudo: str, websocket: WebSocket) -> Party:
        await websocket.accept()
        self.online_players[pseudo] = websocket
        return self._ensure_solo_party(pseudo)

    def _ensure_solo_party(self, pseudo: str) -> Party:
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

    def search_online(self, text: str, exclude: str | None = None) -> list[str]:
        return [
            p for p in self.online_players
            if text.lower() in p.lower() and p != exclude
        ]

    def get_party(self, party_id: str) -> Party | None:
        return self.parties.get(party_id)

    def get_party_by_player(self, pseudo: str) -> Party | None:
        party_id = self.player_party.get(pseudo)
        return self.parties.get(party_id) if party_id else None

    # ---------------------------------------------------------
    # 2. INVITATIONS COOP (JOUEUR 1 -> JOUEUR 2)
    # ---------------------------------------------------------
    async def send_invite(self, sender: str, receiver: str) -> PendingInvite:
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

        await receiver_ws.send_json({
            "type": "PARTY_INVITE",
            "invite_id": invite_id,
            "from": sender,
        })
        return invite

    async def accept_invite(self, invite_id: str, receiver: str) -> Party:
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
        payload: dict[str, Any] = {"type": "PARTY_UPDATED", "party": party.to_dict()}
        for member in party.members:
            await self.notify_player(member, payload)

    async def notify_player(self, pseudo: str, payload: dict[str, Any]) -> None:
        ws = self.online_players.get(pseudo)
        if ws:
            await ws.send_json(payload)