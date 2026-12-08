"""US-listed Indian ADRs, suggested during onboarding (SPEC 8.3).

They file 6-K reports instead of 8-Ks (SPEC 9.1). The names here replace the SEC's
capitalized names, and match the names the app's sample data uses.
"""

from __future__ import annotations

INDIAN_ADRS: dict[str, str] = {
    "INFY": "Infosys",
    "HDB": "HDFC Bank",
    "IBN": "ICICI Bank",
    "WIT": "Wipro",
    "RDY": "Dr. Reddy's Laboratories",
    "MMYT": "MakeMyTrip",
}
