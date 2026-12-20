import config
from core.hospital import HospitalMap


def test_layout_graph_is_valid_and_connected():
    m = HospitalMap()
    L = config.LAYOUT["map"]
    assert m.all_connected()
    assert sorted(L["beds"]) == list(range(1, 9))
    for bed in L["beds"].values():
        assert bed["node"] in m.points
    for key in ("spawn", "exit", "desk"):
        assert L[key] in m.points
    w, h = L["image_size"]
    assert all(0 <= x <= w and 0 <= y <= h for x, y in m.points.values())


def test_paths_go_through_the_doorways():
    m = HospitalMap()
    assert m.shortest_path("desk", "bed1") == ["desk", "office_hall", "c_office", "c_mid", "c_br",
                                               "br_door", "br_mid", "bed1"]
    assert "tr_door" in m.shortest_path("bed1", "bed6")
    assert m.shortest_path("bed1", "bed2") == ["bed1", "br_mid", "bed2"]
    assert abs(m.path_length("bed1", "bed2") - (m.distance("bed1", "br_mid") + m.distance("br_mid", "bed2"))) < 1e-9
