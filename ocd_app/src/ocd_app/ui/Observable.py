"""Values that tell their subscribers when they change: the link between the view models and the nodes.

A view model exposes ``Observable`` fields; a node subscribes to the ones it shows (``Node.bind``)
and redraws itself when they change. Nothing is polled: an unchanged value costs nothing.

They have no lock, and setting one runs its subscribers at once (they change nodes and mark areas to
redraw): the ones a screen shows are set on the game loop thread only. Another thread leaves its
work to ``MainThreadExecutor`` (or ``Tasks``), which runs it on that thread.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import Any, Generic, TypeVar, final

T = TypeVar("T")
S = TypeVar("S")


@final
class Subscription:
    """
    The link between a value and one of its subscribers, to cut when the subscriber goes away.

    Methods:
        cancel(self) -> None:
            Stop the notifications (can be called several times).
    """

    __slots__ = ("_cancel",)

    def __init__(self, cancel: Callable[[], None]) -> None:
        self._cancel: Callable[[], None] | None = cancel

    def cancel(self) -> None:
        """Stop the notifications. Calling it again does nothing."""
        cancel, self._cancel = self._cancel, None
        if cancel is not None:
            cancel()


@final
class _Entry(Generic[T]):
    """A subscriber in the list, compared by identity: the same callback can be subscribed twice."""

    __slots__ = ("callback",)

    def __init__(self, callback: Callable[[T], None]) -> None:
        self.callback = callback


class Readable(ABC, Generic[T]):
    """
    A value that can be read and observed, but not set: what a node needs.

    Methods:
        value (property) -> T:
            The current value.
        subscribe(self, callback: Callable[[T], None]) -> Subscription:
            Call callback with each new value, until the subscription is cancelled.
        map(self, transform: Callable[[T], S]) -> Readable[S]:
            A value computed from this one, updated with it.
    """

    def __init__(self) -> None:
        self._entries: list[_Entry[T]] = []

    @property
    @abstractmethod
    def value(self) -> T:
        """The current value."""

    def subscribe(self, callback: Callable[[T], None]) -> Subscription:
        """
        Call callback with each new value (not with the current one), until the subscription is cancelled.

        Args:
            callback (Callable[[T], None]): Called with the new value after each change.

        Returns:
            Subscription: To cancel when the subscriber goes away.
        """
        if not self._entries:
            self._on_first_subscriber()
        entry = _Entry(callback)
        self._entries.append(entry)
        return Subscription(lambda: self._unsubscribe(entry))

    def map(self, transform: Callable[[T], S]) -> Readable[S]:
        """
        A value computed from this one, updated with it.

        Args:
            transform (Callable[[T], S]): Computes the new value from this one. It must be pure.

        Returns:
            Readable[S]: The computed value. It only follows this one while it has subscribers,
                so a forgotten mapped value does not keep anything alive.
        """
        return _Mapped(self, transform)

    @property
    def subscriber_count(self) -> int:
        """The number of subscribers (to check that the nodes cancel theirs)."""
        return len(self._entries)

    def _notify(self, value: T) -> None:
        # A copy: a subscriber may cancel its subscription (or another one) while being notified.
        for entry in tuple(self._entries):
            entry.callback(value)

    def _unsubscribe(self, entry: _Entry[T]) -> None:
        self._entries.remove(entry)
        if not self._entries:
            self._on_last_unsubscribed()

    def _on_first_subscriber(self) -> None:
        """Called when the first subscriber comes (nothing by default)."""

    def _on_last_unsubscribed(self) -> None:
        """Called when the last subscriber leaves (nothing by default)."""


@final
class Observable(Readable[T]):
    """
    A value of a view model that tells its subscribers when it changes.

    Setting the same value again (by ==) notifies nobody, so a view model can push its whole state
    after each action: only what really changed is redrawn.

    Attributes:
        value (T): The current value. Setting it notifies the subscribers if it changed.
    """

    def __init__(self, value: T) -> None:
        super().__init__()
        self._value = value

    @property
    def value(self) -> T:
        """The current value."""
        return self._value

    @value.setter
    def value(self, value: T) -> None:
        if value == self._value:
            return
        self._value = value
        self._notify(value)

    def __repr__(self) -> str:
        return f"Observable({self._value!r})"


@final
class _Mapped(Readable[T], Generic[S, T]):
    """A value computed from another one. It only subscribes to its source while it is observed."""

    def __init__(self, source: Readable[S], transform: Callable[[S], T]) -> None:
        super().__init__()
        self._source = source
        self._transform = transform
        self._upstream: Subscription | None = None
        self._cached: T | None = None

    @property
    def value(self) -> T:
        if self._upstream is None:
            return self._transform(self._source.value)
        return self._cached  # type: ignore[return-value]  # set with the upstream subscription

    def _on_first_subscriber(self) -> None:
        self._cached = self._transform(self._source.value)
        self._upstream = self._source.subscribe(self._on_source_changed)

    def _on_last_unsubscribed(self) -> None:
        if self._upstream is not None:
            self._upstream.cancel()
            self._upstream = None

    def _on_source_changed(self, source_value: S) -> None:
        value = self._transform(source_value)
        if value == self._cached:
            return
        self._cached = value
        self._notify(value)


@final
class _Computed(Readable[T]):
    """A value computed from several others. It only subscribes to them while it is observed."""

    def __init__(self, compute: Callable[[], T], sources: tuple[Readable[Any], ...]) -> None:
        super().__init__()
        self._compute = compute
        self._sources = sources
        self._upstream: list[Subscription] = []
        self._cached: T | None = None

    @property
    def value(self) -> T:
        if not self._upstream:
            return self._compute()
        return self._cached  # type: ignore[return-value]  # set with the upstream subscriptions

    def _on_first_subscriber(self) -> None:
        self._cached = self._compute()
        self._upstream = [source.subscribe(self._on_source_changed) for source in self._sources]

    def _on_last_unsubscribed(self) -> None:
        for subscription in self._upstream:
            subscription.cancel()
        self._upstream = []

    def _on_source_changed(self, _value: object) -> None:
        value = self._compute()
        if value == self._cached:
            return
        self._cached = value
        self._notify(value)


def computed(compute: Callable[[], T], *sources: Readable[Any]) -> Readable[T]:
    """
    A value computed from several others, updated when any of them changes.

    ``compute`` reads the ``.value`` of the sources itself, so it can mix them freely::

        can_delete = computed(
            lambda: self.selected.value is not None and not self.busy.value,
            self.selected, self.busy,
        )

    Args:
        compute (Callable[[], T]): Computes the value from the sources. It must be pure and only
            read the sources given (a value it reads without listing it is not followed).
        *sources (Readable[Any]): The values followed.

    Returns:
        Readable[T]: The computed value. Like ``map``, it only follows its sources while it has
            subscribers.
    """
    return _Computed(compute, sources)
