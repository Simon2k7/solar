from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from statistics import median
from typing import Any, Iterable
from zoneinfo import ZoneInfo


SOLAR_CONSTANT = 1367.0


@dataclass
class ParameterRecord:
    value: Any
    source: str
    confidence: str
    note: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "source": self.source,
            "confidence": self.confidence,
            "note": self.note,
        }


@dataclass
class SiteConfig:
    latitude: float
    longitude: float
    timezone: str
    altitude_m: float = 0.0


@dataclass
class SystemConfig:
    dc_kwp: float
    ac_kw: float | None = None
    performance_ratio: float | None = None
    losses: float | None = None
    degradation: float = 0.0
    temperature_coefficient_pct_per_c: float = -0.40


@dataclass
class RoofFace:
    azimuth: float
    tilt: float
    weight: float = 1.0


@dataclass
class GeometryConfig:
    mode: str = "explicit"
    azimuth: float | None = None
    tilt: float | None = None
    roof_faces: list[RoofFace] = field(default_factory=list)


@dataclass
class ForecastSettings:
    start: datetime | None = None
    end: datetime | None = None
    interval_minutes: int = 60
    weather: list[dict[str, Any]] = field(default_factory=list)
    task: str = "forecast"
    max_yield_model: str | None = None
    albedo: float = 0.2


@dataclass
class LearningSettings:
    enabled: bool = False
    allow_geometry_update: bool = True
    historical_production: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class OutputSettings:
    include_time_series: bool = True


@dataclass
class PreparedEntry:
    timestamp_local: datetime
    timestamp_utc: datetime
    ghi: float
    dni: float
    dhi: float
    temp_air_c: float
    wind_speed_mps: float
    cloud_factor: float
    source: str


@dataclass
class ModelPoint:
    entry: PreparedEntry
    solar_zenith_deg: float
    solar_azimuth_deg: float
    incidence_deg: float
    poa_wm2: float
    module_temp_c: float
    dc_kw: float
    ac_kw_before_limits: float
    ac_kw: float
    energy_kwh: float
    shading_factor: float


def clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def parse_datetime(value: str, tz_name: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo(tz_name))
    return dt


def normalize_azimuth(azimuth: float) -> float:
    return azimuth % 360.0


def circular_mean_deg(values: Iterable[tuple[float, float]]) -> float:
    x = 0.0
    y = 0.0
    for angle, weight in values:
        rad = math.radians(angle)
        x += math.sin(rad) * weight
        y += math.cos(rad) * weight
    return normalize_azimuth(math.degrees(math.atan2(x, y)))


def read_config(raw: dict[str, Any]) -> tuple[SiteConfig, SystemConfig, GeometryConfig, ForecastSettings, LearningSettings, OutputSettings]:
    site_raw = raw.get("site", {})
    system_raw = raw.get("system", {})
    geometry_raw = raw.get("geometry", {})
    forecast_raw = raw.get("forecast", {})
    learning_raw = raw.get("learning", {})
    output_raw = raw.get("output", {})

    site = SiteConfig(
        latitude=float(site_raw["latitude"]),
        longitude=float(site_raw["longitude"]),
        timezone=site_raw.get("timezone", "UTC"),
        altitude_m=float(site_raw.get("altitude", site_raw.get("altitude_m", 0.0))),
    )

    system = SystemConfig(
        dc_kwp=float(system_raw["dc_kwp"]),
        ac_kw=float(system_raw["ac_kw"]) if system_raw.get("ac_kw") is not None else None,
        performance_ratio=float(system_raw["performance_ratio"]) if system_raw.get("performance_ratio") is not None else None,
        losses=float(system_raw["losses"]) if system_raw.get("losses") is not None else None,
        degradation=float(system_raw.get("degradation", 0.0)),
        temperature_coefficient_pct_per_c=float(system_raw.get("temperature_coefficient_pct_per_c", -0.40)),
    )

    roof_faces = []
    for face in geometry_raw.get("roof_faces", []):
        roof_faces.append(
            RoofFace(
                azimuth=float(face["azimuth"]),
                tilt=float(face["tilt"]),
                weight=float(face.get("weight", face.get("share", face.get("area_share", 1.0)))),
            )
        )
    geometry = GeometryConfig(
        mode=geometry_raw.get("mode", "explicit"),
        azimuth=float(geometry_raw["azimuth"]) if geometry_raw.get("azimuth") is not None else None,
        tilt=float(geometry_raw["tilt"]) if geometry_raw.get("tilt") is not None else None,
        roof_faces=roof_faces,
    )

    tz_name = site.timezone
    start = parse_datetime(forecast_raw["start"], tz_name) if forecast_raw.get("start") else None
    end = parse_datetime(forecast_raw["end"], tz_name) if forecast_raw.get("end") else None
    forecast = ForecastSettings(
        start=start,
        end=end,
        interval_minutes=int(forecast_raw.get("interval_minutes", 60)),
        weather=list(forecast_raw.get("weather", [])),
        task=forecast_raw.get("task", raw.get("task", "forecast")),
        max_yield_model=forecast_raw.get("max_yield_model"),
        albedo=float(forecast_raw.get("albedo", 0.2)),
    )

    history = learning_raw.get("historical_production", raw.get("historical_production", []))
    learning = LearningSettings(
        enabled=bool(learning_raw.get("enabled", False)),
        allow_geometry_update=bool(learning_raw.get("allow_geometry_update", True)),
        historical_production=list(history),
    )

    output = OutputSettings(include_time_series=bool(output_raw.get("include_time_series", True)))
    return site, system, geometry, forecast, learning, output


