from flow.regions.model import Region


def test_round_trip_and_bounds():
    r = Region("r1", "trade", 10, 20, 100, 50)
    assert Region.from_dict(r.to_dict()) == r
    assert (r.right, r.bottom) == (110, 70)
