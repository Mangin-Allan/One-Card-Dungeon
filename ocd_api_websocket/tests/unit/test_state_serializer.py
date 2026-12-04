from types import SimpleNamespace
from typing import Any

from ocd_api_websocket.realtime.StateSerializer import StateSerializer
from ocd_lib.actions.MoveAction import MoveAction


class DummyState:
    def __init__(self) -> None:
        self.past_actions: list[Any] = []


class NextState:
    def __init__(self) -> None:
        self.past_actions: list[Any] = []


def _make_gm(
    state: Any = None,
    level: int = 0,
    players: list[Any] | None = None,
    monsters: list[Any] | None = None,
    has_map: bool = True,
) -> Any:
    current_map = (
        SimpleNamespace(
            players=players if players is not None else [],
            monsters=monsters if monsters is not None else [],
        )
        if has_map
        else None
    )
    board = SimpleNamespace(current_map=current_map, current_map_index=level, turn_number=1)
    return SimpleNamespace(state=state or DummyState(), board=board)


class TestStateSerializer:
    def test_build_full_snapshot_nominal(self) -> None:
        p0 = SimpleNamespace(
            name="Warrior",
            hp=10,
            max_hp=12,
            posx=1,
            posy=2,
            dices=(3, 4, 5),
            move=2,
            attack=3,
            defense=1,
            range=1,
            move_total=5,
            attack_total=7,
            defense_total=6,
        )
        m0 = SimpleNamespace(name="Goblin", hp=6, defense=2, posx=4, posy=5)
        gm = _make_gm(level=1, players=[p0], monsters=[m0])
        gm.state.past_actions = [MoveAction(0, 2, 2), object()]
        room = SimpleNamespace(active_player_index=1, rolled_players={1, 0}, assigned_players={0})

        serializer = StateSerializer()
        snap = serializer.build_full_snapshot(gm, room)

        assert snap["current_state"] == "DummyState"
        assert snap["past_actions"] == {
            "0": {"reversible": True, "player": 0},
            "1": {"reversible": False},
        }
        assert snap["level"] == 1
        assert snap["turn_number"] == 1
        assert snap["active_player_index"] == 1
        assert snap["rolled_players"] == [0, 1]
        assert snap["assigned_players"] == [0]
        assert snap["players"]["0"]["hp"] == 10
        assert snap["players"]["0"]["dices"] == [3, 4, 5]
        assert snap["monsters"]["0"]["name"] == "Goblin"

    def test_build_full_snapshot_without_map(self) -> None:
        gm = _make_gm(has_map=False)
        snap = StateSerializer().build_full_snapshot(gm)

        assert snap["players"] == {}
        assert snap["monsters"] == {}

    def test_compute_delta_first_call_returns_full_state(self) -> None:
        gm = _make_gm(level=0)
        serializer = StateSerializer()
        room = SimpleNamespace(player_pseudos=["Alice", "Bob"])

        res = serializer.compute_delta(gm, room)

        assert res["type"] == "FULL_STATE"
        assert res["player_pseudos"] == ["Alice", "Bob"]
        assert res["state"]["level"] == 0

    def test_compute_delta_level_change_returns_full_state(self) -> None:
        gm = _make_gm(level=0)
        serializer = StateSerializer()
        room = SimpleNamespace(player_pseudos=["Alice", "Bob"])
        serializer.compute_delta(gm, room)

        gm.board.current_map_index = 1
        res = serializer.compute_delta(gm, room)

        assert res["type"] == "FULL_STATE"
        assert res["player_pseudos"] == ["Alice", "Bob"]
        assert res["state"]["level"] == 1

    def test_compute_delta_returns_only_changed_fields(self) -> None:
        p0 = SimpleNamespace(hp=10, posx=1, posy=1, dices=[1, 2, 3])
        m0 = SimpleNamespace(hp=8, defense=2, posx=3, posy=3)
        m1 = SimpleNamespace(hp=5, defense=1, posx=4, posy=4)
        gm = _make_gm(players=[p0], monsters=[m0, m1])
        room = SimpleNamespace(active_player_index=0, rolled_players=set[int](), assigned_players=set[int]())

        serializer = StateSerializer()
        serializer.compute_delta(gm, room)

        # Mutations
        gm.state = NextState()
        gm.board.turn_number = 2
        room.active_player_index = 1
        room.rolled_players = {0}
        p0.posx = 2
        m0.hp = 4
        gm.board.current_map.monsters = [m0]  # m1 retiré

        res = serializer.compute_delta(gm, room)

        assert res["type"] == "STATE_DELTA"
        changes = res["changes"]
        assert changes["current_state"] == "NextState"
        assert changes["turn_number"] == 2
        assert changes["active_player_index"] == 1
        assert changes["rolled_players"] == [0]
        assert changes["players"] == {"0": {"posx": 2}}
        assert changes["monsters"] == {"0": {"hp": 4}}
        assert changes["removed_monsters"] == ["1"]

    def test_compute_delta_includes_added_and_removed_actions(self) -> None:
        action = MoveAction(0, 1, 1)
        gm = _make_gm()
        gm.state.past_actions = [action]
        serializer = StateSerializer()
        serializer.compute_delta(gm)

        gm.state.past_actions.append(object())
        added = serializer.compute_delta(gm)
        assert added["changes"]["past_actions"] == {"1": {"reversible": False}}

        gm.state.past_actions.clear()
        removed = serializer.compute_delta(gm)
        assert removed["changes"]["removed_action"] == ["0", "1"]

    def test_compute_delta_reports_replacement_at_an_existing_action_index(self) -> None:
        gm = _make_gm()
        gm.state.past_actions = [MoveAction(0, 1, 1)]
        serializer = StateSerializer()
        serializer.compute_delta(gm)

        gm.state.past_actions[0] = MoveAction(1, 2, 2)
        res = serializer.compute_delta(gm)

        assert res["changes"]["past_actions"] == {
            "0": {"reversible": True, "player": 1}
        }

    def test_compute_delta_no_changes_returns_empty_changes(self) -> None:
        gm = _make_gm()
        serializer = StateSerializer()
        serializer.compute_delta(gm)

        res = serializer.compute_delta(gm)
        assert res == {"type": "STATE_DELTA", "changes": {}}