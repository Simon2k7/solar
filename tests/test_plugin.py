from __future__ import annotations

from pv_hacs import run_plugin


def test_explicit_geometry_forecast_produces_power():
    config = {
        "site": {"latitude": 52.52, "longitude": 13.405, "timezone": "Europe/Berlin"},
        "system": {"dc_kwp": 10.0, "ac_kw": 8.0, "performance_ratio": 0.85, "losses": 0.04},
        "geometry": {"mode": "explicit", "azimuth": 180, "tilt": 35},
        "forecast": {
            "task": "forecast",
            "weather": [
                {"timestamp": "2026-06-21T10:00:00+02:00", "ghi": 650, "dni": 700, "dhi": 120, "temp_air_c": 22},
                {"timestamp": "2026-06-21T11:00:00+02:00", "ghi": 780, "dni": 820, "dhi": 130, "temp_air_c": 24},
                {"timestamp": "2026-06-21T12:00:00+02:00", "ghi": 820, "dni": 860, "dhi": 140, "temp_air_c": 25},
            ],
        },
    }
    result = run_plugin(config)
    assert result["summary"]["total_energy_kwh"] > 0
    assert result["summary"]["peak_ac_kw"] > 0
    assert result["parameters"]["azimuth_deg"]["source"] == "user_provided"
    assert result["forecast"]["daily_totals"][0]["energy_kwh"] > 0


def test_optimized_geometry_favors_southern_orientation_in_northern_hemisphere():
    config = {
        "site": {"latitude": 48.137, "longitude": 11.575, "timezone": "Europe/Berlin"},
        "system": {"dc_kwp": 5.0, "performance_ratio": 0.85},
        "geometry": {"mode": "optimized"},
        "forecast": {
            "task": "maximum_yield",
            "start": "2026-01-01T00:00:00+01:00",
            "end": "2026-12-31T23:00:00+01:00",
            "interval_minutes": 180,
        },
        "output": {"include_time_series": False},
    }
    result = run_plugin(config)
    azimuth = result["summary"]["effective_azimuth_deg"]
    tilt = result["summary"]["effective_tilt_deg"]
    assert azimuth in {165.0, 180.0, 195.0}
    assert 20.0 <= tilt <= 45.0
    assert result["summary"]["annual_specific_yield_kwh_per_kwp"] > 500


def test_inferred_geometry_from_weighted_roof_faces():
    config = {
        "site": {"latitude": 40.4168, "longitude": -3.7038, "timezone": "Europe/Madrid"},
        "system": {"dc_kwp": 6.0, "performance_ratio": 0.84},
        "geometry": {
            "mode": "inferred",
            "roof_faces": [
                {"azimuth": 170, "tilt": 30, "weight": 0.7},
                {"azimuth": 190, "tilt": 35, "weight": 0.3},
            ],
        },
        "forecast": {
            "weather": [
                {"timestamp": "2026-05-10T11:00:00+02:00", "ghi": 760, "dni": 820, "dhi": 110},
                {"timestamp": "2026-05-10T12:00:00+02:00", "ghi": 840, "dni": 900, "dhi": 120},
            ]
        },
    }
    result = run_plugin(config)
    assert result["parameters"]["azimuth_deg"]["source"] == "inferred"
    assert 174 <= result["summary"]["effective_azimuth_deg"] <= 178
    assert 31 <= result["summary"]["effective_tilt_deg"] <= 32


def test_learning_updates_performance_ratio_from_history():
    timestamps = [
        "2026-07-01T09:00:00+02:00",
        "2026-07-01T10:00:00+02:00",
        "2026-07-01T11:00:00+02:00",
        "2026-07-01T12:00:00+02:00",
        "2026-07-01T13:00:00+02:00",
        "2026-07-01T14:00:00+02:00",
    ]
    weather = [
        {"timestamp": ts, "ghi": ghi, "dni": dni, "dhi": dhi, "temp_air_c": temp}
        for ts, ghi, dni, dhi, temp in [
            (timestamps[0], 500, 600, 90, 22),
            (timestamps[1], 650, 740, 100, 24),
            (timestamps[2], 780, 860, 110, 25),
            (timestamps[3], 820, 900, 120, 26),
            (timestamps[4], 790, 860, 110, 27),
            (timestamps[5], 690, 760, 100, 26),
        ]
    ]
    history = [
        {"timestamp": timestamps[0], "measured_power_kw": 2.2},
        {"timestamp": timestamps[1], "measured_power_kw": 2.9},
        {"timestamp": timestamps[2], "measured_power_kw": 3.5},
        {"timestamp": timestamps[3], "measured_power_kw": 3.7},
        {"timestamp": timestamps[4], "measured_power_kw": 3.5},
        {"timestamp": timestamps[5], "measured_power_kw": 3.0},
    ]
    config = {
        "site": {"latitude": 52.52, "longitude": 13.405, "timezone": "Europe/Berlin"},
        "system": {"dc_kwp": 5.0, "ac_kw": 4.0, "performance_ratio": 0.88, "losses": 0.04},
        "geometry": {"mode": "explicit", "azimuth": 180, "tilt": 35},
        "forecast": {"weather": weather},
        "learning": {"enabled": True, "historical_production": history},
        "output": {"include_time_series": False},
    }
    result = run_plugin(config)
    learned_pr = result["parameters"]["performance_ratio"]["value"]
    assert result["parameters"]["performance_ratio"]["source"] == "optimized"
    assert 0.70 <= learned_pr <= 0.88
    assert result["learning_updates"]["history_points_used"] >= 6
