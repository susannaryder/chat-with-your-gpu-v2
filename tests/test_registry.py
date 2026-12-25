"""Focused tests for telemetry registry state and concurrent-read snapshots."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Event
from unittest.mock import patch

from gpu_chat.config import AppConfig
from gpu_chat.hardware.models import (
    GpuVendor,
    GpuSessionState,
    StaticGpuSpec,
    TelemetrySnapshot,
    build_fallback_snapshot,
)
from gpu_chat.hardware.registry import TelemetryRegistry


class _SequenceProvider:
    def __init__(self, snapshots: list[TelemetrySnapshot]) -> None:
        self._snapshots = iter(snapshots)

    def get_snapshot(self, spec: StaticGpuSpec) -> TelemetrySnapshot:
        return next(self._snapshots)


def _spec() -> StaticGpuSpec:
    return StaticGpuSpec(
        index=0,
        device_id="GPU-0",
        name="Test GPU",
        vendor=GpuVendor.NVIDIA,
        vram_total_mb=8192,
    )


def test_fallback_snapshot_preserves_captured_timestamp() -> None:
    captured_at = datetime(2026, 12, 25, tzinfo=timezone.utc)

    snapshot = build_fallback_snapshot(_spec(), timestamp=captured_at)

    assert snapshot.timestamp is captured_at


def test_state_serialization_keeps_known_spec_fields(tmp_path) -> None:
    state_path = tmp_path / "state.json"
    registry = TelemetryRegistry(config=AppConfig(state_path=state_path))
    registry.register_model("gpu-test", _spec(), persist=False)

    registry.save_state()

    saved_spec = json.loads(state_path.read_text(encoding="utf-8"))["models"]["gpu-test"]["spec"]
    assert set(saved_spec) == {
        "index",
        "device_id",
        "name",
        "vendor",
        "vram_total_mb",
        "tdp_watts",
        "core_clock_max_mhz",
        "mem_clock_max_mhz",
        "is_integrated",
        "edition_name",
        "base_chip_name",
        "hardware_id",
        "resolved_via",
    }


def test_sensory_inputs_are_a_stable_poll_snapshot(tmp_path) -> None:
    start = datetime(2026, 12, 25, tzinfo=timezone.utc)
    provider = _SequenceProvider(
        [
            TelemetrySnapshot(gpu_index=0, timestamp=start, temp_c=50.0),
            TelemetrySnapshot(
                gpu_index=0,
                timestamp=start + timedelta(seconds=5),
                temp_c=60.0,
            ),
        ]
    )
    registry = TelemetryRegistry(
        config=AppConfig(state_path=tmp_path / "state.json"),
        nvidia_provider=provider,
    )
    registry.register_model("gpu-test", _spec(), persist=False)

    registry.poll_once()
    first_read = registry.get_sensory_inputs()["gpu-test"]
    registry.poll_once()
    second_read = registry.get_sensory_inputs()["gpu-test"]

    first_session, first_snapshot, first_delta = first_read
    second_session, second_snapshot, second_delta = second_read
    assert len(first_session.recent_snapshots) == 1
    assert first_snapshot.temp_c == 50.0
    assert first_delta.temp_delta_c == 0.0
    assert len(second_session.recent_snapshots) == 2
    assert second_snapshot.temp_c == 60.0
    assert second_delta.temp_delta_c == 10.0


def test_sensory_read_waits_for_poll_state_update(tmp_path) -> None:
    start = datetime(2026, 12, 25, tzinfo=timezone.utc)
    provider = _SequenceProvider(
        [
            TelemetrySnapshot(gpu_index=0, timestamp=start, temp_c=50.0),
            TelemetrySnapshot(
                gpu_index=0,
                timestamp=start + timedelta(seconds=5),
                temp_c=60.0,
            ),
        ]
    )
    registry = TelemetryRegistry(
        config=AppConfig(state_path=tmp_path / "state.json"),
        nvidia_provider=provider,
    )
    registry.register_model("gpu-test", _spec(), persist=False)
    registry.poll_once()

    update_started = Event()
    allow_update = Event()
    read_started = Event()
    original_record_snapshot = GpuSessionState.record_snapshot

    def pause_during_update(session: GpuSessionState, snapshot: TelemetrySnapshot) -> None:
        update_started.set()
        if not allow_update.wait(timeout=2):
            raise TimeoutError("Timed out waiting to finish the simulated poll update")
        original_record_snapshot(session, snapshot)

    def read_sensory_inputs():
        read_started.set()
        return registry.get_sensory_inputs()["gpu-test"]

    with ThreadPoolExecutor(max_workers=2) as executor:
        with patch.object(GpuSessionState, "record_snapshot", pause_during_update):
            poll = executor.submit(registry.poll_once)
            assert update_started.wait(timeout=2)
            read = executor.submit(read_sensory_inputs)
            assert read_started.wait(timeout=2)
            assert not read.done()
            allow_update.set()
            poll.result(timeout=2)
            session, snapshot, _ = read.result(timeout=2)

    assert snapshot.temp_c == 60.0
    assert session.recent_snapshots[-1].temp_c == snapshot.temp_c