def solar_position(timestamp_utc: datetime, latitude: float, longitude: float) -> tuple[float, float, float]:
    if timestamp_utc.tzinfo is None:
        timestamp_utc = timestamp_utc.replace(tzinfo=timezone.utc)
    timestamp_utc = timestamp_utc.astimezone(timezone.utc)
    day = timestamp_utc.timetuple().tm_yday
    hour = timestamp_utc.hour + timestamp_utc.minute / 60.0 + timestamp_utc.second / 3600.0
    gamma = 2.0 * math.pi / 365.0 * (day - 1 + (hour - 12.0) / 24.0)
    decl = (
        0.006918
        - 0.399912 * math.cos(gamma)
        + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2 * gamma)
        + 0.000907 * math.sin(2 * gamma)
        - 0.002697 * math.cos(3 * gamma)
        + 0.00148 * math.sin(3 * gamma)
    )
    eq_time = 229.18 * (
        0.000075
        + 0.001868 * math.cos(gamma)
        - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma)
        - 0.040849 * math.sin(2 * gamma)
    )
    true_solar_minutes = (
        timestamp_utc.hour * 60.0
        + timestamp_utc.minute
        + timestamp_utc.second / 60.0
        + eq_time
        + 4.0 * longitude
    ) % 1440.0
    hour_angle_deg = true_solar_minutes / 4.0 - 180.0
    if hour_angle_deg < -180.0:
        hour_angle_deg += 360.0
    hour_angle = math.radians(hour_angle_deg)
    lat_rad = math.radians(latitude)
    cos_zenith = clamp(
        math.sin(lat_rad) * math.sin(decl) + math.cos(lat_rad) * math.cos(decl) * math.cos(hour_angle),
        -1.0,
        1.0,
    )
    zenith = math.degrees(math.acos(cos_zenith))
    elevation = 90.0 - zenith
    azimuth_rad = math.atan2(
        math.sin(hour_angle),
        math.cos(hour_angle) * math.sin(lat_rad) - math.tan(decl) * math.cos(lat_rad),
    )
    azimuth = normalize_azimuth(math.degrees(azimuth_rad) + 180.0)
    return zenith, azimuth, elevation


def extraterrestrial_irradiance(timestamp_utc: datetime) -> float:
    day = timestamp_utc.timetuple().tm_yday
    return SOLAR_CONSTANT * (1.0 + 0.033 * math.cos(math.radians(360.0 * day / 365.0)))


def haurwitz_clear_sky_ghi(zenith_deg: float) -> float:
    cosz = math.cos(math.radians(zenith_deg))
    if cosz <= 0.0:
        return 0.0
    return 1098.0 * cosz * math.exp(-0.059 / max(cosz, 1e-6))


def estimate_dni_dhi(ghi: float, zenith_deg: float, timestamp_utc: datetime, cloud_factor: float) -> tuple[float, float]:
    cosz = math.cos(math.radians(zenith_deg))
    if cosz <= 0.0 or ghi <= 0.0:
        return 0.0, 0.0
    ext = extraterrestrial_irradiance(timestamp_utc)
    kt = clamp(ghi / max(ext * cosz, 1e-6), 0.0, 1.2)
    diffuse_fraction = clamp(0.1 + 0.55 * (1.0 - kt) + 0.15 * (1.0 - cloud_factor), 0.08, 0.95)
    dhi = ghi * diffuse_fraction
    dni = max((ghi - dhi) / max(cosz, 1e-6), 0.0)
    return dni, dhi


def incidence_cosine(zenith_deg: float, solar_azimuth_deg: float, tilt_deg: float, surface_azimuth_deg: float) -> float:
    z = math.radians(zenith_deg)
    beta = math.radians(tilt_deg)
    gamma_s = math.radians(solar_azimuth_deg)
    gamma_p = math.radians(surface_azimuth_deg)
    return clamp(
        math.cos(z) * math.cos(beta) + math.sin(z) * math.sin(beta) * math.cos(gamma_s - gamma_p),
        -1.0,
        1.0,
    )


def plane_of_array_irradiance(
    ghi: float,
    dni: float,
    dhi: float,
    zenith_deg: float,
    solar_azimuth_deg: float,
    tilt_deg: float,
    surface_azimuth_deg: float,
    albedo: float,
) -> tuple[float, float]:
    if zenith_deg >= 90.0 or ghi <= 0.0:
        return 0.0, 180.0
    cos_inc = max(0.0, incidence_cosine(zenith_deg, solar_azimuth_deg, tilt_deg, surface_azimuth_deg))
    beam = dni * cos_inc
    sky = dhi * (1.0 + math.cos(math.radians(tilt_deg))) / 2.0
    ground = ghi * albedo * (1.0 - math.cos(math.radians(tilt_deg))) / 2.0
    incidence = math.degrees(math.acos(clamp(cos_inc, 0.0, 1.0))) if cos_inc > 0.0 else 180.0
    return max(beam + sky + ground, 0.0), incidence


