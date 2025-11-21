# Energy Analysis

Gather energy forcasts data and generate graphs and tables

Installation and run with uv
```console
    uv sync
    uv run main.py [--live]
```
with pip on a python environment
```console
    pip install -r requirements.txt
    python main.py [--live]
```

If the `--live` flag is provided a live graph will show the current forecasts for the day.
It will update every thirty minutes and show the latest forecast and previous forecast.
<p align="center">
<img src="./live_forecast_data.png">
</p>


Otherwise, a random day will be selected between Nov 10, 2025 and Nov 21, 2025 and graphs will be generated for energy forecast,
And graphs and tables for forecast vs actual solar and wind. The wind is calculated adding offshore and on shore values.
<p align="center">
<img src="./forecast_data.png">
<img src="./solar_forecast_vs_actual.png">
<img src="./wind_forecast_vs_actual.png">
</p>

If `DEBUG=True` in the environment on which the script is run the `--live` flag will use old data and update every 5 seconds.
