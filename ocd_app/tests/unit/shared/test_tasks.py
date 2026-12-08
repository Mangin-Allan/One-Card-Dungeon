"""The work done in the background and given back to the game loop."""

import threading
from collections.abc import Callable

import pytest
from ocd_app.shared.MainThreadExecutor import MainThreadExecutor
from ocd_app.shared.Tasks import Tasks
from ocd_app.ui.Observable import Observable


@pytest.fixture
def jobs(monkeypatch: pytest.MonkeyPatch) -> list[Callable[[], None]]:
    """The jobs started by the tasks, run when the test decides (the thread ends later)."""
    started: list[Callable[[], None]] = []
    monkeypatch.setattr(Tasks, "start_thread", staticmethod(started.append))
    return started


# --- MainThreadExecutor --------------------------------------------------------------------


def test_the_calls_left_by_another_thread_run_on_the_game_loop() -> None:
    ran_on: list[str] = []
    thread = threading.Thread(
        target=lambda: MainThreadExecutor.call_soon(lambda: ran_on.append(threading.current_thread().name))
    )
    thread.start()
    thread.join()
    assert ran_on == []  # nothing runs before the game loop asks

    assert MainThreadExecutor.run_pending() == 1
    assert ran_on == [threading.current_thread().name]


def test_the_calls_run_in_order_and_once() -> None:
    order: list[int] = []
    for index in range(3):
        MainThreadExecutor.call_soon(lambda index=index: order.append(index))

    MainThreadExecutor.run_pending()
    MainThreadExecutor.run_pending()

    assert order == [0, 1, 2]


def test_a_call_left_by_a_call_waits_for_the_next_frame() -> None:
    order: list[str] = []
    MainThreadExecutor.call_soon(lambda: MainThreadExecutor.call_soon(lambda: order.append("second")))

    assert MainThreadExecutor.run_pending() == 1
    assert order == []
    assert MainThreadExecutor.run_pending() == 1
    assert order == ["second"]


# --- Tasks.run -----------------------------------------------------------------------------


def test_the_result_of_a_job_is_given_on_the_game_loop(jobs: list[Callable[[], None]]) -> None:
    results: list[int] = []
    tasks = Tasks()

    tasks.run(lambda: 42, results.append)
    assert len(jobs) == 1 and results == []  # the job did not run yet

    jobs[0]()  # the thread ends
    assert results == []  # given back to the game loop, not applied by the thread
    MainThreadExecutor.run_pending()
    assert results == [42]


def test_a_real_thread_gives_its_result_back() -> None:
    done = threading.Event()
    results: list[str] = []

    Tasks().run(lambda: (done.set(), "answer")[1], results.append)
    assert done.wait(2)
    for _ in range(200):  # the thread may still be leaving its result
        if MainThreadExecutor.run_pending():
            break
        threading.Event().wait(0.01)

    assert results == ["answer"]


def test_the_error_of_a_job_goes_to_on_error(jobs: list[Callable[[], None]]) -> None:
    errors: list[Exception] = []

    def fail() -> int:
        raise OSError("unreachable")

    Tasks().run(fail, lambda _result: pytest.fail("no result"), errors.append)
    jobs[0]()
    MainThreadExecutor.run_pending()

    assert [str(error) for error in errors] == ["unreachable"]


def test_an_error_without_on_error_is_raised_on_the_game_loop(jobs: list[Callable[[], None]]) -> None:
    def fail() -> int:
        raise ValueError("bug")

    Tasks().run(fail, lambda _result: None)
    jobs[0]()

    with pytest.raises(ValueError, match="bug"):
        MainThreadExecutor.run_pending()


def test_a_cancelled_group_ignores_the_results_still_running(jobs: list[Callable[[], None]]) -> None:
    results: list[int] = []
    tasks = Tasks()
    tasks.run(lambda: 1, results.append)

    tasks.cancel()  # the screen goes away before the answer
    jobs[0]()
    MainThreadExecutor.run_pending()
    tasks.run(lambda: 2, results.append)

    assert results == []
    assert len(jobs) == 1  # nothing more is started


def test_a_result_cancelled_after_the_end_of_its_thread_is_ignored(jobs: list[Callable[[], None]]) -> None:
    results: list[int] = []
    tasks = Tasks()
    tasks.run(lambda: 1, results.append)
    jobs[0]()  # the answer is waiting for the game loop

    tasks.cancel()
    MainThreadExecutor.run_pending()

    assert results == []


# --- Tasks.watch and child -----------------------------------------------------------------


def test_a_watched_value_is_given_now_then_at_each_change_until_cancelled() -> None:
    value = Observable(1)
    seen: list[int] = []
    tasks = Tasks()

    tasks.watch(value, seen.append)
    value.value = 2
    tasks.cancel()
    value.value = 3

    assert seen == [1, 2]
    assert value.subscriber_count == 0


def test_a_child_group_is_cancelled_with_its_parent_or_alone() -> None:
    value = Observable(0)
    parent = Tasks()
    first, second = parent.child(), parent.child()
    first.watch(value, lambda _value: None)
    second.watch(value, lambda _value: None)

    first.cancel()
    assert value.subscriber_count == 1
    assert not parent.cancelled

    parent.cancel()
    assert second.cancelled
    assert value.subscriber_count == 0
    assert parent.child().cancelled  # too late: already cancelled


def test_a_value_can_be_watched_for_its_changes_only() -> None:
    value = Observable(1)
    seen: list[int] = []

    Tasks().watch(value, seen.append, now=False)
    value.value = 2

    assert seen == [2]


def test_a_later_call_runs_at_the_next_frame_unless_cancelled() -> None:
    ran: list[str] = []
    tasks, cancelled = Tasks(), Tasks()
    tasks.later(lambda: ran.append("kept"))
    cancelled.later(lambda: ran.append("cancelled"))
    assert ran == []

    cancelled.cancel()
    MainThreadExecutor.run_pending()

    assert ran == ["kept"]
