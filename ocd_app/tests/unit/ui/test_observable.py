from ocd_app.ui.Observable import Observable


def test_subscribers_receive_each_new_value() -> None:
    value = Observable(1)
    received: list[int] = []
    value.subscribe(received.append)

    value.value = 2
    value.value = 3

    assert received == [2, 3]


def test_setting_the_same_value_notifies_nobody() -> None:
    value = Observable("a")
    received: list[str] = []
    value.subscribe(received.append)

    value.value = "a"

    assert received == []


def test_a_cancelled_subscription_receives_nothing() -> None:
    value = Observable(1)
    received: list[int] = []
    subscription = value.subscribe(received.append)

    subscription.cancel()
    subscription.cancel()  # twice: nothing happens
    value.value = 2

    assert received == []
    assert value.subscriber_count == 0


def test_a_subscriber_may_cancel_itself_while_notified() -> None:
    value = Observable(0)
    received: list[str] = []
    first = value.subscribe(lambda _: (received.append("first"), first.cancel()))
    value.subscribe(lambda _: received.append("second"))

    value.value = 1
    value.value = 2

    assert received == ["first", "second", "second"]


def test_a_mapped_value_follows_its_source_only_when_it_changes() -> None:
    source = Observable(1)
    parity = source.map(lambda number: number % 2 == 0)
    received: list[bool] = []
    parity.subscribe(received.append)

    source.value = 3  # still odd: nothing
    source.value = 4

    assert parity.value is True
    assert received == [True]


def test_a_mapped_value_only_holds_its_source_while_observed() -> None:
    source = Observable(1)
    doubled = source.map(lambda number: number * 2)
    assert source.subscriber_count == 0  # not observed: no subscription
    assert doubled.value == 2  # still readable

    subscription = doubled.subscribe(lambda _: None)
    assert source.subscriber_count == 1
    subscription.cancel()

    assert source.subscriber_count == 0


# --- computed ----------------------------------------------------------------------


def test_a_computed_value_follows_all_its_sources() -> None:
    from ocd_app.ui.Observable import computed

    first, second = Observable(1), Observable(10)
    total = computed(lambda: first.value + second.value, first, second)
    seen: list[int] = []
    total.subscribe(seen.append)

    first.value = 2
    second.value = 20

    assert seen == [12, 22]
    assert total.value == 22


def test_a_computed_value_tells_nothing_when_its_result_is_the_same() -> None:
    from ocd_app.ui.Observable import computed

    value = Observable(3)
    is_odd = computed(lambda: value.value % 2 == 1, value)
    seen: list[bool] = []
    is_odd.subscribe(seen.append)

    value.value = 5

    assert seen == []


def test_a_computed_value_only_follows_its_sources_while_it_is_observed() -> None:
    from ocd_app.ui.Observable import computed

    first, second = Observable(1), Observable(2)
    total = computed(lambda: first.value + second.value, first, second)
    assert total.value == 3  # read without subscribing: computed at once
    assert first.subscriber_count == second.subscriber_count == 0

    subscription = total.subscribe(lambda _value: None)
    assert first.subscriber_count == second.subscriber_count == 1

    subscription.cancel()
    assert first.subscriber_count == second.subscriber_count == 0
