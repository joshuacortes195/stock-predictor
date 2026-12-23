"""turns the ranker's short reasons into words a visitor gets, like "did worse than most stocks this past week"

ranking.py keeps its own short form because the paper bot's job saves it too. each phrase says exactly what the
feature measures: low means under the middle of all the stocks that day, high means over it.
"""

import re

from .ranking import FEATURE_LABELS

# what a low value and a high value of each feature mean
_WORDS = {
    "r_5": ("did worse than most stocks this past week", "did better than most stocks this past week"),
    "r_21": ("did worse than most stocks over the last month", "did better than most stocks over the last month"),
    "r_63": ("did worse than most stocks over 3 months", "did better than most stocks over 3 months"),
    "r_126": ("did worse than most stocks over 6 months", "did better than most stocks over 6 months"),
    "r_252": ("did worse than most stocks over a year", "did better than most stocks over a year"),
    # both of these leave out the newest month
    "mom_12_1": ("did worse than most in the year up to last month", "did better than most in the year up to last month"),
    "mom_6_1": ("did worse than most in the 6 months up to last month", "did better than most in the 6 months up to last month"),
    "vol_21": ("steadier price than most over the last month", "jumpier price than most over the last month"),
    "vol_63": ("steadier price than most over 3 months", "jumpier price than most over 3 months"),
    "down_vol_63": ("milder down days than most over 3 months", "rougher down days than most over 3 months"),
    "max_ret_21": ("smaller best day this month than most", "bigger best day this month than most"),
    "dist_high_252": ("further below its 1 year high than most", "closer to its 1 year high than most"),
    "dist_low_252": ("closer to its 1 year low than most", "further above its 1 year low than most"),
    "sma_50": ("lower against its 50 day average than most", "higher against its 50 day average than most"),
    "sma_200": ("lower against its 200 day average than most", "higher against its 200 day average than most"),
    "rsi_14": ("weaker last 14 days than most", "stronger last 14 days than most"),
    "vol_ratio_5_63": ("quieter trading than usual, next to most stocks", "busier trading than usual, next to most stocks"),
    "dollar_vol_63": ("fewer dollars traded a day than most", "more dollars traded a day than most"),
    "beta_252": ("moves less with the market than most", "moves more with the market than most"),
    "idio_vol_63": ("fewer swings of its own than most", "more swings of its own than most"),
    "sector_rel_21": ("did worse against its sector than most last month", "did better against its sector than most last month"),
    "sector_rel_63": ("did worse against its sector than most over 3 months", "did better against its sector than most over 3 months"),
}
_BY_LABEL = {FEATURE_LABELS[f]: words for f, words in _WORDS.items()}


def plain_reason(reason: str) -> str:
    m = re.fullmatch(r"(.+) \((low|high) vs peers\)", reason)
    if m and m[1] in _BY_LABEL:
        return _BY_LABEL[m[1]][m[2] == "high"]
    # the sector itself, like "Energy sector"
    if reason.endswith(" sector"):
        return f"it's in the {reason}"
    return reason