def module_temperature(poa_wm2: float, temp_air_c: float, wind_speed_mps: float) -> float:
    if poa_wm2 <= 0.0:
        return temp_air_c
    noct_delta = 20.0
    cooling = 1.0 / (1.0 + 0.15 * max(wind_speed_mps, 0.0))
    return temp_air_c + noct_delta * (poa_wm2 / 800.0) * cooling


def prepare_weather_series(site: SiteConfig, forecast: ForecastSettings, diagnostics: list[str], assumptions: list[str]) -> list[PreparedEntry]:
    tz = ZoneInfo(site.timezone)
    if forecast.weather:
        prepared = []
        for item in forecast.weather:
            ts_local = parse_datetime(item["timestamp"], site.timezone).astimezone(tz)
            ts_utc = ts_local.astimezone(timezone.utc)
            zenith, _, _ = solar_position(ts_utc, site.latitude, site.longitude)
            cloud_factor = float(item.get("cloud_factor", 1.0))
            ghi = float(item.get("ghi", 0.0))
            if ghi <= 0.0 and "ghi" not in item:
                ghi = haurwitz_clear_sky_ghi(zenith) * cloud_factor
            dni = float(item["dni"]) if item.get("dni") is not None else None
            dhi = float(item["dhi"]) if item.get("dhi") is not None else None
            if dni is None or dhi is None:
                est_dni, est_dhi = estimate_dni_dhi(ghi, zenith, ts_utc, cloud_factor)
                dni = est_dni if dni is None else dni
                dhi = est_dhi if dhi is None else dhi
            prepared.append(
                PreparedEntry(
                    timestamp_local=ts_local,
                    timestamp_utc=ts_utc,
                    ghi=max(ghi, 0.0),
                    dni=max(dni, 0.0),
                    dhi=max(dhi, 0.0),
                    temp_air_c=float(item.get("temp_air_c", item.get("temperature_c", 20.0))),
                    wind_speed_mps=float(item.get("wind_speed_mps", 1.0)),
                    cloud_factor=cloud_factor,
                    source="provided_weather",
                )
            )
        return sorted(prepared, key=lambda row: row.timestamp_utc)

    interval = timedelta(minutes=forecast.interval_minutes)
    start = forecast.start
    end = forecast.end
    if start is None or end is None:
        start = datetime.now(tz).replace(minute=0, second=0, microsecond=0)
        end = start + timedelta(hours=24)
        diagnostics.append("Missing forecast.start or forecast.end; defaulted to the next 24 hours in local time.")
    assumptions.append("Weather input missing; using clear-sky irradiance as an upper-bound baseline.")
    prepared = []
    current = start.astimezone(tz)
    while current <= end.astimezone(tz):
        current_utc = current.astimezone(timezone.utc)
        zenith, _, elevation = solar_position(current_utc, site.latitude, site.longitude)
        clear_ghi = haurwitz_clear_sky_ghi(zenith)
        if forecast.task != "maximum_yield":
            clear_ghi *= 0.70
            source = "assumed_baseline_weather"
            assumptions.append("No forecast weather was supplied; non-maximum forecasts are derated to 70% of clear-sky irradiance.")
        else:
            source = "clear_sky_maximum"
        dni, dhi = estimate_dni_dhi(clear_ghi, zenith, current_utc, 1.0)
        temp_air_c = 18.0 + 7.0 * math.sin(math.radians((current.hour - 8) * 15.0)) if elevation > 0 else 14.0
        prepared.append(
            PreparedEntry(
                timestamp_local=current,
                timestamp_utc=current_utc,
                ghi=clear_ghi,
                dni=dni,
                dhi=dhi,
                temp_air_c=temp_air_c,
                wind_speed_mps=1.0,
                cloud_factor=1.0,
                source=source,
            )
        )
        current += interval
    return prepared


def default_pr(system: SystemConfig) -> ParameterRecord:
    pr = 0.84 if system.ac_kw is None or system.ac_kw / system.dc_kwp >= 0.9 else 0.82
    return ParameterRecord(pr, "assumed_default", "medium", "Conservative default PR applied because no user value was supplied.")


def default_losses() -> ParameterRecord:
    return ParameterRecord(0.04, "assumed_default", "medium", "Assumed aggregate AC-side loss factor because no explicit loss input was supplied.")


