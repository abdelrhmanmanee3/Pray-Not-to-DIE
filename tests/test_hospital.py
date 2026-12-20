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


def test_walking_is_the_context_switch_cost():
    from core import schedulers as S
    from core.engine import SWITCH, WaveSim, Walk
    from core.patient import Patient
    m = HospitalMap()
    d1, d12, d13 = m.walk_ticks(None, 1), m.walk_ticks(1, 2), m.walk_ticks(1, 3)
    assert (d1, d12) == (3, 1)                    # desk -> bed 1, then next bed in the same ward
    # FCFS: walk desk->1, treat 1 (2 ticks), walk 1->2, treat 2 (1 tick)
    sim = WaveSim([Patient(1, 0, 2, 3, 30), Patient(2, 0, 1, 3, 30)], 20, travel=m.walk_ticks)
    while not sim.over:
        sim.step(S.FCFS())
    r = sim.finish("FCFS")
    assert r.timeline[:d1 + 2 + d12 + 1] == [SWITCH] * d1 + [1, 1] + [SWITCH] * d12 + [2]
    assert r.walks == [Walk(0, d1, None, 1), Walk(d1 + 2, d1 + 2 + d12, 1, 2)]
    assert r.patients[0].start_time == d1                    # walking delays the first response


def test_preemption_walks_to_the_new_bed_and_keeps_progress():
    from core import schedulers as S
    from core.engine import WaveSim
    from core.patient import Patient
    m = HospitalMap()
    # SRTF: P1 (burst 6) is interrupted by P3 (burst 1, arrives later, next ward over)
    sim = WaveSim([Patient(1, 0, 6, 3, 30), Patient(3, 5, 1, 3, 30)], 40, travel=m.walk_ticks)
    while not sim.over:
        sim.step(S.SRTF())
    r = sim.finish("SRTF")
    p1, p3 = r.patients
    assert [w.to_id for w in r.walks] == [1, 3, 1]          # desk->1, 1->3 (preempt), 3->1 (resume)
    assert p1.treated == 6 and p1.finish_time is not None   # treated-so-far time was kept
    assert sim.preemptions == 1
