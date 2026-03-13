# Solar Forecast Optimizer

Home Assistant custom integration for photovoltaic maximum-yield estimation and solar production forecasting, packaged for installation through HACS.

## Features

- Config flow for minimum required site and system setup
- Options flow for advanced geometry, losses, forecast horizon, and operating mode
- Coordinator-based updates with Home Assistant sensors
- Explicit, optimized, and future-planned inferred geometry modes
- Clear distinction between user-provided, optimized, inferred, and assumed values
- Clear-sky maximum yield calculations as the MVP weather backend
- Diagnostics endpoint and on-demand `pv_hacs.run_estimate` service

## Repository structure

```text
custom_components/pv_hacs/
  __init__.py
  config_flow.py
  const.py
  coordinator.py
  diagnostics.py
  manifest.json
  model.py
  providers.py
  sensor.py
  services.yaml
  strings.json
  translations/en.json
.github/workflows/
  hassfest.yaml
  validate.yaml
hacs.json
README.md
```

## Install with HACS

1. Push this repository to GitHub.
2. In Home Assistant, open HACS.
3. Add this repository as a custom repository with category `Integration`.
4. Install `Solar Forecast Optimizer`.
5. Restart Home Assistant.
6. Add the integration in `Settings -> Devices & Services`.

## Manual installation

1. Copy [`custom_components/pv_hacs`](/home/sde/solar/custom_components/pv_hacs) into your Home Assistant `config/custom_components/` directory.
2. Restart Home Assistant.
3. Add the integration in `Settings -> Devices & Services`.

## Configuration

### Initial config flow inputs

- Name
- Use Home Assistant location or explicit latitude/longitude/timezone/altitude
- Installed DC power in kWp

### Advanced options

- AC inverter power
- Performance ratio
- Loss factor
- Degradation
- Temperature coefficient
- Geometry mode
- Optional explicit azimuth and tilt
- Forecast interval
- Refresh interval
- Forecast horizon
- Albedo
- Calculation mode
- Weather provider
- Optional production sensor for calibration, for example `sensor.pv_power`
- Enable historical calibration
- Calibration window in days

## Example entities

The integration exposes sensors with names intended to produce entity IDs like:

- `sensor.solar_forecast_current_power`
- `sensor.solar_forecast_next_hour_energy`
- `sensor.solar_forecast_today_energy`
- `sensor.solar_forecast_tomorrow_energy`
- `sensor.solar_forecast_annual_specific_yield`
- `sensor.solar_forecast_optimized_azimuth`
- `sensor.solar_forecast_optimized_tilt`

## Example attributes

Key attributes include:

- `assumptions`
- `uncertainty`
- `summary`
- `parameters`
- `yield_estimates`
- `diagnostic_notes`

`parameters` explicitly records whether a value was `user_provided`, `optimized`, `inferred`, or `assumed_default`.

## Service

Call `pv_hacs.run_estimate` with a JSON payload in `config_json` to run an on-demand estimate.

## Important modeling behavior

- If explicit azimuth and tilt are provided, they are used directly.
- If geometry is missing and optimized mode is selected, the integration computes effective azimuth and tilt that maximize modeled yield.
- It does not pretend to know measured roof geometry from site location alone.
- Inferred geometry from external building or GIS data is planned for later extension, but not fabricated in the MVP.

## Known limitations of MVP

- The built-in weather backend is currently clear-sky only.
- Historical calibration depends on Home Assistant recorder history for a production sensor such as `sensor.pv_power`.
- The optimized azimuth and tilt are effective model parameters, not measured roof geometry.
- No GIS or rooftop metadata integration is included yet.

## Screenshots

- Placeholder: entity overview screenshot
- Placeholder: config flow screenshot
- Placeholder: diagnostics screenshot