def resolve_geometry(
    site: SiteConfig,
    system: SystemConfig,
    geometry: GeometryConfig,
    forecast: ForecastSettings,
    weather: list[PreparedEntry],
    parameter_log: dict[str, ParameterRecord],
    diagnostics: list[str],
) -> tuple[float, float, list[str]]:
    resolved_notes: list[str] = []

    if geometry.azimuth is not None:
        parameter_log["azimuth_deg"] = ParameterRecord(normalize_azimuth(geometry.azimuth), "user_provided", "high", "Geometry azimuth was supplied directly.")
    if geometry.tilt is not None:
        parameter_log["tilt_deg"] = ParameterRecord(float(geometry.tilt), "user_provided", "high", "Geometry tilt was supplied directly.")

    if geometry.mode == "explicit":
        if "azimuth_deg" not in parameter_log or "tilt_deg" not in parameter_log:
            raise ValueError("geometry.mode='explicit' requires both geometry.azimuth and geometry.tilt.")
        return parameter_log["azimuth_deg"].value, parameter_log["tilt_deg"].value, resolved_notes

    if geometry.mode == "inferred" and geometry.roof_faces:
        total_weight = sum(max(face.weight, 0.0) for face in geometry.roof_faces)
        if total_weight > 0.0:
            azimuth = circular_mean_deg((face.azimuth, face.weight) for face in geometry.roof_faces)
            tilt = sum(face.tilt * face.weight for face in geometry.roof_faces) / total_weight
            confidence = "high" if total_weight >= 0.95 else "medium"
            parameter_log["azimuth_deg"] = ParameterRecord(azimuth, "inferred", confidence, "Effective azimuth inferred from weighted roof faces.")
            parameter_log["tilt_deg"] = ParameterRecord(tilt, "inferred", confidence, "Effective tilt inferred from weighted roof faces.")
            return azimuth, tilt, resolved_notes

    if geometry.mode not in {"inferred", "optimized"}:
        diagnostics.append(f"Unknown geometry.mode '{geometry.mode}', falling back to optimized.")

    azimuth, tilt = optimize_geometry(site, system, weather, forecast.albedo)
    source = "optimized" if geometry.mode == "optimized" else "optimized_fallback"
    confidence = "medium" if weather else "low"
    parameter_log["azimuth_deg"] = ParameterRecord(azimuth, source, confidence, "Effective azimuth optimized against the available irradiance basis.")
    parameter_log["tilt_deg"] = ParameterRecord(tilt, source, confidence, "Effective tilt optimized against the available irradiance basis.")
    if geometry.mode == "inferred":
        resolved_notes.append("Insufficient evidence to infer roof geometry directly; fell back to effective geometry optimization.")
    return azimuth, tilt, resolved_notes


def optimize_geometry(site: SiteConfig, system: SystemConfig, weather: list[PreparedEntry], albedo: float) -> tuple[float, float]:
    best_energy = -1.0
    best = (180.0 if site.latitude >= 0 else 0.0, clamp(abs(site.latitude) * 0.76, 5.0, 45.0))
    for azimuth in range(0, 360, 15):
        for tilt in range(0, 65, 5):
            energy = 0.0
            for entry in weather:
                zenith, solar_azimuth, _ = solar_position(entry.timestamp_utc, site.latitude, site.longitude)
                poa, _ = plane_of_array_irradiance(
                    entry.ghi,
                    entry.dni,
                    entry.dhi,
                    zenith,
                    solar_azimuth,
                    float(tilt),
                    float(azimuth),
                    albedo,
                )
                energy += poa
            if energy > best_energy:
                best_energy = energy
                best = (float(azimuth), float(tilt))
    return best


def simulate(
    site: SiteConfig,
    system: SystemConfig,
    weather: list[PreparedEntry],
    azimuth_deg: float,
    tilt_deg: float,
    performance_ratio: float,
    losses: float,
    albedo: float,
    clipping_kw: float | None,
    shading_correction: dict[str, float] | None = None,
) -> list[ModelPoint]:
    points: list[ModelPoint] = []
    shading_correction = shading_correction or {"morning": 1.0, "midday": 1.0, "evening": 1.0}
    for idx, entry in enumerate(weather):
        zenith, solar_azimuth, _ = solar_position(entry.timestamp_utc, site.latitude, site.longitude)
        poa, incidence = plane_of_array_irradiance(
            entry.ghi,
            entry.dni,
            entry.dhi,
            zenith,
            solar_azimuth,
            tilt_deg,
            azimuth_deg,
            albedo,
        )
        t_module = module_temperature(poa, entry.temp_air_c, entry.wind_speed_mps)
        temp_factor = 1.0 + (system.temperature_coefficient_pct_per_c / 100.0) * (t_module - 25.0)
        degradation_factor = max(0.0, 1.0 - system.degradation)
        dc_kw = system.dc_kwp * (poa / 1000.0) * performance_ratio * temp_factor * degradation_factor
        dc_kw = max(dc_kw, 0.0)
        bucket = shading_bucket(entry.timestamp_local.hour)
        shading_factor = shading_correction.get(bucket, 1.0)
        ac_before_limits = dc_kw * shading_factor * max(0.0, 1.0 - losses)
        ac_kw = ac_before_limits
        if clipping_kw is not None:
            ac_kw = min(ac_kw, clipping_kw)
        if idx == 0:
            interval_hours = 0.0
        else:
            delta = (entry.timestamp_utc - weather[idx - 1].timestamp_utc).total_seconds() / 3600.0
            interval_hours = max(delta, 0.0)
        points.append(
            ModelPoint(
                entry=entry,
                solar_zenith_deg=zenith,
                solar_azimuth_deg=solar_azimuth,
                incidence_deg=incidence,
                poa_wm2=poa,
                module_temp_c=t_module,
                dc_kw=dc_kw,
                ac_kw_before_limits=ac_before_limits,
                ac_kw=ac_kw,
                energy_kwh=ac_kw * interval_hours,
                shading_factor=shading_factor,
            )
        )
    return points


