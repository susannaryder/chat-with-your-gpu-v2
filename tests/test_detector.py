"""Unit tests for `gpu_chat.hardware.detector`."""

from __future__ import annotations

from unittest.mock import patch

from gpu_chat.hardware import detector


def test_detect_gpus_filters_integrated_by_default() -> None:
    records = [
        {
            "Index": 0,
            "Vendor": "NVIDIA",
            "WindowsName": "NVIDIA GeForce RTX 3070",
            "BaseChip": "NVIDIA GeForce RTX 3070",
            "DerivedEdition": "Asus RTX 3070 8 GB Noctua",
            "AdapterRamMb": 8192,
        },
        {
            "Index": 1,
            "Vendor": "AMD",
            "WindowsName": "AMD Radeon(TM) Graphics",
            "BaseChip": "AMD Radeon(TM) Graphics",
            "DerivedEdition": "AMD Radeon(TM) Graphics",
            "AdapterRamMb": 512,
        },
    ]

    with patch.object(detector, "_detect_raw_gpus", return_value=records):
        filtered = detector.detect_gpus(include_integrated=False, skip_network=True)
        all_gpus = detector.detect_gpus(include_integrated=True, skip_network=True)

    assert [g.index for g in filtered] == [0]
    assert [g.index for g in all_gpus] == [0, 1]


def test_detect_gpus_returns_empty_list_when_no_hardware_found() -> None:
    with patch.object(detector, "_detect_raw_gpus", return_value=[], create=True):
        assert detector.detect_gpus(include_integrated=True, skip_network=True) == []