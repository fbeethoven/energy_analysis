import os
from io import StringIO
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import time
from random import randint
import logging
import asyncio
from argparse import ArgumentParser
from typing import Optional

import aiohttp
import pandas as pd
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
plt.style.use("seaborn-v0_8")
plt.rcParams['figure.facecolor'] = (.95, .95, .95, 1)


IS_DEBUG: bool = os.environ.get("DEBUG", "False") == "True"

API_BASE_URL = "https://data.elexon.co.uk/bmrs/api/v1"
# https://bmrs.elexon.co.uk/api-documentation/endpoint/forecast/indicated/day-ahead/evolution
API_FORCAST_DAY_AHEAD = API_BASE_URL + "/forecast/indicated/day-ahead/evolution"
# https://bmrs.elexon.co.uk/api-documentation/endpoint/forecast/generation/wind-and-solar/day-ahead
API_WIND_SOLAR_FORECAST = API_BASE_URL + "/forecast/generation/wind-and-solar/day-ahead"
# https://bmrs.elexon.co.uk/api-documentation/endpoint/generation/actual/per-type/wind-and-solar
API_WIND_SOLAR_ACTUAL = API_BASE_URL + "/generation/actual/per-type/wind-and-solar"


DATE_FORMAT = "%Y-%m-%d"
DATA_FILE = "cache_data.csv"

SLEEP_TIME_SEC = 30 * 60
if IS_DEBUG:
    SLEEP_TIME_SEC = 2


logger = logging.getLogger(name="energy_analysis")
log_level = logging.INFO

if IS_DEBUG:
    log_level = logging.DEBUG
logger.setLevel(log_level)
ch = logging.StreamHandler()
ch.setLevel(log_level)
formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(message)s')
ch.setFormatter(formatter)
logger.addHandler(ch)


# DataProvider ------------------------------------------------------------------
async def fetch_url(session, url):
    async with session.get(url) as response:
        text = await response.text()
        return url, response.status, text


async def fetch_urls_async(urls):
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_url(session, url) for url in urls]
        results = await asyncio.gather(*tasks)
        return results


def get_energy_forecast_data(settlement_date: datetime) -> pd.DataFrame:
    date_prev_string: str =  (settlement_date - timedelta(days=1)).strftime(DATE_FORMAT)
    req_queue = [(date_prev_string, 47), (date_prev_string, 48)]

    date_string: str =  settlement_date.strftime(DATE_FORMAT)
    req_queue += [(date_string, period) for period in range(1, 47)]

    urls = []
    for req_date, req_period in req_queue:
        req_url = f"{API_FORCAST_DAY_AHEAD}?settlementDate={req_date}&settlementPeriod={req_period}&format=csv"
        urls.append(req_url)
    responses = asyncio.run(fetch_urls_async(urls))

    results = []
    for url, status_code, response_text in responses:
        if status_code == 200:
            data_csv = StringIO(response_text)
            results.append(pd.read_csv(data_csv))
        else:
            logger.error(f"failed to fetch data from {url}")

    df = pd.concat(results, ignore_index=True)
    return df


class WindSolarData:
    def __init__(self, df_forecast: pd.DataFrame, df_actual: pd.DataFrame):
        self.forecast: pd.DataFrame = df_forecast
        self.actual: pd.DataFrame = df_actual

    def get_forecast(self) -> pd.DataFrame:
        return clean_data(self.forecast, "wind_solar")

    def get_actual(self) -> pd.DataFrame:
        return clean_data(self.actual, "wind_solar")


def get_wind_solar_forecast_data(settlement_date: datetime) -> Optional[WindSolarData]:
    date_prev_string: str =  (settlement_date - timedelta(days=1)).strftime(DATE_FORMAT)
    date_string: str =  settlement_date.strftime(DATE_FORMAT)

    forecast_url = f"{API_WIND_SOLAR_FORECAST}?from={date_prev_string}&to={date_string}"
    forecast_url += "&settlementPeriodFrom=47&settlementPeriodTo=46&processType=day%20ahead&format=csv"
    actual_url = f"{API_WIND_SOLAR_ACTUAL}?from={date_prev_string}&to={date_string}"
    actual_url += "&settlementPeriodFrom=47&settlementPeriodTo=46&format=csv"

    urls = [forecast_url, actual_url]
    responses = asyncio.run(fetch_urls_async(urls))

    df_forecast, df_actual = None, None
    for url, status_code, response_text in responses:
        if status_code == 200:
            data_csv = StringIO(response_text)
            if url == forecast_url:
                df_forecast = pd.read_csv(data_csv)
            elif url == actual_url:
                df_actual = pd.read_csv(data_csv)
            else:
                logger.error(f"invalid response from {url}")
                return None
        else:
            logger.error(f"failed to fetch data from {url}")
            return None

    if df_forecast is None or df_actual is None:
        logger.error(f"failed to fetch data")
        return None
    return WindSolarData(df_forecast, df_actual)


