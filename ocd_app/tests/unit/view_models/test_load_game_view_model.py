from pathlib import Path
from unittest.mock import Mock

import pytest
from ocd_app.services.Config import Config
from ocd_app.view_models.LoadGameViewModel import (
    LoadGameAction,
    LoadGameViewModel,
)
from ocd_app.views.TemporaryView import TemporaryView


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


def test_load_party_navigates_to_temporary_view(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    view_model = make_view_model(monkeypatch, tmp_path)
    save = tmp_path / "save.json"
    save.touch()

    action = view_model.load_party(save)

    view_model.navigation_manager.goto.assert_called_once_with(TemporaryView)
    assert action is LoadGameAction.NONE


def test_back_returns_back_action(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    view_model = make_view_model(monkeypatch, tmp_path)

    assert view_model.back() is LoadGameAction.BACK