def shading_bucket(hour: int) -> str:
    if hour < 10:
        return "morning"
    if hour <= 14:
        return "midday"
    return "evening"


def merge_history_with_weather(
    history: list[dict[str, Any]],
    weather: list[PreparedEntry],
    site: SiteConfig,
) -> list[dict[str, Any]]:
    by_timestamp = {entry.timestamp_utc.isoformat(): entry for entry in weather}
    merged = []
    for item in history:
        ts = parse_datetime(item["timestamp"], site.timezone).astimezone(timezone.utc)
        weather_entry = by_timestamp.get(ts.isoformat())
        if weather_entry is None:
            zenith, _, _ = solar_position(ts, site.latitude, site.longitude)
            ghi = float(item.get("ghi", haurwitz_clear_sky_ghi(zenith)))
            cloud_factor = float(item.get("cloud_factor", 1.0))
            dni = float(item["dni"]) if item.get("dni") is not None else None
            dhi = float(item["dhi"]) if item.get("dhi") is not None else None
            if dni is None or dhi is None:
                dni_est, dhi_est = estimate_dni_dhi(ghi, zenith, ts, cloud_factor)
                dni = dni_est if dni is None else dni
                dhi = dhi_est if dhi is None else dhi
            weather_entry = PreparedEntry(
                timestamp_local=ts.astimezone(ZoneInfo(site.timezone)),
                timestamp_utc=ts,
                ghi=ghi,
                dni=dni,
                dhi=dhi,
                temp_air_c=float(item.get("temp_air_c", 20.0)),
                wind_speed_mps=float(item.get("wind_speed_mps", 1.0)),
                cloud_factor=cloud_factor,
                source="historical_weather",
            )
        merged.append(
            {
                "timestamp_utc": ts,
                "weather": weather_entry,
                "measured_ac_kw": float(item.get("measured_power_kw", item.get("ac_kw", item.get("power_kw", 0.0)))),
            }
        )
    return merged


def learn_parameters(
    site: SiteConfig,
    system: SystemConfig,
    weather: list[PreparedEntry],
    learning: LearningSettings,
    current_azimuth: float,
    current_tilt: float,
    pr: float,
    losses: float,
    albedo: float,
    geometry_locked: bool,
) -> tuple[dict[str, Any], list[str]]:
    notes: list[str] = []
    history = merge_history_with_weather(learning.historical_production, weather, site)
    valid = []
    for row in history:
        _, _, elevation = solar_position(row["timestamp_utc"], site.latitude, site.longitude)
        if elevation > 10.0 and row["weather"].ghi >= 250.0 and row["measured_ac_kw"] >= 0.0:
            valid.append(row)
    if len(valid) < 6:
        notes.append("Learning requested but insufficient high-irradiance historical points were available.")
        return {}, notes

    azimuth_candidates = [current_azimuth]
    tilt_candidates = [current_tilt]
    if not geometry_locked and learning.allow_geometry_update:
        azimuth_candidates = [normalize_azimuth(current_azimuth + delta) for delta in range(-45, 46, 15)]
        tilt_candidates = [clamp(current_tilt + delta, 0.0, 65.0) for delta in range(-20, 21, 5)]

    best_score = float("inf")
    best_fit: dict[str, Any] = {}
    for azimuth in azimuth_candidates:
        for tilt in tilt_candidates:
            base_model = []
            measured = []
            for row in valid:
                simulated = simulate(
                    site,
                    SystemConfig(
                        dc_kwp=system.dc_kwp,
                        ac_kw=system.ac_kw,
                        performance_ratio=1.0,
                        losses=0.0,
                        degradation=system.degradation,
                        temperature_coefficient_pct_per_c=system.temperature_coefficient_pct_per_c,
                    ),
                    [row["weather"]],
                    azimuth,
                    tilt,
                    1.0,
                    0.0,
                    albedo,
                    None,
                )[0]
                base_model.append(max(simulated.dc_kw, 0.0))
                measured.append(row["measured_ac_kw"])
            denom = sum(value * value for value in base_model)
            if denom <= 0.0:
                continue
            pr_eff = clamp(sum(m * b for m, b in zip(measured, base_model)) / denom, 0.70, 0.95)
            residuals = [m - b * pr_eff for m, b in zip(measured, base_model)]
            rmse = math.sqrt(sum(r * r for r in residuals) / len(residuals))
            if rmse < best_score:
                best_score = rmse
                best_fit = {
                    "azimuth_deg": azimuth,
                    "tilt_deg": tilt,
                    "performance_ratio": pr_eff,
                    "rmse_kw": rmse,
                }

    if not best_fit:
        notes.append("Historical production was present but learning could not find a stable parameter fit.")
        return {}, notes

    simulated = simulate(
        site,
        system,
        [row["weather"] for row in valid],
        best_fit["azimuth_deg"],
        best_fit["tilt_deg"],
        best_fit["performance_ratio"],
        losses,
        albedo,
        system.ac_kw,
    )
    modeled = [point.ac_kw_before_limits for point in simulated if point.ac_kw_before_limits > 0.05]
    measured = [row["measured_ac_kw"] for row, point in zip(valid, simulated) if point.ac_kw_before_limits > 0.05]
    buckets: dict[str, list[float]] = defaultdict(list)
    for row, point in zip(valid, simulated):
        if point.ac_kw_before_limits <= 0.05:
            continue
        buckets[shading_bucket(row["weather"].timestamp_local.hour)].append(clamp(row["measured_ac_kw"] / point.ac_kw_before_limits, 0.6, 1.0))
    shading = {name: round(median(values), 3) if values else 1.0 for name, values in buckets.items()}
    for key in ("morning", "midday", "evening"):
        shading.setdefault(key, 1.0)
    if system.ac_kw is not None:
        clipping_kw = min(system.ac_kw, max(measured) if measured else system.ac_kw)
    else:
        clipping_kw = max(measured) if measured else None
    if abs(best_fit["performance_ratio"] - pr) > 0.01:
        notes.append(f"Updated effective performance ratio from {pr:.3f} to {best_fit['performance_ratio']:.3f} using {len(valid)} historical points.")
    if not geometry_locked and learning.allow_geometry_update and (
        abs(best_fit["azimuth_deg"] - current_azimuth) >= 5.0 or abs(best_fit["tilt_deg"] - current_tilt) >= 2.0
    ):
        notes.append("Updated effective geometry from historical production under bounded optimization.")
    if any(value < 0.98 for value in shading.values()):
        notes.append("Applied simple time-of-day shading correction learned from measured-to-modeled ratios.")
    return {
        "azimuth_deg": best_fit["azimuth_deg"],
        "tilt_deg": best_fit["tilt_deg"],
        "performance_ratio": best_fit["performance_ratio"],
        "clipping_kw": clipping_kw,
        "shading_correction": shading,
        "rmse_kw": best_fit["rmse_kw"],
        "history_points_used": len(valid),
    }, notes


