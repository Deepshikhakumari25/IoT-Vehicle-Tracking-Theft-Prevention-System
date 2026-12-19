from datetime import datetime

import pytest

from app.models.enums import IgnitionStatus, SecurityStatus
from app.simulation.engine import VehicleSimulator
from app.simulation.routes import get_route

FIXED_TIME = datetime(2025, 1, 1, 12, 0, 0)


def make_engine(**overrides) -> VehicleSimulator:
    defaults = dict(
        vehicle_id="VEH-TEST",
        route=get_route("sf-embarcadero"),
        speed_kmh=36.0,
        simulation_speed=1.0,
        tick_seconds=1.0,
        loop=True,
        run_id="fixed-run",
        clock=lambda: FIXED_TIME,
    )
    defaults.update(overrides)
    return VehicleSimulator(**defaults)


def _frame_tuple(frame) -> tuple:
    return (
        frame.latitude,
        frame.longitude,
        frame.speed_kmh,
        frame.heading,
        frame.gps_valid,
        frame.ignition_status,
        frame.security_status,
        frame.simulation_status,
        frame.network_connected,
        frame.message_id,
    )


def test_engine_is_deterministic() -> None:
    first, second = make_engine(), make_engine()
    for _ in range(25):
        assert _frame_tuple(first.step()) == _frame_tuple(second.step())


def test_position_advances_along_route() -> None:
    engine = make_engine(speed_kmh=36.0)
    start = engine.step()
    middle = engine.step()
    assert start.latitude != middle.latitude or start.longitude != middle.longitude
    # 36 km/h = 10 m/s, +/-8% variation, one second per tick.
    assert 9.0 <= middle.distance_travelled_m - start.distance_travelled_m <= 11.0
    assert -90 <= middle.latitude <= 90
    assert -180 <= middle.longitude <= 180
    assert middle.message_id != start.message_id


def test_route_loops_after_end() -> None:
    route = get_route("sf-embarcadero")
    engine = make_engine(start_distance_m=route.distance_km * 1000 - 2)
    frames = [engine.step() for _ in range(5)]
    assert all(-90 <= frame.latitude <= 90 for frame in frames)
    assert frames[-1].distance_travelled_m > route.distance_km * 1000


def test_gps_loss_freezes_position_until_restored() -> None:
    engine = make_engine()
    first = engine.step()
    engine.trigger_scenario("gps_loss")
    lost = engine.step()
    assert lost.gps_valid is False
    assert (lost.latitude, lost.longitude) == (first.latitude, first.longitude)
    engine.trigger_scenario("gps_restore")
    restored = engine.step()
    assert restored.gps_valid is True
    assert (restored.latitude, restored.longitude) != (first.latitude, first.longitude)


def test_gps_loss_timer_restores_automatically() -> None:
    engine = make_engine()
    engine.trigger_scenario("gps_loss", duration_ticks=2)
    assert engine.step().gps_valid is False
    assert engine.step().gps_valid is True


def test_network_disconnect_and_restore() -> None:
    engine = make_engine()
    engine.trigger_scenario("network_disconnect")
    assert engine.step().network_connected is False
    engine.trigger_scenario("network_restore")
    assert engine.step().network_connected is True


def test_theft_scenario_locks_and_starts_ignition() -> None:
    engine = make_engine()
    engine.trigger_scenario("theft")
    frame = engine.step()
    assert frame.security_status == SecurityStatus.LOCKED.value
    assert frame.ignition_status == IgnitionStatus.ON.value
    assert frame.simulation_status == "theft"


def test_stop_motion_scenario() -> None:
    engine = make_engine()
    engine.trigger_scenario("stop_motion")
    frame = engine.step()
    assert frame.speed_kmh == 0.0


def test_simulation_speed_multiplies_distance() -> None:
    slow, fast = make_engine(), make_engine(simulation_speed=3.0)
    slow_frame = slow.step()
    fast_frame = fast.step()
    assert fast_frame.distance_travelled_m == pytest.approx(
        slow_frame.distance_travelled_m * 3, abs=0.05
    )


def test_moving_vehicle_reports_ignition_on() -> None:
    engine = make_engine()
    assert engine.step().ignition_status == IgnitionStatus.ON.value
    engine.trigger_scenario("stop_motion")
    assert engine.step().ignition_status == IgnitionStatus.OFF.value


def test_unknown_scenario_raises() -> None:
    engine = make_engine()
    try:
        engine.trigger_scenario("not-a-scenario")
    except ValueError as exc:
        assert "Unknown scenario" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ValueError")
