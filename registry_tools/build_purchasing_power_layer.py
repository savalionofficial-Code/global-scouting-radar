#!/usr/bin/env python3
"""
Global Scouting Radar -- Regional After-Tax Purchasing Power Layer Builder
==========================================================================
Builds data/regional_purchasing_power.geojson covering all 17 countries across
the radar's 21 leagues (GB, DE, ES, IT, FR, NL, BE, PT, DK, SE, CH, US, CA,
AU, NZ, JP, BR) using open boundary datasets:
  - Eurostat GISCO NUTS 2021 (1:20M, EPSG:4326): Level-1 (UK) & Level-2 (EU+CH)
  - Natural Earth 10m Admin-1 (US, CA, AU, NZ, JP, BR), pure-Python simplified.
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_PATH = PROJECT_ROOT / "data" / "regional_purchasing_power.geojson"

GISCO_LEVL1_URL = (
    "https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/"
    "NUTS_RG_20M_2021_4326_LEVL_1.geojson"
)
GISCO_LEVL2_URL = (
    "https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/"
    "NUTS_RG_20M_2021_4326_LEVL_2.geojson"
)
NE_ADMIN1_URL = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/"
    "geojson/ne_10m_admin_1_states_provinces.geojson"
)

EU_LEVL2_COUNTRIES = {"DE", "ES", "IT", "FR", "NL", "BE", "PT", "DK", "SE", "CH"}
NE_ADMIN1_COUNTRIES = {"US", "CA", "AU", "NZ", "JP", "BR"}

FX_TO_GBP: dict[str, float] = {
    "GBP": 1.0000,
    "EUR": 0.8450,
    "CHF": 0.8950,
    "DKK": 0.1133,
    "SEK": 0.0750,
    "USD": 0.7850,
    "CAD": 0.5650,
    "AUD": 0.5100,
    "NZD": 0.4650,
    "JPY": 0.0052,
    "BRL": 0.1380,
}

COUNTRY_META: dict[str, dict[str, Any]] = {
    "GB": {"name": "United Kingdom", "currency": "GBP", "median_gross": 40911, "col": 100.0},
    "DE": {"name": "Germany", "currency": "EUR", "median_gross": 46500, "col": 97.0},
    "ES": {"name": "Spain", "currency": "EUR", "median_gross": 29500, "col": 78.0},
    "IT": {"name": "Italy", "currency": "EUR", "median_gross": 32500, "col": 84.0},
    "FR": {"name": "France", "currency": "EUR", "median_gross": 38500, "col": 96.0},
    "NL": {"name": "Netherlands", "currency": "EUR", "median_gross": 46500, "col": 106.0},
    "BE": {"name": "Belgium", "currency": "EUR", "median_gross": 45500, "col": 99.0},
    "PT": {"name": "Portugal", "currency": "EUR", "median_gross": 21500, "col": 71.0},
    "DK": {"name": "Denmark", "currency": "DKK", "median_gross": 495000, "col": 119.0},
    "SE": {"name": "Sweden", "currency": "SEK", "median_gross": 468000, "col": 98.0},
    "CH": {"name": "Switzerland", "currency": "CHF", "median_gross": 84000, "col": 152.0},
    "US": {"name": "United States", "currency": "USD", "median_gross": 62500, "col": 106.0},
    "CA": {"name": "Canada", "currency": "CAD", "median_gross": 68500, "col": 97.0},
    "AU": {"name": "Australia", "currency": "AUD", "median_gross": 89000, "col": 104.0},
    "NZ": {"name": "New Zealand", "currency": "NZD", "median_gross": 74000, "col": 96.0},
    "JP": {"name": "Japan", "currency": "JPY", "median_gross": 4850000, "col": 79.0},
    "BR": {"name": "Brazil", "currency": "BRL", "median_gross": 46000, "col": 48.0},
}

UK_ITL1_DATA: dict[str, tuple[float, float, float]] = {
    "UKC": (35600, 88.0, 0.0),
    "UKD": (38400, 94.0, 0.0),
    "UKE": (37200, 92.0, 0.0),
    "UKF": (37800, 93.0, 0.0),
    "UKG": (38500, 95.0, 0.0),
    "UKH": (40800, 104.0, 0.0),
    "UKI": (51200, 128.0, 0.0),
    "UKJ": (43500, 111.0, 0.0),
    "UKK": (38900, 99.0, 0.0),
    "UKL": (36400, 90.0, 0.0),
    "UKM": (40200, 95.0, 1.0),
    "UKN": (36900, 89.0, 0.0),
}

EU_NUTS2_OVERRIDES: dict[str, tuple[float, float, float]] = {
    "DE21": (1.17, 113.0, 0.0), "DE60": (1.13, 108.0, 0.0), "DE71": (1.14, 107.0, 0.0),
    "DE11": (1.13, 105.0, 0.0), "DE12": (1.09, 102.0, 0.0), "DE13": (1.04, 101.0, 0.0),
    "DEA1": (1.04, 99.0, 0.0),  "DEA2": (1.05, 101.0, 0.0), "DEA5": (0.98, 94.0, 0.0),
    "DE30": (1.01, 103.0, 0.0), "DE50": (0.99, 96.0, 0.0),  "DE92": (1.00, 96.0, 0.0),
    "DED5": (0.87, 89.0, 0.0),  "DED2": (0.85, 88.0, 0.0),  "DE40": (0.84, 87.0, 0.0),
    "DEF0": (0.93, 94.0, 0.0),  "DEB3": (1.03, 98.0, 0.0),  "DEC0": (0.95, 92.0, 0.0),
    "DE27": (1.04, 100.0, 0.0),
    "ES30": (1.20, 91.0, 0.0),  "ES51": (1.12, 88.0, 0.0),  "ES21": (1.16, 86.0, 0.0),
    "ES22": (1.08, 81.0, 0.0),  "ES52": (0.95, 77.0, 0.0),  "ES61": (0.88, 72.0, 0.0),
    "ES11": (0.92, 74.0, 0.0),  "ES13": (0.94, 75.0, 0.0),
    "ITC4": (1.18, 96.0, 0.0),  "ITH5": (1.10, 88.0, 0.0),  "ITC1": (1.06, 86.0, 0.0),
    "ITH3": (1.06, 87.0, 0.0),  "ITI4": (1.07, 90.0, 0.0),  "ITI1": (1.03, 86.0, 0.0),
    "ITC3": (1.02, 85.0, 0.0),  "ITH4": (1.04, 84.0, 0.0),  "ITF3": (0.83, 73.0, 0.0),
    "ITF4": (0.82, 72.0, 0.0),  "ITG2": (0.84, 74.0, 0.0),
    "FR10": (1.28, 114.0, 0.0), "FRK2": (1.02, 97.0, 0.0),  "FRL0": (1.00, 100.0, 0.0),
    "FRJ2": (0.98, 93.0, 0.0),  "FRF1": (0.97, 93.0, 0.0),  "FRE1": (0.92, 89.0, 0.0),
    "FRH0": (0.94, 91.0, 0.0),  "FRG0": (0.95, 92.0, 0.0),  "FRD2": (0.93, 90.0, 0.0),
    "FRC1": (0.91, 88.0, 0.0),  "FRF2": (0.90, 88.0, 0.0),
    "NL32": (1.12, 116.0, 0.0), "NL31": (1.09, 112.0, 0.0), "NL33": (1.04, 107.0, 0.0),
    "NL41": (1.02, 103.0, 0.0), "NL22": (0.97, 100.0, 0.0), "NL21": (0.95, 97.0, 0.0),
    "NL11": (0.92, 95.0, 0.0),  "NL12": (0.91, 94.0, 0.0),  "NL42": (0.94, 96.0, 0.0),
    "BE10": (1.12, 109.0, 0.0), "BE21": (1.06, 102.0, 0.0), "BE23": (1.02, 99.0, 0.0),
    "BE25": (0.99, 97.0, 0.0),  "BE24": (1.05, 102.0, 0.0), "BE22": (0.97, 95.0, 0.0),
    "BE33": (0.94, 93.0, 0.0),  "BE32": (0.91, 90.0, 0.0),
    "PT17": (1.22, 83.0, 0.0),  "PT11": (0.95, 70.0, 0.0),  "PT16": (0.91, 67.0, 0.0),
    "PT20": (0.89, 68.0, 0.0),  "PT30": (0.93, 71.0, 0.0),
    "DK01": (1.13, 130.0, 0.0), "DK04": (0.97, 114.0, 0.0), "DK03": (0.94, 111.0, 0.0),
    "DK05": (0.92, 108.0, 0.0),
    "SE11": (1.15, 110.0, 0.0), "SE23": (1.01, 98.0, 0.0),  "SE22": (0.98, 96.0, 0.0),
    "SE12": (0.96, 94.0, 0.0),  "SE21": (0.93, 91.0, 0.0),
    "CH04": (1.12, 166.0, 0.88), "CH01": (1.07, 162.0, 1.24), "CH03": (1.05, 152.0, 1.05),
    "CH06": (1.04, 150.0, 0.78), "CH02": (0.98, 147.0, 1.12), "CH05": (0.97, 144.0, 0.96),
    "CH07": (0.88, 138.0, 0.94),
}

US_STATE_DATA: dict[str, tuple[float, float, float]] = {
    "AL": (52500, 91.0, 0.042), "AK": (68500, 108.0, 0.000), "AZ": (60500, 104.0, 0.025),
    "AR": (50500, 89.0, 0.038), "CA": (74500, 125.0, 0.075), "CO": (69500, 110.0, 0.044),
    "CT": (72500, 113.0, 0.052), "DE": (63500, 103.0, 0.052), "DC": (89500, 122.0, 0.068),
    "FL": (57500, 107.0, 0.000), "GA": (59500, 101.0, 0.051), "HI": (66500, 121.0, 0.072),
    "ID": (56500, 99.0, 0.054),  "IL": (65500, 103.0, 0.0495), "IN": (56500, 94.0, 0.0305),
    "IA": (56500, 92.0, 0.038),  "KS": (56000, 93.0, 0.049),  "KY": (53500, 92.0, 0.040),
    "LA": (52000, 93.0, 0.030),  "ME": (58500, 104.0, 0.058), "MD": (73500, 112.0, 0.062),
    "MA": (77500, 118.0, 0.050), "MI": (59500, 96.0, 0.0425), "MN": (66500, 101.0, 0.064),
    "MS": (48000, 88.0, 0.040),  "MO": (57500, 94.0, 0.045),  "MT": (55500, 99.0, 0.052),
    "NE": (57500, 94.0, 0.048),  "NV": (57500, 103.0, 0.000), "NH": (67500, 110.0, 0.000),
    "NJ": (73500, 117.0, 0.054), "NM": (53500, 95.0, 0.045),  "NY": (73000, 118.0, 0.068),
    "NC": (59500, 98.0, 0.0425), "ND": (59500, 93.0, 0.015),  "OH": (58500, 94.0, 0.032),
    "OK": (53500, 91.0, 0.044),  "OR": (65500, 111.0, 0.082), "PA": (61500, 100.0, 0.0307),
    "RI": (64500, 109.0, 0.045), "SC": (54500, 96.0, 0.048),  "SD": (54500, 93.0, 0.000),
    "TN": (56500, 96.0, 0.000),  "TX": (60500, 101.0, 0.000), "UT": (62500, 103.0, 0.0455),
    "VT": (61500, 106.0, 0.058), "VA": (69500, 107.0, 0.052), "WA": (74500, 115.0, 0.000),
    "WV": (50500, 90.0, 0.045),  "WI": (60500, 96.0, 0.050),  "WY": (59500, 97.0, 0.000),
}

OTHER_ADMIN1_DATA: dict[str, dict[str, tuple[float, float, float]]] = {
    "CA": {
        "ON": (72000, 104.0, 0.072), "BC": (70500, 108.0, 0.068), "QC": (65500, 91.0, 0.125),
        "AB": (75000, 95.0, 0.085),  "MB": (62000, 89.0, 0.105),  "SK": (65000, 90.0, 0.095),
        "NS": (60500, 93.0, 0.115),
    },
    "AU": {
        "NSW": (93500, 112.0, 0.0), "VIC": (89500, 104.0, 0.0), "QLD": (86000, 100.0, 0.0),
        "WA":  (92500, 101.0, 0.0), "SA":  (82500, 95.0, 0.0),  "ACT": (101000, 106.0, 0.0),
        "TAS": (79000, 93.0, 0.0),
    },
    "NZ": {
        "AUK": (79000, 103.0, 0.0), "WGN": (79500, 99.0, 0.0), "CAN": (72000, 92.0, 0.0),
    },
    "JP": {
        "13": (5750000, 92.0, 0.0), "14": (5250000, 86.0, 0.0), "27": (5050000, 81.0, 0.0),
        "23": (5100000, 80.0, 0.0), "28": (4850000, 79.0, 0.0), "11": (4950000, 82.0, 0.0),
        "12": (4900000, 81.0, 0.0), "26": (4750000, 79.0, 0.0), "34": (4650000, 76.0, 0.0),
        "40": (4550000, 76.0, 0.0), "22": (4700000, 77.0, 0.0), "08": (4700000, 76.0, 0.0),
        "33": (4450000, 74.0, 0.0), "42": (4150000, 72.0, 0.0),
    },
    "BR": {
        "SP": (59000, 58.0, 0.0), "RJ": (54000, 56.0, 0.0), "DF": (72000, 60.0, 0.0),
        "PR": (51000, 50.0, 0.0), "RS": (50500, 50.0, 0.0), "SC": (52000, 51.0, 0.0),
        "MG": (45500, 47.0, 0.0), "BA": (36500, 44.0, 0.0), "PA": (35000, 43.0, 0.0),
    },
}


def _prog_tax(income: float, brackets: list[tuple[float, float]]) -> float:
    tax = 0.0
    prev = 0.0
    for limit, rate in brackets:
        if income <= prev:
            break
        taxable = min(income, limit) - prev
        if taxable > 0:
            tax += taxable * rate
        prev = limit
    return tax


def compute_after_tax_local(country: str, gross: float, sub_tax: float = 0.0) -> tuple[float, float]:
    g = max(0.0, float(gross))
    if g <= 0:
        return 0.0, 0.0

    if country == "GB":
        pa = 12570.0
        if g > 100000.0:
            pa = max(0.0, pa - (g - 100000.0) * 0.5)
        taxable = max(0.0, g - pa)
        if sub_tax >= 0.5:
            it = _prog_tax(taxable, [(2306.0, 0.19), (13991.0, 0.20), (31092.0, 0.21), (62430.0, 0.42), (112570.0, 0.45), (math.inf, 0.48)])
        else:
            it = _prog_tax(taxable, [(37700.0, 0.20), (112570.0, 0.40), (math.inf, 0.45)])
        ni = 0.0
        if g > 12570.0:
            ni += (min(g, 50270.0) - 12570.0) * 0.08
        if g > 50270.0:
            ni += (g - 50270.0) * 0.02
        total_tax = it + ni
    elif country == "DE":
        sv = min(g, 66150.0) * 0.102 + min(g, 96600.0) * 0.106
        taxable = max(0.0, g - sv * 0.72 - 1230.0)
        it = _prog_tax(taxable, [(12096.0, 0.0), (17443.0, 0.19), (68480.0, 0.31), (277825.0, 0.42), (math.inf, 0.45)])
        total_tax = sv + it
    elif country == "ES":
        ss = min(g, 58900.0) * 0.0648
        taxable = max(0.0, g - ss - 2000.0)
        it = _prog_tax(taxable, [(12450.0, 0.19), (20200.0, 0.24), (35200.0, 0.30), (60000.0, 0.37), (300000.0, 0.45), (math.inf, 0.47)])
        total_tax = ss + max(0.0, it - 1050.0)
    elif country == "IT":
        inps = g * 0.0919
        taxable = max(0.0, g - inps)
        it = _prog_tax(taxable, [(28000.0, 0.23), (50000.0, 0.35), (math.inf, 0.43)])
        credit = 1955.0 if taxable <= 15000 else (max(0.0, 1910.0 * (50000.0 - taxable) / 35000.0) if taxable < 50000 else 0.0)
        total_tax = inps + max(0.0, it - credit) + taxable * 0.02
    elif country == "FR":
        cotis = g * 0.22
        net_imposable = max(0.0, (g - cotis * 0.87) * 0.90)
        ir = _prog_tax(net_imposable, [(11497.0, 0.0), (29315.0, 0.11), (83823.0, 0.30), (180294.0, 0.41), (math.inf, 0.45)])
        total_tax = cotis + ir
    elif country == "NL":
        box1 = _prog_tax(g, [(38441.0, 0.3582), (76817.0, 0.3748), (math.inf, 0.4950)])
        ahk = max(0.0, 3068.0 - max(0.0, g - 28406.0) * 0.06337)
        ak = min(5599.0, g * 0.12) if g <= 43071.0 else max(0.0, 5599.0 - (g - 43071.0) * 0.0651)
        total_tax = max(0.0, box1 - ahk - ak)
    elif country == "BE":
        onss = g * 0.1307
        prof_ded = min(5930.0, (g - onss) * 0.30)
        taxable = max(0.0, g - onss - prof_ded)
        ipp = _prog_tax(taxable, [(16320.0, 0.25), (28800.0, 0.40), (49840.0, 0.45), (math.inf, 0.50)])
        ipp = max(0.0, ipp - 10910.0 * 0.25)
        total_tax = onss + ipp + ipp * 0.07
    elif country == "PT":
        ss = g * 0.11
        taxable = max(0.0, g - max(4350.0, ss))
        irs = _prog_tax(taxable, [(8059.0, 0.13), (12160.0, 0.165), (17233.0, 0.22), (22306.0, 0.25), (28400.0, 0.32), (41629.0, 0.355), (83696.0, 0.45), (math.inf, 0.48)])
        total_tax = ss + irs
    elif country == "DK":
        am = g * 0.08
        rem = g - am
        total_tax = am + max(0.0, rem - 51600.0) * 0.371 + max(0.0, rem - 611800.0) * 0.15
    elif country == "SE":
        muni = max(0.0, g - 24200.0) * 0.324
        state = max(0.0, g - 643100.0) * 0.20
        credit = min(38000.0, g * 0.082)
        total_tax = max(0.0, muni + state - credit)
    elif country == "CH":
        soc = g * 0.064 + g * 0.05
        taxable = max(0.0, g - soc - 4000.0)
        fed = _prog_tax(taxable, [(17800.0, 0.0), (31600.0, 0.0077), (55200.0, 0.0264), (103600.0, 0.066), (176000.0, 0.11), (math.inf, 0.115)])
        canton_factor = sub_tax if sub_tax > 0.2 else 1.0
        canton = _prog_tax(taxable, [(15000.0, 0.02), (40000.0, 0.075), (85000.0, 0.125), (150000.0, 0.165), (math.inf, 0.195)]) * canton_factor
        total_tax = soc + fed + canton
    elif country == "US":
        fica = min(g, 176100.0) * 0.062 + g * 0.0145 + max(0.0, g - 200000.0) * 0.009
        fed = _prog_tax(max(0.0, g - 15000.0), [(11925.0, 0.10), (48475.0, 0.12), (103350.0, 0.22), (197300.0, 0.24), (250525.0, 0.32), (626350.0, 0.35), (math.inf, 0.37)])
        total_tax = fica + fed + max(0.0, g - 5000.0) * max(0.0, sub_tax)
    elif country == "CA":
        cpp_ei = min(max(0.0, g - 3500.0), 67800.0) * 0.0595 + min(g, 65700.0) * 0.0164
        fed = _prog_tax(max(0.0, g - 16129.0), [(57375.0, 0.15), (114750.0, 0.205), (177882.0, 0.26), (253414.0, 0.29), (math.inf, 0.33)])
        total_tax = cpp_ei + fed + max(0.0, g - 12000.0) * (sub_tax if sub_tax > 0 else 0.08)
    elif country == "AU":
        it = _prog_tax(g, [(18200.0, 0.0), (45000.0, 0.16), (135000.0, 0.30), (190000.0, 0.37), (math.inf, 0.45)])
        total_tax = it + (g * 0.02 if g > 26000.0 else 0.0)
    elif country == "NZ":
        it = _prog_tax(g, [(15600.0, 0.105), (53500.0, 0.175), (78100.0, 0.30), (180000.0, 0.33), (math.inf, 0.39)])
        total_tax = it + min(g, 142283.0) * 0.016
    elif country == "JP":
        shakai = g * 0.15
        emp_ded = min(1950000.0, max(550000.0, g * 0.20 + 440000.0))
        taxable = max(0.0, g - shakai - emp_ded - 480000.0)
        nat = _prog_tax(taxable, [(1950000.0, 0.05), (3300000.0, 0.10), (6950000.0, 0.20), (9000000.0, 0.23), (18000000.0, 0.33), (math.inf, 0.40)]) * 1.021
        total_tax = shakai + nat + taxable * 0.10
    elif country == "BR":
        inss = min(g, 97800.0) * 0.11
        taxable = max(0.0, g - inss)
        irpf = _prog_tax(taxable, [(27110.0, 0.0), (33920.0, 0.075), (45012.0, 0.15), (55976.0, 0.225), (math.inf, 0.275)])
        total_tax = inss + irpf
    else:
        total_tax = g * 0.25

    net = max(0.0, g - total_tax)
    return net, (total_tax / g) * 100.0


_UK_BASE_NET_GBP, _ = compute_after_tax_local("GB", COUNTRY_META["GB"]["median_gross"], 0.0)


def _perp_dist(pt: list[float], a: list[float], b: list[float]) -> float:
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    if dx == 0.0 and dy == 0.0:
        return math.hypot(pt[0] - a[0], pt[1] - a[1])
    t = max(0.0, min(1.0, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(pt[0] - (a[0] + t * dx), pt[1] - (a[1] + t * dy))


def _dp_simplify(pts: list[list[float]], tol: float) -> list[list[float]]:
    if len(pts) <= 4 or tol <= 0:
        return pts
    keep = [False] * len(pts)
    keep[0] = True
    keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        lo, hi = stack.pop()
        max_d = -1.0
        idx = -1
        a, b = pts[lo], pts[hi]
        for i in range(lo + 1, hi):
            d = _perp_dist(pts[i], a, b)
            if d > max_d:
                max_d = d
                idx = i
        if max_d > tol and idx != -1:
            keep[idx] = True
            stack.append((lo, idx))
            stack.append((idx, hi))
    return [p for p, k in zip(pts, keep) if k]


def _simplify_ring(ring: list[list[float]], tol: float) -> list[list[float]] | None:
    if len(ring) < 4:
        return None
    pts = ring[:-1] if ring[0] == ring[-1] else ring
    if tol > 0 and len(pts) > 8:
        pts = _dp_simplify(pts, tol)
    rounded = [[round(p[0], 3), round(p[1], 3)] for p in pts]
    dedup = [rounded[0]]
    for p in rounded[1:]:
        if p != dedup[-1]:
            dedup.append(p)
    if len(dedup) < 3:
        return None
    dedup.append(dedup[0])
    return dedup


def simplify_geometry(geom: dict[str, Any], tol: float) -> dict[str, Any] | None:
    gtype = geom.get("type")
    coords = geom.get("coordinates")
    if gtype == "Polygon":
        out_rings = []
        for idx, ring in enumerate(coords):
            sr = _simplify_ring(ring, tol)
            if sr is None:
                if idx == 0:
                    return None
                continue
            out_rings.append(sr)
        return {"type": "Polygon", "coordinates": out_rings} if out_rings else None
    if gtype == "MultiPolygon":
        out_polys = []
        for poly in coords:
            out_rings = []
            for idx, ring in enumerate(poly):
                sr = _simplify_ring(ring, tol)
                if sr is None:
                    if idx == 0:
                        out_rings = []
                        break
                    continue
                out_rings.append(sr)
            if out_rings:
                out_polys.append(out_rings)
        if not out_polys:
            return None
        if len(out_polys) == 1:
            return {"type": "Polygon", "coordinates": out_polys[0]}
        return {"type": "MultiPolygon", "coordinates": out_polys}
    return None


def build_feature_props(
    region_id: str,
    region_name: str,
    country_code: str,
    gross_override: float | None,
    col_override: float | None,
    sub_tax: float = 0.0,
) -> dict[str, Any]:
    meta = COUNTRY_META[country_code]
    cur = meta["currency"]
    fx_gbp = FX_TO_GBP[cur]
    fx_eur = fx_gbp / FX_TO_GBP["EUR"]
    fx_usd = fx_gbp / FX_TO_GBP["USD"]

    base_gross = float(meta["median_gross"])
    if gross_override is None:
        med_gross = base_gross
    elif gross_override > 5.0:
        med_gross = float(gross_override)
    else:
        med_gross = base_gross * float(gross_override)

    col_idx = float(col_override) if col_override is not None else float(meta["col"])
    med_net_local, eff_tax_pct = compute_after_tax_local(country_code, med_gross, sub_tax)
    med_net_gbp = med_net_local * fx_gbp
    real_net_gbp = med_net_gbp / (col_idx / 100.0)
    net_ppp_index = (real_net_gbp / _UK_BASE_NET_GBP) * 100.0

    return {
        "region_id": region_id,
        "region_name": region_name,
        "country_code": country_code,
        "country_name": meta["name"],
        "currency": cur,
        "fx_to_gbp": round(fx_gbp, 5),
        "fx_to_eur": round(fx_eur, 5),
        "fx_to_usd": round(fx_usd, 5),
        "median_gross_local": round(med_gross),
        "median_net_local": round(med_net_local),
        "median_net_monthly_local": round(med_net_local / 12.0),
        "median_net_gbp": round(med_net_gbp),
        "median_net_monthly_gbp": round(med_net_gbp / 12.0),
        "eff_tax_rate_pct": round(eff_tax_pct, 1),
        "col_index": round(col_idx, 1),
        "net_ppp_index": round(net_ppp_index, 1),
        "sub_tax": round(sub_tax, 4),
    }


def _download_json(url: str, label: str) -> dict[str, Any]:
    print(f"Downloading {label} ...")
    r = requests.get(url, timeout=90, headers={"User-Agent": "GlobalScoutingRadar/1.0"})
    r.raise_for_status()
    return r.json()


def build_layer(out_path: Path) -> None:
    features: list[dict[str, Any]] = []

    nuts1 = _download_json(GISCO_LEVL1_URL, "Eurostat GISCO NUTS-2021 Level-1 (UK ITL1)")
    uk_count = 0
    for feat in nuts1.get("features", []):
        props = feat.get("properties") or {}
        if props.get("CNTR_CODE") != "UK":
            continue
        nid = props.get("NUTS_ID", "")
        name = props.get("NAME_LATN") or props.get("NUTS_NAME") or nid
        geom = simplify_geometry(feat.get("geometry") or {}, tol=0.025)
        if not geom:
            continue
        g_val, col_val, stax = UK_ITL1_DATA.get(nid, (40911.0, 100.0, 0.0))
        features.append({"type": "Feature", "properties": build_feature_props(nid, name, "GB", g_val, col_val, stax), "geometry": geom})
        uk_count += 1
    print(f"  + Added {uk_count} UK ITL1 regions.")

    nuts2 = _download_json(GISCO_LEVL2_URL, "Eurostat GISCO NUTS-2021 Level-2 (EU + CH)")
    eu_count = 0
    for feat in nuts2.get("features", []):
        props = feat.get("properties") or {}
        cntr = props.get("CNTR_CODE") or ""
        if cntr not in EU_LEVL2_COUNTRIES:
            continue
        nid = props.get("NUTS_ID", "")
        if nid.startswith("FRY"):
            continue
        name = props.get("NAME_LATN") or props.get("NUTS_NAME") or nid
        geom = simplify_geometry(feat.get("geometry") or {}, tol=0.025)
        if not geom:
            continue
        ov = EU_NUTS2_OVERRIDES.get(nid)
        g_val, col_val, stax = ov if ov else (None, None, 0.0)
        features.append({"type": "Feature", "properties": build_feature_props(nid, name, cntr, g_val, col_val, stax), "geometry": geom})
        eu_count += 1
    print(f"  + Added {eu_count} Continental EU + Switzerland NUTS-2 regions.")

    ne = _download_json(NE_ADMIN1_URL, "Natural Earth 10m Admin-1 (US, CA, AU, NZ, JP, BR)")
    ne_counts: dict[str, int] = {}
    for feat in ne.get("features", []):
        props = feat.get("properties") or {}
        cc = (props.get("iso_a2") or "").upper()
        if cc not in NE_ADMIN1_COUNTRIES:
            continue
        name = props.get("name_en") or props.get("name") or props.get("gn_name") or ""
        if not name:
            continue
        iso2 = str(props.get("iso_3166_2") or "")
        code_suffix = iso2.split("-", 1)[1].upper() if "-" in iso2 else (props.get("postal") or "").upper()
        rid = f"{cc}-{code_suffix}" if code_suffix else f"{cc}-{name[:6].upper()}"
        tol = 0.04 if cc in ("JP", "NZ") else 0.08
        geom = simplify_geometry(feat.get("geometry") or {}, tol=tol)
        if not geom:
            continue
        g_val, col_val, stax = None, None, 0.0
        if cc == "US":
            ov = US_STATE_DATA.get(code_suffix)
            if ov:
                g_val, col_val, stax = ov
        else:
            ov = OTHER_ADMIN1_DATA.get(cc, {}).get(code_suffix)
            if ov:
                g_val, col_val, stax = ov
        features.append({"type": "Feature", "properties": build_feature_props(rid, name, cc, g_val, col_val, stax), "geometry": geom})
        ne_counts[cc] = ne_counts.get(cc, 0) + 1
    print(f"  + Added Admin-1 regions: {ne_counts}")

    payload = {
        "type": "FeatureCollection",
        "metadata": {
            "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "schema_version": "1.0",
            "baseline_note": "100 = UK average single-earner real after-tax purchasing power.",
            "uk_baseline_net_gbp": round(_UK_BASE_NET_GBP),
            "fx_to_gbp": FX_TO_GBP,
            "region_count": len(features),
        },
        "features": features,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    out_path.write_text(text, encoding="utf-8")
    js_out = out_path.with_suffix(".js")
    js_out.write_text(f"window.GSR_PPP_DATA = {text};\n", encoding="utf-8")
    print(f"\nSaved {out_path} ({len(features)} regions, {len(text) / 1024:.1f} KB).")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT_PATH))
    args = ap.parse_args()
    build_layer(Path(args.out))