def aggregate_daily(points: list[ModelPoint]) -> list[dict[str, Any]]:
    daily: dict[str, dict[str, float]] = defaultdict(lambda: {"energy_kwh": 0.0, "peak_ac_kw": 0.0})
    for point in points:
        key = point.entry.timestamp_local.date().isoformat()
        daily[key]["energy_kwh"] += point.energy_kwh
        daily[key]["peak_ac_kw"] = max(daily[key]["peak_ac_kw"], point.ac_kw)
    return [
        {
            "date": date,
            "energy_kwh": round(values["energy_kwh"], 3),
            "peak_ac_kw": round(values["peak_ac_kw"], 3),
        }
        for date, values in sorted(daily.items())
    ]


def serialize_points(points: list[ModelPoint]) -> list[dict[str, Any]]:
    output = []
    for point in points:
        output.append(
            {
                "timestamp": point.entry.timestamp_local.isoformat(),
                "solar_zenith_deg": round(point.solar_zenith_deg, 3),
                "solar_azimuth_deg": round(point.solar_azimuth_deg, 3),
                "incidence_deg": round(point.incidence_deg, 3),
                "ghi_wm2": round(point.entry.ghi, 3),
                "dni_wm2": round(point.entry.dni, 3),
                "dhi_wm2": round(point.entry.dhi, 3),
                "poa_wm2": round(point.poa_wm2, 3),
                "temp_air_c": round(point.entry.temp_air_c, 3),
                "module_temp_c": round(point.module_temp_c, 3),
                "dc_kw": round(point.dc_kw, 4),
                "ac_kw": round(point.ac_kw, 4),
                "energy_kwh": round(point.energy_kwh, 4),
                "shading_factor": round(point.shading_factor, 3),
                "weather_source": point.entry.source,
            }
        )
    return output


def confidence_block(
    weather: list[PreparedEntry],
    parameter_log: dict[str, ParameterRecord],
    learning_result: dict[str, Any],
) -> dict[str, Any]:
    score = 0.40
    if all(parameter_log[name].source == "user_provided" for name in ("azimuth_deg", "tilt_deg") if name in parameter_log):
        score += 0.20
    if weather and weather[0].source == "provided_weather":
        score += 0.20
    if learning_result:
        score += 0.10
    if any(record.source.startswith("optimized") for record in parameter_log.values()):
        score -= 0.05
    score = clamp(score, 0.15, 0.95)
    if score >= 0.75:
        label = "high"
        interval = 0.10
    elif score >= 0.55:
        label = "medium"
        interval = 0.16
    else:
        label = "low"
        interval = 0.24
    return {
        "label": label,
        "score": round(score, 3),
        "estimated_energy_relative_error": {"p50": round(interval * 0.6, 3), "p90": round(interval, 3)},
    }


def annual_reference_weather(site: SiteConfig, interval_minutes: int) -> list[PreparedEntry]:
    tz = ZoneInfo(site.timezone)
    start = datetime(2026, 1, 1, tzinfo=tz)
    end = datetime(2026, 12, 31, 23, 0, tzinfo=tz)
    forecast = ForecastSettings(start=start, end=end, interval_minutes=interval_minutes, task="maximum_yield")
    return prepare_weather_series(site, forecast, [], [])


