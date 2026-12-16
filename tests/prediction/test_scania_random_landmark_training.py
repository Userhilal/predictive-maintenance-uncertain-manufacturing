from collections import Counter

from src.prediction.scania.train_survival_random_landmark import _selection_key


def _selected_ordinal(seed, vehicle_id, number_of_readouts):
    return min(
        range(1, number_of_readouts + 1),
        key=lambda ordinal: _selection_key(seed, vehicle_id, ordinal),
    )


def test_selection_key_is_deterministic_and_seed_sensitive():
    first = _selection_key(20261217, "vehicle-001", 3)
    repeated = _selection_key(20261217, "vehicle-001", 3)
    different_seed = _selection_key(20261218, "vehicle-001", 3)

    assert first == repeated
    assert first != different_seed


def test_hash_minimum_selection_is_independent_of_input_order():
    seed = 20261217
    vehicle_id = "vehicle-123"
    ordinals = list(range(1, 51))

    forward = min(ordinals, key=lambda n: _selection_key(seed, vehicle_id, n))
    reverse = min(reversed(ordinals), key=lambda n: _selection_key(seed, vehicle_id, n))

    assert forward == reverse


def test_hash_minimum_selection_is_approximately_uniform_over_row_positions():
    seed = 20261217
    number_of_vehicles = 7000
    number_of_readouts = 7
    selected = Counter(
        _selected_ordinal(seed, f"anonymous-vehicle-{i}", number_of_readouts)
        for i in range(number_of_vehicles)
    )

    expected = number_of_vehicles / number_of_readouts
    # A broad deterministic bound; this is a hash-selection sanity check,
    # not a statistical claim about the SCANIA fleet.
    assert all(abs(selected[index] - expected) < 100 for index in range(1, 8))


def test_selected_ordinal_is_always_an_existing_one_based_readout():
    for vehicle_index in range(100):
        count = 1 + (vehicle_index % 19)
        selected = _selected_ordinal(
            20261217,
            f"anonymous-vehicle-{vehicle_index}",
            count,
        )
        assert 1 <= selected <= count
