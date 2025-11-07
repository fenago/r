"""
Fetch market data (crude oil, PPI, freight indices) and compute deltas.
"""
import requests
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, Tuple, Dict
import logging

logger = logging.getLogger(__name__)

def eia_series(series_id: str, api_key: str, days: int = 30) -> Optional[pd.DataFrame]:
    """
    Fetch EIA (Energy Information Administration) time series data.

    Args:
        series_id: EIA series identifier (e.g., 'RBRTE' for Brent crude)
        api_key: EIA API key
        days: Number of days of historical data to fetch

    Returns:
        DataFrame with columns ['date', 'value'] or None on error
    """
    try:
        # EIA API v2 endpoint
        url = f"https://api.eia.gov/v2/seriesid/{series_id}"

        params = {
            "api_key": api_key,
            "frequency": "daily",
            "data[0]": "value",
            "facets[series][]": series_id,
            "start": (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d"),
            "sort[0][column]": "period",
            "sort[0][direction]": "desc",
            "offset": 0,
            "length": days
        }

        logger.info(f"Fetching EIA series: {series_id}")

        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()

        data = response.json()

        # Parse response structure (EIA v2 API format)
        if "response" in data and "data" in data["response"]:
            records = data["response"]["data"]

            df = pd.DataFrame([
                {
                    "date": pd.to_datetime(r["period"]),
                    "value": float(r["value"])
                }
                for r in records if r.get("value") not in [None, "", "NA"]
            ])

            df = df.sort_values("date").reset_index(drop=True)

            logger.info(f"Fetched {len(df)} data points for {series_id}")
            return df
        else:
            logger.warning(f"Unexpected EIA API response format for {series_id}")
            return None

    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching EIA series {series_id}: {e}")
        return None
    except Exception as e:
        logger.error(f"Error parsing EIA data for {series_id}: {e}")
        return None

def fred_series(series_id: str, api_key: str, days: int = 365) -> Optional[pd.DataFrame]:
    """
    Fetch FRED (Federal Reserve Economic Data) time series.

    Args:
        series_id: FRED series identifier (e.g., 'PCU325211325211' for PPI Plastics)
        api_key: FRED API key
        days: Number of days of historical data to fetch

    Returns:
        DataFrame with columns ['date', 'value'] or None on error
    """
    try:
        url = "https://api.stlouisfed.org/fred/series/observations"

        params = {
            "series_id": series_id,
            "api_key": api_key,
            "file_type": "json",
            "observation_start": (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d"),
            "sort_order": "desc"
        }

        logger.info(f"Fetching FRED series: {series_id}")

        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()

        data = response.json()

        if "observations" in data:
            df = pd.DataFrame([
                {
                    "date": pd.to_datetime(obs["date"]),
                    "value": float(obs["value"])
                }
                for obs in data["observations"]
                if obs.get("value") not in [None, "", ".", "NA"]
            ])

            df = df.sort_values("date").reset_index(drop=True)

            logger.info(f"Fetched {len(df)} data points for {series_id}")
            return df
        else:
            logger.warning(f"Unexpected FRED API response format for {series_id}")
            return None

    except requests.exceptions.RequestException as e:
        logger.error(f"Error fetching FRED series {series_id}: {e}")
        return None
    except Exception as e:
        logger.error(f"Error parsing FRED data for {series_id}: {e}")
        return None

def seven_day_change(df: pd.DataFrame) -> Optional[Tuple[float, float]]:
    """
    Calculate 7-day percentage change from a time series DataFrame.

    Args:
        df: DataFrame with 'date' and 'value' columns, sorted by date

    Returns:
        Tuple of (current_value, percent_change) or None
    """
    if df is None or len(df) < 2:
        return None

    try:
        current = df.iloc[-1]["value"]

        # Find value from ~7 days ago
        current_date = df.iloc[-1]["date"]
        week_ago_date = current_date - pd.Timedelta(days=7)

        # Get closest value to 7 days ago
        past_df = df[df["date"] <= week_ago_date]

        if past_df.empty:
            logger.debug("Not enough historical data for 7-day comparison")
            return (current, None)

        past_value = past_df.iloc[-1]["value"]

        if past_value == 0:
            return (current, None)

        pct_change = ((current / past_value) - 1) * 100.0

        return (current, round(pct_change, 2))

    except Exception as e:
        logger.error(f"Error calculating 7-day change: {e}")
        return None

def fetch_all_markets(eia_api_key: Optional[str] = None,
                      fred_api_key: Optional[str] = None) -> Dict:
    """
    Fetch all configured market indicators.

    Args:
        eia_api_key: EIA API key (or set EIA_API_KEY env var)
        fred_api_key: FRED API key (or set FRED_API_KEY env var)

    Returns:
        Dictionary with market data and 7-day changes
    """
    import os

    eia_key = eia_api_key or os.environ.get("EIA_API_KEY")
    fred_key = fred_api_key or os.environ.get("FRED_API_KEY")

    results = {}

    # Brent Crude Oil
    if eia_key:
        brent_df = eia_series("RBRTE", eia_key)
        if brent_df is not None:
            brent_data = seven_day_change(brent_df)
            if brent_data:
                results["brent_crude"] = {
                    "name": "Brent Crude Oil",
                    "current": f"${brent_data[0]:.2f}/bbl",
                    "delta_7d": brent_data[1],
                    "unit": "USD/barrel"
                }

        # WTI Crude Oil
        wti_df = eia_series("RWTC", eia_key)
        if wti_df is not None:
            wti_data = seven_day_change(wti_df)
            if wti_data:
                results["wti_crude"] = {
                    "name": "WTI Crude Oil",
                    "current": f"${wti_data[0]:.2f}/bbl",
                    "delta_7d": wti_data[1],
                    "unit": "USD/barrel"
                }

    # FRED PPI Plastics
    if fred_key:
        ppi_df = fred_series("PCU325211325211", fred_key)
        if ppi_df is not None:
            ppi_data = seven_day_change(ppi_df)
            if ppi_data:
                results["ppi_plastics"] = {
                    "name": "PPI - Plastics Materials",
                    "current": f"{ppi_data[0]:.1f}",
                    "delta_7d": ppi_data[1],
                    "unit": "Index"
                }

    return results

def format_market_table(markets_data: Dict) -> list:
    """
    Format market data for email template.

    Args:
        markets_data: Dictionary from fetch_all_markets()

    Returns:
        List of dictionaries for template rendering
    """
    rows = []

    for key, data in markets_data.items():
        delta_str = f"{data['delta_7d']:+.2f}%" if data['delta_7d'] is not None else "n/a"

        rows.append({
            "name": data["name"],
            "curr": data["current"],
            "delta": delta_str,
            "note": data["unit"]
        })

    # Add freight indices (placeholder - requires scraping or API)
    rows.append({
        "name": "Ocean Freight (FBX)",
        "curr": "See index",
        "delta": "n/a",
        "note": "Requires Freightos API"
    })

    rows.append({
        "name": "Container Index (WCI)",
        "curr": "See index",
        "delta": "n/a",
        "note": "Requires Drewry data"
    })

    return rows
