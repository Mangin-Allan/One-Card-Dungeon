"""Game state snapshot builder and differential (delta) network serializer."""

import copy
from typing import Any

from ocd_lib.actions.interfaces.IReversibleAction import IReversibleAction
from ocd_lib.managers.GameManager import GameManager


class StateSerializer:
    """
    Serializes the `ocd_lib` `GameManager` state into JSON payloads and computes
    incremental deltas between turns so only modified fields are sent over WebSocket.

    Each monster keeps the key of its place in the map at the start of the level: a dead monster
    removed from the list doesn't give its key to the next one, so the client removes the right one.

    Attributes:
        _last_snapshot (dict[str, Any] | None): Deep copy of the last serialized snapshot
            used as baseline for delta computation.
        _keyed_map (Any): The map whose monsters are in `_monster_keys`.
        _monster_keys (list[tuple[Any, str]]): Each monster of the map with its key.
    """

    def __init__(self) -> None:
        """Initialize the serializer with no previous baseline snapshot."""
        self._last_snapshot: dict[str, Any] | None = None
        self._keyed_map: Any = None
        self._monster_keys: list[tuple[Any, str]] = []

    def _keyed_monsters(self, current_map: Any) -> list[tuple[str, Any]]:
        """
        The monsters of the map with their key: their index when the map was first seen.

        Args:
            current_map (Any): The current map of the game.

        Returns:
            list[tuple[str, Any]]: The key and the monster, for each monster still on the map.
        """
        if current_map is not self._keyed_map:
            self._keyed_map = current_map
            self._monster_keys = [(monster, str(idx)) for idx, monster in enumerate(current_map.monsters)]
        keyed: list[tuple[str, Any]] = []
        for monster in current_map.monsters:
            key = next((k for m, k in self._monster_keys if m is monster), None)
            if key is None:  # a monster added to the map: a new key
                key = str(len(self._monster_keys))
                self._monster_keys.append((monster, key))
            keyed.append((key, monster))
        return keyed

    def build_full_snapshot(self, gm: GameManager, room: Any = None) -> dict[str, Any]:
        """
        Build a complete serializable dictionary of the current game and room turn state,
        updating `_last_snapshot` as the new baseline.

        Args:
            gm (GameManager): Authoritative domain game manager.
            room (Any): Optional `GameRoom` providing multiplayer turn trackers
                (`active_player_index`, `rolled_players`, `assigned_players`).

        Returns:
            dict[str, Any]: Complete state dictionary including phase, level, turn trackers,
                players, and monsters.
        """
        board = gm.board
        current_map = board.current_map

        raw_rolled: set[int] = getattr(room, "rolled_players", set())
        raw_assigned: set[int] = getattr(room, "assigned_players", set())
        raw_rewarded: set[int] = getattr(room, "rewarded_players", set())

        snapshot: dict[str, Any] = {
            "current_state": type(gm.state).__name__,
            "turn_number": getattr(gm, "turn_number", 1),
            "past_actions":{
                str(idx):{
                    "reversible": isinstance(action, IReversibleAction),
                    **({"player": action.player} if isinstance(action, IReversibleAction) else {})
                }
                for idx, action in enumerate(gm.state.past_actions)
            },
            "level": getattr(board, "current_map_index", 0),
            "round": getattr(room, "round", 0),
            "active_player_index": getattr(room, "active_player_index", 0),
            "rolled_players": sorted(raw_rolled),
            "assigned_players": sorted(raw_assigned),
            "rewarded_players": sorted(raw_rewarded),
            "players": {
                str(idx): {
                    "index": idx,
                    "name": getattr(p, "name", type(p).__name__),
                    "hp": p.hp,
                    "max_hp": getattr(p, "max_hp", p.hp),
                    "posx": getattr(p, "posx", 0),
                    "posy": getattr(p, "posy", 0),
                    "dices": list(getattr(p, "dices", [])),
                    "move": getattr(p, "move", 0),
                    "attack": getattr(p, "attack", 0),
                    "defense": getattr(p, "defense", 0),
                    "range": getattr(p, "range", 0),
                    "move_total": getattr(p, "move_total", 0),
                    "attack_total": getattr(p, "attack_total", 0),
                    "defense_total": getattr(p, "defense_total", 0),
                    "range_total": getattr(p, "range_total", getattr(p, "range", 0)),
                    "skill_available": getattr(p, "skill_available", False),
                }
                for idx, p in enumerate(current_map.players)
            } if current_map else {},
            "monsters": {
                key: {
                    "name": getattr(m, "name", type(m).__name__),
                    "hp": m.hp,
                    "defense": getattr(m, "defense", 0),
                    "posx": getattr(m, "posx", 0),
                    "posy": getattr(m, "posy", 0),
                }
                for key, m in self._keyed_monsters(current_map)
            } if current_map else {},
        }

        self._last_snapshot = copy.deepcopy(snapshot)
        return snapshot

    def compute_delta(self, gm: GameManager,room: Any = None) -> dict[str, Any]:
        """
        Compare the current game state against `_last_snapshot` and return a network payload.

        Returns a `FULL_STATE` message on the initial call or whenever the map `level` changes;
        otherwise returns a `STATE_DELTA` message containing only modified keys, players,
        and monsters.

        Args:
            gm (GameManager): Authoritative domain game manager.
            room (Any): Optional `GameRoom` providing multiplayer turn trackers.

        Returns:
            dict[str, Any]: Either `{"type": "FULL_STATE", "player_pseudos": ..., "state": ...}` or
                `{"type": "STATE_DELTA", "changes": ...}`.
        """
        previous = self._last_snapshot
        current = self.build_full_snapshot(gm, room)  # Met aussi à jour _last_snapshot

        if previous is None or current["level"] != previous["level"] or current["round"] != previous["round"]:
            return {
                "type": "FULL_STATE",
                "player_pseudos": list(getattr(room, "player_pseudos", [])),
                "state": current,
            }

        delta: dict[str, Any] = {}
        for key in (
            "current_state",
            "turn_number",
            "active_player_index",
            "rolled_players",
            "assigned_players",
            "rewarded_players",
        ):
            if current[key] != previous.get(key):
                delta[key] = current[key]

        # 1. Diff sur les joueurs (uniquement les joueurs et attributs modifiés)
        player_diffs: dict[str, Any] = {}
        for p_idx, p_data in current["players"].items():
            prev_p = previous["players"].get(p_idx, {})
            changed_fields = {
                k: v for k, v in p_data.items() if prev_p.get(k) != v
            }
            if changed_fields:
                player_diffs[p_idx] = changed_fields
        if player_diffs:
            delta["players"] = player_diffs

        # 2. Diff sur les monstres (par clé stable) (uniquement les monstres blessés, déplacés ou morts)
        monster_diffs: dict[str, Any] = {}
        for m_idx, m_data in current["monsters"].items():
            prev_m = previous["monsters"].get(m_idx, {})
            changed_fields = {
                k: v for k, v in m_data.items() if prev_m.get(k) != v
            }
            if changed_fields:
                monster_diffs[m_idx] = changed_fields

        # Les monstres morts retirés de la liste, par leur clé
        removed_monsters = [
            m_idx for m_idx in previous["monsters"] if m_idx not in current["monsters"]
        ]
        if removed_monsters:
            delta["removed_monsters"] = removed_monsters
        if monster_diffs:
            delta["monsters"] = monster_diffs

        # Diff sur les actions passées
        prev_past_actions = previous["past_actions"]
        curr_past_actions = current["past_actions"]
        changed_actions = {
            idx: action
            for idx, action in curr_past_actions.items()
            if prev_past_actions.get(idx) != action
        }
        
        removed_action = [
            m_idx for m_idx in prev_past_actions if m_idx not in curr_past_actions
        ]

        if removed_action:
            delta["removed_action"] = removed_action
        if changed_actions:
            delta["past_actions"] = changed_actions


        return {
            "type": "STATE_DELTA",
            "changes": delta,
        }