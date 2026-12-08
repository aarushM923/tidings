"""ETFs: how the sync tells funds from companies, and popular funds the SEC list leaves out.

The SEC ticker list includes some funds (SPY, DIA, GLD) but not funds that are a series
inside a larger trust, such as QQQ, IWM, VOO and VTI. Those are added from the list below so
users can follow them and the worker can poll SPY and QQQ (SPEC 8.3).
"""

from __future__ import annotations

import re

# Symbol -> (name, exchange). NYSE Arca listings are stored as "NYSE".
POPULAR_ETFS: dict[str, tuple[str, str]] = {
    "SPY": ("SPDR S&P 500 ETF", "NYSE"),
    "QQQ": ("Invesco QQQ Trust", "Nasdaq"),
    "DIA": ("SPDR Dow Jones Industrial Average ETF", "NYSE"),
    "IWM": ("iShares Russell 2000 ETF", "NYSE"),
    "VOO": ("Vanguard S&P 500 ETF", "NYSE"),
    "VTI": ("Vanguard Total Stock Market ETF", "NYSE"),
    "IVV": ("iShares Core S&P 500 ETF", "NYSE"),
    "VUG": ("Vanguard Growth ETF", "NYSE"),
    "VTV": ("Vanguard Value ETF", "NYSE"),
    "VGT": ("Vanguard Information Technology ETF", "NYSE"),
    "VNQ": ("Vanguard Real Estate ETF", "NYSE"),
    "VEA": ("Vanguard FTSE Developed Markets ETF", "NYSE"),
    "VWO": ("Vanguard FTSE Emerging Markets ETF", "NYSE"),
    "BND": ("Vanguard Total Bond Market ETF", "Nasdaq"),
    "AGG": ("iShares Core US Aggregate Bond ETF", "NYSE"),
    "TLT": ("iShares 20+ Year Treasury Bond ETF", "Nasdaq"),
    "EFA": ("iShares MSCI EAFE ETF", "NYSE"),
    "EEM": ("iShares MSCI Emerging Markets ETF", "NYSE"),
    "IEMG": ("iShares Core MSCI Emerging Markets ETF", "NYSE"),
    "IJH": ("iShares Core S&P Mid-Cap ETF", "NYSE"),
    "IJR": ("iShares Core S&P Small-Cap ETF", "NYSE"),
    "INDA": ("iShares MSCI India ETF", "NYSE"),
    "EPI": ("WisdomTree India Earnings Fund", "NYSE"),
    "SOXX": ("iShares Semiconductor ETF", "Nasdaq"),
    "SMH": ("VanEck Semiconductor ETF", "Nasdaq"),
    "XLK": ("Technology Select Sector SPDR Fund", "NYSE"),
    "XLF": ("Financial Select Sector SPDR Fund", "NYSE"),
    "XLE": ("Energy Select Sector SPDR Fund", "NYSE"),
    "XLV": ("Health Care Select Sector SPDR Fund", "NYSE"),
    "XLY": ("Consumer Discretionary Select Sector SPDR Fund", "NYSE"),
    "XLP": ("Consumer Staples Select Sector SPDR Fund", "NYSE"),
    "XLI": ("Industrial Select Sector SPDR Fund", "NYSE"),
    "XLU": ("Utilities Select Sector SPDR Fund", "NYSE"),
    "SCHD": ("Schwab US Dividend Equity ETF", "NYSE"),
    "ARKK": ("ARK Innovation ETF", "NYSE"),
    "GLD": ("SPDR Gold Shares", "NYSE"),
    "IAU": ("iShares Gold Trust", "NYSE"),
    "SLV": ("iShares Silver Trust", "NYSE"),
}

# A name with the word ETF or ETN, or one that starts with a big fund family's brand.
# Fund companies themselves (Invesco Ltd, WisdomTree Inc.) are not matched.
_FUND_NAME = re.compile(r"\b(ETF|ETFS|ETN|ETNS)\b|^(SPDR|ISHARES|PROSHARES)\b", re.IGNORECASE)


def looks_like_fund(name: str) -> bool:
    """True for names like 'SPDR S&P 500 ETF TRUST' or 'abrdn Gold ETF Trust'."""
    return bool(_FUND_NAME.search(name))