def clean_data(df: pd.DataFrame, data_type: str = "forecast") -> pd.DataFrame:
    relevant_column = "IndicatedImbalance"
    if data_type == "wind_solar":
        relevant_column = "Quantity"
    df_clean = df.dropna(subset=[relevant_column])

    df_clean.PublishTime = pd.to_datetime(df_clean.PublishTime)
    df_clean.PublishTime = df_clean.PublishTime.dt.tz_convert("Europe/Berlin")

    df_clean.StartTime = pd.to_datetime(df_clean.StartTime)
    df_clean.StartTime = df_clean.StartTime.dt.tz_convert("Europe/Berlin")
    return df_clean


def get_most_recent_forecast(df) -> pd.DataFrame:
    df_sorted = df.sort_values(by=["StartTime", "PublishTime"], ascending=[True, False])
    df_latest = df_sorted.drop_duplicates(subset="StartTime", keep="first")
    return df_latest


def make_forecast_graph(df: pd.DataFrame, settlement_date: str) -> None:
    df_latest = get_most_recent_forecast(df)

    plt.scatter(df.StartTime, df.IndicatedImbalance, s=10, alpha=.8)
    plt.plot(df_latest.StartTime, df_latest.IndicatedImbalance, color="red", label="most recent forecast")

    plt.title(f"Indicated Imbalance for {settlement_date}")
    plt.xlabel("Settlement Period (intervals of 30 min)")
    plt.ylabel("Indicated Imbalance (MWh)")
    plt.grid(True)
    plt.legend()
    plt.savefig("forecast_data.png")
    plt.show()


def live_graph():
    plt.ion()

    current_time = datetime.now(tz=ZoneInfo("Europe/Berlin"))
    df = get_energy_forecast_data(datetime.now())
    df = clean_data(df)
    df_complete = df
    half_hour = timedelta(seconds = 30*60)
    if IS_DEBUG:
        current_time -= timedelta(seconds = 5*60*60)
        df = df_complete[df_complete.PublishTime < current_time]

    df_latest = get_most_recent_forecast(df)

    previous_forecast, = plt.plot(
        df_latest.StartTime, df_latest.IndicatedImbalance, color="red", alpha=0.3, label="previous forecast")
    latest_forecast, = plt.plot(
        df_latest.StartTime, df_latest.IndicatedImbalance, color="red", label="most recent forecast")

    plt.title(f"Indicated Imbalance for today")
    plt.xlabel("Settlement Period (intervals of 30 min)")
    plt.ylabel("Indicated Imbalance (MWh)")
    plt.grid(True)
    plt.legend()
    plt.draw()
    plt.pause(1)

    while True:
        time.sleep(SLEEP_TIME_SEC)
        logger.debug("updating data")

        current_time += half_hour
        if IS_DEBUG:
            df = df_complete[df_complete.PublishTime < current_time]
        else:
            df = get_energy_forecast_data(current_time)

        df_latest = get_most_recent_forecast(df)

        previous_forecast.set_ydata(latest_forecast.get_ydata())
        latest_forecast.set_ydata(df_latest.IndicatedImbalance)

        plt.draw()
        plt.pause(1)


def cli_args_parse():
    parser = ArgumentParser(
        prog="energy_analysis",
        description="Download UK energy forcast data and generate visualization graphs"
    )
    parser.add_argument("--live", action="store_true", help="run live graph only")
    args = parser.parse_args()
    if args == None:
        return None
    return args


def get_random_date_str() -> str:
    day = randint(10, 21)
    return f"2025-11-{day}"


