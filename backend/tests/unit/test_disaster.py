"""Test klasifikasi level & tsunami."""

from __future__ import annotations

from app.config.constants import LevelBencana
from app.domain.disaster.classifier import ClassifyInput, classify_disaster
from app.domain.disaster.tsunami import assess_tsunami


def test_level_biasa():
    r = classify_disaster(ClassifyInput(4.5, 100, -6.2, 106.8))
    assert r.level == LevelBencana.BIASA


def test_level_waspada():
    r = classify_disaster(ClassifyInput(5.5, 30, -6.2, 106.8))
    assert r.level == LevelBencana.WASPADA


def test_level_besar():
    r = classify_disaster(ClassifyInput(6.5, 20, -6.2, 106.8))
    assert r.level == LevelBencana.BESAR


def test_level_darurat_magnitudo():
    r = classify_disaster(ClassifyInput(7.2, 20, -6.2, 106.8))
    assert r.level == LevelBencana.DARURAT


def test_level_darurat_bmkg_tsunami():
    r = classify_disaster(
        ClassifyInput(6.0, 20, -6.2, 106.8, potensi_tsunami="Berpotensi tsunami")
    )
    assert r.level == LevelBencana.DARURAT
    assert r.potensi_tsunami is True


def test_felt_report_escalates_to_waspada():
    r = classify_disaster(ClassifyInput(4.2, 10, -6.2, 106.8, dirasakan="III Jakarta"))
    assert r.level == LevelBencana.WASPADA


def test_deep_big_mag_is_waspada():
    r = classify_disaster(ClassifyInput(6.5, 300, -6.2, 106.8))
    assert r.level == LevelBencana.WASPADA


def test_tsunami_bmkg_official():
    a = assess_tsunami(6.0, 20, -6.2, 106.8, "Berpotensi tsunami")
    assert a.berpotensi and a.resmi and not a.estimasi


def test_tsunami_estimasi_system():
    a = assess_tsunami(6.8, 20, -9.0, 115.0, None)
    assert a.estimasi is True
    assert a.label is not None and "bukan peringatan resmi" in a.label