def calculate_yield_estimates(
    site: SiteConfig,
    system: SystemConfig,
    forecast: ForecastSettings,
    weather: list[PreparedEntry],
    azimuth_deg: float,
    tilt_deg: float,
    performance_ratio: float,
    losses: float,
) -> dict[str, Any]:
    clear_sky_horizon_weather = prepare_weather_series(
        site,
        ForecastSettings(
            start=forecast.start,
            end=forecast.end,
            interval_minutes=forecast.interval_minutes,
            weather=[],
            task="maximum_yield",
            albedo=forecast.albedo,
        ),
        [],
        [],
    )
    practical_points = simulate(
        site,
        system,
        weather,
        azimuth_deg,
        tilt_deg,
        performance_ratio,
        losses,
        forecast.albedo,
        system.ac_kw,
    )
    theoretical_points = simulate(
        site,
        SystemConfig(
            dc_kwp=system.dc_kwp,
            ac_kw=None,
            performance_ratio=1.0,
            losses=0.0,
            degradation=0.0,
            temperature_coefficient_pct_per_c=0.0,
        ),
        clear_sky_horizon_weather,
        azimuth_deg,
        tilt_deg,
        1.0,
        0.0,
        forecast.albedo,
        None,
    )
    annual_weather = annual_reference_weather(site, forecast.interval_minutes)
    annual_practical = simulate(
        site,
        system,
        annual_weather,
        azimuth_deg,
        tilt_deg,
        performance_ratio,
        losses,
        forecast.albedo,
        system.ac_kw,
    )
    annual_theoretical = simulate(
        site,
        SystemConfig(
            dc_kwp=system.dc_kwp,
            ac_kw=None,
            performance_ratio=1.0,
            losses=0.0,
            degradation=0.0,
            temperature_coefficient_pct_per_c=0.0,
        ),
        annual_weather,
        azimuth_deg,
        tilt_deg,
        1.0,
        0.0,
        forecast.albedo,
        None,
    )

    practical_total = sum(point.energy_kwh for point in practical_points)
    theoretical_total = sum(point.energy_kwh for point in theoretical_points)
    annual_practical_total = sum(point.energy_kwh for point in annual_practical)
    annual_theoretical_total = sum(point.energy_kwh for point in annual_theoretical)

    result: dict[str, Any] = {
        "time_horizon_practical_yield_kwh": round(practical_total, 3),
        "time_horizon_theoretical_clear_sky_yield_kwh": round(theoretical_total, 3),
        "annual_practical_total_energy_kwh": round(annual_practical_total, 3),
        "annual_practical_specific_yield_kwh_per_kwp": round(annual_practical_total / max(system.dc_kwp, 1e-6), 3),
        "annual_theoretical_clear_sky_total_energy_kwh": round(annual_theoretical_total, 3),
        "annual_theoretical_clear_sky_specific_yield_kwh_per_kwp": round(
            annual_theoretical_total / max(system.dc_kwp, 1e-6), 3
        ),
    }
    if forecast.weather:
        result["time_horizon_forecast_based_yield_kwh"] = round(practical_total, 3)
    return result


def build_summary(
    points: list[ModelPoint],
    system: SystemConfig,
    forecast: ForecastSettings,
    azimuth_deg: float,
    tilt_deg: float,
    performance_ratio: float,
    losses: float,
    max_yield_model: str,
    yield_estimates: dict[str, Any],
) -> dict[str, Any]:
    total_energy = sum(point.energy_kwh for point in points)
    peak_power = max((point.ac_kw for point in points), default=0.0)
    peak_point = max(points, key=lambda point: point.ac_kw, default=None)
    summary = {
        "task": forecast.task,
        "weather_basis": points[0].entry.source if points else "unknown",
        "total_energy_kwh": round(total_energy, 3),
        "peak_ac_kw": round(peak_power, 3),
        "dc_kwp": system.dc_kwp,
        "effective_pr": round(performance_ratio, 3),
        "effective_losses": round(losses, 3),
        "effective_azimuth_deg": round(azimuth_deg, 3),
        "effective_tilt_deg": round(tilt_deg, 3),
        "max_yield_model": max_yield_model,
        "annual_specific_yield_kwh_per_kwp": yield_estimates["annual_practical_specific_yield_kwh_per_kwp"],
        "annual_total_energy_kwh": yield_estimates["annual_practical_total_energy_kwh"],
        "annual_theoretical_clear_sky_specific_yield_kwh_per_kwp": yield_estimates[
            "annual_theoretical_clear_sky_specific_yield_kwh_per_kwp"
        ],
        "annual_theoretical_clear_sky_total_energy_kwh": yield_estimates["annual_theoretical_clear_sky_total_energy_kwh"],
    }
    if peak_point is not None:
        summary["peak_power_timestamp"] = peak_point.entry.timestamp_local.isoformat()
    return summary


