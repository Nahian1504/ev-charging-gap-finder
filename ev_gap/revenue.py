import pandas as pd

from . import config


def scenario(name: str = "Base") -> dict:
    position = {"Low": 2, "Base": 3, "High": 4}[name]
    return {key: row[position] for key, row in config.ASSUMPTIONS.items()}


def add_revenue(zips: pd.DataFrame, a: dict) -> pd.DataFrame:
    df = zips.copy()
    hours_kw = 24 * a["dcfc_avg_kw"]
    public = df["bev_count"] * a["miles_per_day"] * a["kwh_per_mile"] * a["public_share"]
    dcfc = public * a["dcfc_share"]
    level2 = public - dcfc
    df["public_kwh_day"] = public
    df["potential_revenue_day"] = dcfc * a["dcfc_price"] + level2 * a["l2_price"]
    df["dcfc_utilization"] = dcfc / (df["dcfc_ports"] * hours_kw).where(df["dcfc_ports"] > 0)
    df["l2_utilization"] = level2 / (df["l2_ports"] * 24 * a["l2_avg_kw"]).where(df["l2_ports"] > 0)
    served = df["dcfc_ports"] * hours_kw * a["target_util"]
    df["unserved_kwh_day"] = (dcfc - served).clip(lower=0)
    site_capacity = a["new_ports"] * hours_kw
    df["new_site_kwh_day"] = df["unserved_kwh_day"].clip(upper=site_capacity * a["target_util"])
    df["new_site_utilization"] = df["new_site_kwh_day"] / site_capacity
    df["new_site_revenue_day"] = df["new_site_kwh_day"] * a["dcfc_price"]
    df["new_site_revenue_year"] = df["new_site_revenue_day"] * 365
    margin = df["new_site_kwh_day"] * 365 * (a["dcfc_price"] - a["energy_cost"])
    df["new_site_profit_year"] = margin - a["new_ports"] * a["opex_per_port"]
    capex = a["new_ports"] * a["capex_per_port"]
    df["payback_years"] = capex / df["new_site_profit_year"].where(df["new_site_profit_year"] > 0)
    return df
