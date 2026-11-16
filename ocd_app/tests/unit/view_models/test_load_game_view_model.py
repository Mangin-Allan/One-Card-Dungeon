from pathlib import Path
from unittest.mock import Mock

import ocd_app.view_models.LoadGameViewModel as load_game_module
import pytest
from ocd_app.services.Config import Config
from ocd_app.services.LibGameManagerService import LibGameManagerService
from ocd_app.view_models.LoadGameViewModel import (
    LoadGameAction,
    LoadGameViewModel,
)
from ocd_lib.factory.PlayerFactory import PlayerFactory


def make_view_model(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    visible_rows: int = 1,
) -> LoadGameViewModel:
    monkeypatch.setattr(Config, "SAVED_GAME_FOLDER", str(tmp_path))
    return LoadGameViewModel(Mock(), visible_rows=visible_rows)


def test_initial_state_contains_json_saves_newest_first(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    older = tmp_path / "older.json"
    newer = tmp_path / "newer.JSON"
    ignored = tmp_path / "notes.txt"
    older.touch()
    newer.touch()
    ignored.touch()
    older_mtime = 1_000
    newer_mtime = 2_000
    older.touch()
    newer.touch()
    import os

    os.utime(older, (older_mtime, older_mtime))
    os.utime(newer, (newer_mtime, newer_mtime))

    view_model = make_view_model(monkeypatch, tmp_path, visible_rows=2)

    assert view_model.saved_files == [
        (newer, newer_mtime),
        (older, older_mtime),
    ]
    assert view_model.visible_rows == 2
    assert view_model.scroll_offset == 0
    assert view_model.hovered_row == -1


def test_missing_save_folder_starts_with_no_saves(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    save_folder = tmp_path / "missing"
    monkeypatch.setattr(Config, "SAVED_GAME_FOLDER", str(save_folder))

    view_model = LoadGameViewModel(Mock())

    assert view_model.saved_files == []
    assert view_model.max_scroll == 0


def test_visible_rows_and_scroll_are_clamped(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name in ("one.json", "two.json", "three.json"):
        (tmp_path / name).touch()
    view_model = make_view_model(monkeypatch, tmp_path, visible_rows=2)

    assert view_model.max_scroll == 1
    assert not view_model.move_scroll(-1)
    assert view_model.move_scroll(1)
    assert view_model.scroll_offset == 1
    assert view_model.hovered_row == -1
    assert not view_model.move_scroll(1)

    view_model.set_visible_rows(10)
    assert view_model.visible_rows == 10
    assert view_model.scroll_offset == 0
    view_model.set_visible_rows(0)
    assert view_model.visible_rows == 1


@pytest.mark.parametrize(
    ("ratio", "expected_offset"),
    [(0.0, 0), (0.5, 1), (1.0, 2), (-1.0, 0), (2.0, 2)],
)
def test_set_scroll_from_ratio_clamps_ratio(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    ratio: float,
    expected_offset: int,
) -> None:
    for name in ("one.json", "two.json", "three.json"):
        (tmp_path / name).touch()
    view_model = make_view_model(monkeypatch, tmp_path, visible_rows=1)

    changed = view_model.set_scroll_from_ratio(ratio)

    assert changed is (expected_offset != 0)
    assert view_model.scroll_offset == expected_offset


def test_update_hover_accepts_only_visible_rows(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for name in ("one.json", "two.json", "three.json"):
        (tmp_path / name).touch()
    view_model = make_view_model(monkeypatch, tmp_path, visible_rows=2)

    assert view_model.update_hover(1)
    assert view_model.hovered_row == 1
    assert not view_model.update_hover(1)
    assert view_model.update_hover(2)
    assert view_model.hovered_row == -1

    view_model.move_scroll(1)
    assert view_model.update_hover(0)
    assert view_model.hovered_row == 0


def test_save_at_row_returns_save_from_current_page(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    saves = [tmp_path / name for name in ("one.json", "two.json", "three.json")]
    for save in saves:
        save.touch()
    view_model = make_view_model(monkeypatch, tmp_path, visible_rows=2)
    view_model.move_scroll(1)

    assert view_model.save_at_row(0) == view_model.saved_files[1][0]
    assert view_model.save_at_row(1) == view_model.saved_files[2][0]
    assert view_model.save_at_row(-1) is None
    assert view_model.save_at_row(2) is None


GRID_PATH = Path(__file__).resolve().parents[4] / "ocd_lib" / "tests" / "unit" / "loader" / "grid.json"


def test_load_party_opens_the_saved_game(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    view_model = make_view_model(monkeypatch, tmp_path)
    save = tmp_path / "game_3f9a1c2e.json"
    LibGameManagerService.new_game(str(GRID_PATH), [PlayerFactory.create_default("PlayerBase")], "game_3f9a1c2e").save(save)
    game_view = Mock()
    monkeypatch.setattr(load_game_module, "GameView", game_view)

    action = view_model.load_party(save)
    open_game = view_model.navigation_manager.goto.call_args.args[0]
    open_game("screen", "manager")

    assert action is LoadGameAction.NONE
    screen, manager, game_manager = game_view.call_args.args
    assert (screen, manager) == ("screen", "manager")
    assert game_manager.board().players[0].name == "PlayerBase"
    assert game_manager.game_id() == "game_3f9a1c2e"


def test_load_party_stays_on_the_screen_when_the_save_is_unreadable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    view_model = make_view_model(monkeypatch, tmp_path)
    save = tmp_path / "save.json"
    save.touch()

    action = view_model.load_party(save)

    view_model.navigation_manager.goto.assert_not_called()
    assert action is LoadGameAction.INVALID_SAVE


def test_back_returns_back_action(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    view_model = make_view_model(monkeypatch, tmp_path)

    assert view_model.back() is LoadGameAction.BACK


def make_saves(folder: Path, count: int) -> list[Path]:
    """Create count save files, the first one being the newest."""
    import os

    saves = [folder / f"game_{index}.json" for index in range(count)]
    for index, save in enumerate(saves):
        save.touch()
        os.utime(save, (10_000 - index, 10_000 - index))
    return saves


def test_asking_to_delete_a_save_deletes_nothing_yet(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (save,) = make_saves(tmp_path, 1)
    view_model = make_view_model(monkeypatch, tmp_path)

    view_model.ask_delete(save)

    assert view_model.pending_delete == save
    assert save.exists()


def test_cancelling_the_deletion_keeps_the_save(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (save,) = make_saves(tmp_path, 1)
    view_model = make_view_model(monkeypatch, tmp_path)
    view_model.ask_delete(save)

    view_model.cancel_delete()

    assert view_model.pending_delete is None
    assert save.exists()
    assert [path for path, _ in view_model.saved_files] == [save]


def test_confirming_the_deletion_removes_the_save_file_and_its_row(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    first, second = make_saves(tmp_path, 2)
    view_model = make_view_model(monkeypatch, tmp_path)
    view_model.ask_delete(first)

    view_model.confirm_delete()

    assert view_model.pending_delete is None
    assert not first.exists()
    assert [path for path, _ in view_model.saved_files] == [second]


def test_deleting_the_last_save_of_the_list_scrolls_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    saves = make_saves(tmp_path, 5)
    view_model = make_view_model(monkeypatch, tmp_path, visible_rows=4)
    view_model.move_scroll(1)
    view_model.ask_delete(saves[-1])

    view_model.confirm_delete()

    assert view_model.scroll_offset == 0


def test_a_save_already_gone_is_still_removed_from_the_list(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (save,) = make_saves(tmp_path, 1)
    view_model = make_view_model(monkeypatch, tmp_path)
    save.unlink()
    view_model.ask_delete(save)

    view_model.confirm_delete()

    assert view_model.saved_files == []