def run_plugin(raw_config: dict[str, Any]) -> dict[str, Any]:
    site, system, geometry, forecast, learning, output = read_config(raw_config)
    diagnostics: list[str] = []
    assumptions: list[str] = []
    parameter_log: dict[str, ParameterRecord] = {}

    if system.performance_ratio is not None:
        parameter_log["performance_ratio"] = ParameterRecord(system.performance_ratio, "user_provided", "high", "User supplied performance ratio.")
    else:
        parameter_log["performance_ratio"] = default_pr(system)

    if system.losses is not None:
        parameter_log["losses"] = ParameterRecord(system.losses, "user_provided", "high", "User supplied loss factor.")
    else:
        parameter_log["losses"] = default_losses()

    weather = prepare_weather_series(site, forecast, diagnostics, assumptions)

    azimuth_deg, tilt_deg, geometry_notes = resolve_geometry(site, system, geometry, forecast, weather, parameter_log, diagnostics)
    diagnostics.extend(geometry_notes)

    performance_ratio = float(parameter_log["performance_ratio"].value)
    losses = float(parameter_log["losses"].value)
    clipping_kw = system.ac_kw
    shading_correction = {"morning": 1.0, "midday": 1.0, "evening": 1.0}

    learning_result: dict[str, Any] = {}
    if learning.enabled and learning.historical_production:
        learned, learning_notes = learn_parameters(
            site,
            system,
            weather,
            learning,
            azimuth_deg,
            tilt_deg,
            performance_ratio,
            losses,
            forecast.albedo,
            geometry_locked=geometry.mode == "explicit",
        )
        diagnostics.extend(learning_notes)
        learning_result = learned
        if learned.get("azimuth_deg") is not None and geometry.mode != "explicit" and learning.allow_geometry_update:
            azimuth_deg = learned["azimuth_deg"]
            parameter_log["azimuth_deg"] = ParameterRecord(azimuth_deg, "optimized", "medium", "Effective azimuth updated from historical production.")
        if learned.get("tilt_deg") is not None and geometry.mode != "explicit" and learning.allow_geometry_update:
            tilt_deg = learned["tilt_deg"]
            parameter_log["tilt_deg"] = ParameterRecord(tilt_deg, "optimized", "medium", "Effective tilt updated from historical production.")
        if learned.get("performance_ratio") is not None:
            performance_ratio = learned["performance_ratio"]
            parameter_log["performance_ratio"] = ParameterRecord(performance_ratio, "optimized", "medium", "Effective performance ratio fitted from historical production.")
        if learned.get("clipping_kw") is not None:
            clipping_kw = learned["clipping_kw"]
        if learned.get("shading_correction") is not None:
            shading_correction = learned["shading_correction"]

    max_yield_model = forecast.max_yield_model
    if forecast.task == "maximum_yield":
        if max_yield_model is None:
            max_yield_model = "weather_based_forecast_maximum" if forecast.weather else "theoretical_clear_sky_maximum"
        assumptions.append("Maximum yield mode assumes an unshaded array unless explicit shading data or learning evidence is supplied.")
        if system.ac_kw is None:
            assumptions.append("No inverter AC limit provided; maximum yield is reported without inverter clipping.")
    else:
        max_yield_model = max_yield_model or "forecast"

    points = simulate(
        site,
        system,
        weather,
        azimuth_deg,
        tilt_deg,
        performance_ratio,
        losses,
        forecast.albedo,
        clipping_kw,
        shading_correction=shading_correction,
    )
    daily = aggregate_daily(points)
    yield_estimates = calculate_yield_estimates(
        site,
        system,
        forecast,
        weather,
        azimuth_deg,
        tilt_deg,
        performance_ratio,
        losses,
    )

    used_inputs = {
        "site": {
            "latitude": site.latitude,
            "longitude": site.longitude,
            "timezone": site.timezone,
            "altitude_m": site.altitude_m,
        },
        "system": {
            "dc_kwp": system.dc_kwp,
            "ac_kw": system.ac_kw,
            "performance_ratio": system.performance_ratio,
            "losses": system.losses,
            "degradation": system.degradation,
            "temperature_coefficient_pct_per_c": system.temperature_coefficient_pct_per_c,
        },
        "geometry": {
            "mode": geometry.mode,
            "azimuth": geometry.azimuth,
            "tilt": geometry.tilt,
            "roof_faces": [face.__dict__ for face in geometry.roof_faces],
        },
        "forecast": {
            "start": forecast.start.isoformat() if forecast.start else None,
            "end": forecast.end.isoformat() if forecast.end else None,
            "interval_minutes": forecast.interval_minutes,
            "weather_points": len(forecast.weather),
            "task": forecast.task,
            "max_yield_model": max_yield_model,
        },
        "learning": {
            "enabled": learning.enabled,
            "historical_points": len(learning.historical_production),
            "allow_geometry_update": learning.allow_geometry_update,
        },
    }

    return {
        "summary": build_summary(
            points,
            system,
            forecast,
            azimuth_deg,
            tilt_deg,
            performance_ratio,
            losses,
            max_yield_model,
            yield_estimates,
        ),
        "assumptions": sorted(set(assumptions)),
        "used_inputs": used_inputs,
        "parameters": {name: record.as_dict() for name, record in sorted(parameter_log.items())},
        "inferred_or_optimized_parameters": {
            name: record.as_dict()
            for name, record in sorted(parameter_log.items())
            if record.source != "user_provided"
        },
        "forecast": {
            "time_series": serialize_points(points) if output.include_time_series else [],
            "daily_totals": daily,
        },
        "yield_estimates": yield_estimates,
        "uncertainty": confidence_block(weather, parameter_log, learning_result),
        "diagnostic_notes": diagnostics,
        "learning_updates": learning_result,
    }