def energy_forecast_analysis(settlement_date_str: str, settlement_date: datetime) -> None:
    if IS_DEBUG and os.path.isfile(DATA_FILE):
        logger.debug("reading data from cache")
        df = pd.read_csv(DATA_FILE)
    else:
        logger.debug("fetching data")
        df: pd.DataFrame = get_energy_forecast_data(settlement_date)
        df.to_csv(DATA_FILE, index=False)
    logger.info("cleanning data")
    df = clean_data(df)
    logger.info("generating forecast graph for Indicated Inbalance")
    make_forecast_graph(df, settlement_date_str)


def generate_and_save_difference_table_and_graph(df_forecast, df_actual, name: str, table_title: str):
    df_merge = pd.merge(df_forecast, df_actual, on='StartTime', how='inner')
    df_merge["forecast_quantity"] = df_merge.Quantity_x
    df_merge["actual_quantity"] = df_merge.Quantity_y
    df_diff = df_merge[["StartTime", "forecast_quantity", "actual_quantity"]]
    df_diff["difference"] = df_diff.actual_quantity - df_diff.forecast_quantity

    logger.debug(f"generate csv table {name}.csv")
    df_diff.to_csv(f"{name}.csv", index=False)

    plt.plot(df_diff.StartTime, df_diff.forecast_quantity, color="blue", alpha=0.5, label="forecast")
    plt.plot(df_diff.StartTime, df_diff.actual_quantity, color="red", label="actual")
    plt.title(table_title)
    plt.xlabel("Settlement Period (intervals of 30 min)")
    plt.ylabel("Quantity (MWh)")
    plt.grid(True)
    plt.legend()
    plt.savefig(f"{name}.png")
    plt.show()


def wind_solar_energy_analysis(settlement_date_str: str, settlement_date: datetime) -> None:
    logger.info("analysis of wind and solar")
    wind_solar_data = get_wind_solar_forecast_data(settlement_date)
    if wind_solar_data == None:
        return

    df_forecast = wind_solar_data.get_forecast()
    df_actual = wind_solar_data.get_actual()

    logger.debug("generate graphs and table for solar")

    df_solar_forecast = df_forecast[df_forecast["PsrType"] == "Solar"]
    df_solar_actual = df_actual[df_actual["PsrType"] == "Solar"]
    generate_and_save_difference_table_and_graph(
        df_solar_forecast,
        df_solar_actual,
        "solar_forecast_vs_actual",
        f"Solar forecast vs Actual for {settlement_date_str}",
    )

    logger.debug("generate graphs and table for wind")

    df_wind_offshore_forecast = df_forecast[df_forecast["PsrType"] == "Wind Offshore"]
    df_wind_onshore_forecast = df_forecast[df_forecast["PsrType"] == "Wind Onshore"]
    df_wind_forecast = pd.merge(df_wind_offshore_forecast, df_wind_onshore_forecast, on="StartTime")
    df_wind_forecast["Quantity"] = df_wind_forecast.Quantity_x + df_wind_forecast.Quantity_y

    df_wind_offshore_actual = df_actual[df_actual["PsrType"] == "Wind Offshore"]
    df_wind_onshore_actual = df_actual[df_actual["PsrType"] == "Wind Onshore"]
    df_wind_actual = pd.merge(df_wind_offshore_actual, df_wind_onshore_actual, on="StartTime")
    df_wind_actual["Quantity"] = df_wind_actual.Quantity_x + df_wind_actual.Quantity_y

    generate_and_save_difference_table_and_graph(
        df_wind_forecast,
        df_wind_actual,
        "wind_forecast_vs_actual",
        f"Wind forecast vs Actual for {settlement_date_str}",
    )


def main():
    args = cli_args_parse()
    if args is None:
        logger.error("could not parse arguments")
        return
    logger.debug(f"args: {args}")

    settlement_date_str = get_random_date_str()
    settlement_date: datetime = datetime.strptime(settlement_date_str, DATE_FORMAT)

    if args.live:
        logger.info("starting live graph. This will continue to update until is killed")
        live_graph()

    energy_forecast_analysis(settlement_date_str, settlement_date)
    wind_solar_energy_analysis(settlement_date_str, settlement_date)


if __name__ == "__main__":
    main()
