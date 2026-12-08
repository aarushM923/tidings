"""The portfolio check-up's numbers and sentences (SPEC 19.2). Pure functions, no database.

Value and weight of each holding i (shares times the latest stored close):

    v_i = shares_i * close_i          w_i = v_i / sum_j v_j

Look-through exposure to company c: shares owned directly plus what the user's funds hold,
where h_{f,c} is fund f's weight in c from its latest N-PORT filing:

    E_c = w_c + sum_f w_f * h_{f,c}

Checks, each with its threshold (compared in Decimal, so exactly 20.00% flags):
1. One company: E_c >= 20%.
2. One sector: the same look-through summed by GICS sector >= 40%, shown next to the S&P
   500's weight in that sector (from SPY's latest holdings).
3. Fund overlap: O_{a,b} = sum_c min(h_{a,c}, h_{b,c}) >= 50% for a pair of owned funds.
4. Fund costs: a fund with an expense ratio >= 0.50%; yearly cost = value * ratio.

Findings are ordered by how far past their threshold they are, as a share of the threshold
(24% against 20% is 0.2 past; 52% against 40% is 0.3 past), and at most 5 are shown.

The words follow SPEC 19.5: the number and a neutral comparison only. Never buy, sell,
switch, you should, too much, risky or diversify.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from itertools import combinations
from typing import Any

COMPANY_LIMIT = Decimal("0.20")
SECTOR_LIMIT = Decimal("0.40")
OVERLAP_LIMIT = Decimal("0.50")
FEE_LIMIT = Decimal("0.0050")
MAX_FINDINGS = 5
MIN_HOLDINGS = 2
OTHER_NOTE_ABOVE = Decimal("0.05")  # the screen says how much is unmatched past 5%


@dataclass(frozen=True)
class FundPosition:
    key: str  # the ticker when matched, else "cusip:..." or "name:..." so overlap still works
    symbol: str | None  # the ticker, when the position was matched to one
    pct: Decimal  # fraction of the fund's net assets


@dataclass(frozen=True)
class FundData:
    positions: list[FundPosition]
    other_pct: Decimal  # cash, bonds, derivatives and anything not long equity
    as_of: str | None = None  # "2026-09-30"


@dataclass(frozen=True)
class Inputs:
    shares: dict[str, Decimal]  # symbol -> shares owned (only owned symbols)
    closes: dict[str, Decimal]  # symbol -> latest close
    is_fund: dict[str, bool]
    names: dict[str, str]  # symbol -> short name for sentences ("NVIDIA")
    sectors: dict[str, str]  # company symbol -> GICS sector (S&P 500 members)
    funds: dict[str, FundData]  # owned fund -> its holdings (missing when not found)
    fees: dict[str, Decimal]  # fund -> expense ratio (missing when not found)
    sp500_sectors: dict[str, Decimal]  # sector -> share of the S&P 500


@dataclass(frozen=True)
class Finding:
    kind: str  # company, sector, overlap, fee
    sentence: str
    value: Decimal
    threshold: Decimal
    numbers: dict[str, Any] = field(default_factory=dict)

    @property
    def past(self) -> Decimal:
        """How far past the threshold, as a share of it."""
        return (self.value - self.threshold) / self.threshold


@dataclass(frozen=True)
class FundRow:
    symbol: str
    value: Decimal
    expense_ratio: Decimal | None
    yearly_cost: Decimal | None


@dataclass(frozen=True)
class Result:
    total_value: Decimal
    findings: list[Finding]
    funds: list[FundRow]
    other_pct: Decimal
    exposures: dict[str, Decimal]  # company -> E_c, for checks and tests
    sector_shares: dict[str, Decimal]
    overlaps: dict[tuple[str, str], Decimal]
    fund_holdings_as_of: str | None
    enough: bool  # at least 2 owned holdings with a price


# --- Formatting -------------------------------------------------------------------------


def whole_pct(fraction: Decimal) -> int:
    """0.2449 -> 24 (half up, so 0.245 -> 25)."""
    return int((fraction * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def split_round(total: Decimal, parts: list[Decimal]) -> list[int]:
    """Whole percents for the parts that add up to the rounded total (largest remainder),
    so "24%: 15% ... and 9% ..." always adds up."""
    target = whole_pct(total)
    exact = [p * 100 for p in parts]
    floors = [int(x) for x in exact]
    short = target - sum(floors)
    order = sorted(range(len(parts)), key=lambda i: exact[i] - floors[i], reverse=True)
    for i in order[: max(short, 0)]:
        floors[i] += 1
    return floors


def two_dp_pct(fraction: Decimal) -> str:
    """0.0075 -> "0.75%"."""
    return f"{(fraction * 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)}%"


def dollars(value: Decimal) -> str:
    """15000.4 -> "$15,000"."""
    return f"${int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP)):,}"


def join_words(words: list[str]) -> str:
    if len(words) <= 1:
        return "".join(words)
    return ", ".join(words[:-1]) + " and " + words[-1]


# --- The checks ---------------------------------------------------------------------------


def overlap(a: FundData, b: FundData) -> Decimal:
    """O_{a,b} = sum over companies of the smaller weight."""
    wa: dict[str, Decimal] = {}
    for p in a.positions:
        wa[p.key] = wa.get(p.key, Decimal(0)) + p.pct
    wb: dict[str, Decimal] = {}
    for p in b.positions:
        wb[p.key] = wb.get(p.key, Decimal(0)) + p.pct
    return sum((min(wa[k], wb[k]) for k in wa.keys() & wb.keys()), Decimal(0))


def compute(x: Inputs) -> Result:
    values = {s: n * x.closes[s] for s, n in x.shares.items() if s in x.closes}
    total = sum(values.values(), Decimal(0))
    enough = len(values) >= MIN_HOLDINGS and total > 0
    if not enough:
        return Result(total, [], [], Decimal(0), {}, {}, {}, None, False)
    w = {s: v / total for s, v in values.items()}
    funds = [s for s in w if x.is_fund.get(s)]

    # Look-through exposure: direct shares plus each fund's slice, kept apart for the words.
    direct: dict[str, Decimal] = {s: w[s] for s in w if not x.is_fund.get(s)}
    through: dict[str, dict[str, Decimal]] = {}  # company -> fund -> share of the money
    other = Decimal(0)
    for f in funds:
        data = x.funds.get(f)
        if data is None:
            other += w[f]  # no holdings found: the whole fund counts as Other
            continue
        other += w[f] * data.other_pct
        for p in data.positions:
            if p.symbol is None:
                other += w[f] * p.pct  # unmatched positions count as Other, not dropped
                continue
            slot = through.setdefault(p.symbol, {})
            slot[f] = slot.get(f, Decimal(0)) + w[f] * p.pct
    companies = set(direct) | set(through)
    exposure = {
        c: direct.get(c, Decimal(0)) + sum(through.get(c, {}).values(), Decimal(0))
        for c in companies
    }

    findings: list[Finding] = []
    for c, e in exposure.items():
        if e < COMPANY_LIMIT:
            continue
        own = direct.get(c, Decimal(0))
        via = through.get(c, {})
        via_total = sum(via.values(), Decimal(0))
        name = x.names.get(c, c)
        fund_names = join_words(sorted(via))
        if own > 0 and via_total > 0:
            own_pct, via_pct = split_round(e, [own, via_total])
            text = (
                f"{name} is {whole_pct(e)}% of your money: {own_pct}% from shares you own and "
                f"{via_pct}% through {fund_names}."
            )
        elif own > 0:
            text = f"{name} is {whole_pct(e)}% of your money, all from shares you own."
        else:
            text = f"{name} is {whole_pct(e)}% of your money, all through {fund_names}."
        findings.append(Finding("company", text, e, COMPANY_LIMIT, {"symbol": c}))

    sector_shares: dict[str, Decimal] = {}
    for c, e in exposure.items():
        sector = x.sectors.get(c)
        if sector:
            sector_shares[sector] = sector_shares.get(sector, Decimal(0)) + e
    for sector, share in sector_shares.items():
        if share < SECTOR_LIMIT:
            continue
        text = f"{sector} is {whole_pct(share)}% of your money."
        index = x.sp500_sectors.get(sector)
        if index is not None:
            text += f" The S&P 500 is {whole_pct(index)}% {sector.lower()}."
        findings.append(Finding("sector", text, share, SECTOR_LIMIT, {"sector": sector}))

    overlaps: dict[tuple[str, str], Decimal] = {}
    for a, b in combinations(sorted(funds), 2):
        if a in x.funds and b in x.funds:
            o = overlap(x.funds[a], x.funds[b])
            overlaps[(a, b)] = o
            if o >= OVERLAP_LIMIT:
                text = f"{a} and {b} hold {whole_pct(o)}% the same companies at the same weights."
                findings.append(Finding("overlap", text, o, OVERLAP_LIMIT, {"funds": [a, b]}))

    rows: list[FundRow] = []
    for f in sorted(funds):
        ratio = x.fees.get(f)
        cost = values[f] * ratio if ratio is not None else None
        rows.append(FundRow(f, values[f], ratio, cost))
        if ratio is not None and cost is not None and ratio >= FEE_LIMIT:
            text = (
                f"{f} charges {two_dp_pct(ratio)} a year, about {dollars(cost)} on your "
                f"{dollars(values[f])}."
            )
            findings.append(Finding("fee", text, ratio, FEE_LIMIT, {"symbol": f}))

    findings.sort(key=lambda fd: fd.past, reverse=True)
    dates = [d.as_of for f in funds if (d := x.funds.get(f)) and d.as_of]
    return Result(
        total_value=total,
        findings=findings[:MAX_FINDINGS],
        funds=rows,
        other_pct=other,
        exposures=exposure,
        sector_shares=sector_shares,
        overlaps=overlaps,
        fund_holdings_as_of=min(dates) if dates else None,
        enough=True,
    )


def sp500_sectors(spy: FundData, sectors: dict[str, str]) -> dict[str, Decimal]:
    """Each sector's share of the S&P 500, from SPY's matched positions that have a sector,
    scaled so they add up to 100%."""
    by_sector: dict[str, Decimal] = {}
    for p in spy.positions:
        sector = sectors.get(p.symbol or "")
        if sector:
            by_sector[sector] = by_sector.get(sector, Decimal(0)) + p.pct
    known = sum(by_sector.values(), Decimal(0))
    return {s: v / known for s, v in by_sector.items()} if known else {}
