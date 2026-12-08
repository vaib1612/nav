"""Single source of truth for the five tracked HDFC Mutual Fund schemes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class FundConfig:
    """Configuration for one tracked mutual fund scheme."""

    key: str
    display_name: str
    scheme_code: str
    official_name: str
    aliases: Tuple[str, ...]
    groww_url: str


# Fixed display & comparison order (never ranked).
TRACKED_FUNDS: Tuple[FundConfig, ...] = (
    FundConfig(
        key="hdfc_defence",
        display_name="HDFC Defence",
        scheme_code="151750",
        official_name="HDFC Defence Fund - Direct Plan - Growth Option",
        aliases=("defence", "defense"),
        groww_url="https://groww.in/mutual-funds/hdfc-defence-fund-direct-growth",
    ),
    FundConfig(
        key="hdfc_flexi_cap",
        display_name="HDFC Flexi Cap",
        scheme_code="118955",
        official_name="HDFC Flexi Cap Fund - Direct Plan - Growth Option",
        aliases=("flexi cap", "flexicap", "equity fund"),
        groww_url="https://groww.in/mutual-funds/hdfc-flexi-cap-fund-direct-growth",
    ),
    FundConfig(
        key="hdfc_mid_cap",
        display_name="HDFC Mid Cap",
        scheme_code="118989",
        official_name="HDFC Mid Cap Fund - Direct Plan - Growth Option",
        aliases=("mid cap", "midcap"),
        groww_url="https://groww.in/mutual-funds/hdfc-mid-cap-opportunities-fund-direct-growth",
    ),
    FundConfig(
        key="hdfc_short_term",
        display_name="HDFC Short Term",
        scheme_code="119016",
        official_name="HDFC Short Term Fund - Direct Plan - Growth Option",
        aliases=("short term", "debt"),
        groww_url="https://groww.in/mutual-funds/hdfc-short-term-debt-fund-direct-growth",
    ),
    FundConfig(
        key="hdfc_small_cap",
        display_name="HDFC Small Cap",
        scheme_code="130503",
        official_name="HDFC Small Cap Fund - Direct Plan - Growth Option",
        aliases=("small cap", "smallcap"),
        groww_url="https://groww.in/mutual-funds/hdfc-small-cap-fund-direct-growth",
    ),
)

DISCLAIMER = "Past performance doesn't guarantee future returns."
