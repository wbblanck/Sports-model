"""Shared keys for joining feeds: team abbreviations, Action Network ids that are not books, normalized player
names, and the game key. Every feed is matched to nflverse through these."""
import re
import unicodedata

NON_BOOKS = {"15", "30"}                    # Action Network "Consensus" and "Open"
# Action Network abbreviations that differ from nflverse
TEAM_FIX = {"JAC": "JAX", "LAR": "LA", "WSH": "WAS"}
TEAMS = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL", "Buffalo Bills": "BUF",
    "Carolina Panthers": "CAR", "Chicago Bears": "CHI", "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE",
    "Dallas Cowboys": "DAL", "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX", "Kansas City Chiefs": "KC",
    "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC", "Los Angeles Rams": "LA", "Miami Dolphins": "MIA",
    "Minnesota Vikings": "MIN", "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT", "Seattle Seahawks": "SEA",
    "San Francisco 49ers": "SF", "Tampa Bay Buccaneers": "TB", "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}


def norm_name(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[.'`\-]", " ", s)
    parts = [p for p in s.split() if p not in ("jr", "sr", "ii", "iii", "iv", "v")]
    out: list[str] = []
    for p in parts:                          # "d j moore" -> "dj moore", so D.J. and DJ agree
        if len(p) == 1 and out and len(out[-1]) >= 1 and out[-1].isalpha() and len(out[-1]) <= 2 \
                and all(len(x) == 1 for x in out[-1]):
            out[-1] += p
        else:
            out.append(p)
    return " ".join(out)


def last_name(s: str) -> str:
    """Last name plus first initial ("garrett wilson" -> "wilson g"), so a fallback never pairs M. Wilson
    with Garrett Wilson. On its own it pairs Connor Heyward with Cameron Heyward: check `same_first` too."""
    p = norm_name(s).split()
    return f"{p[-1]} {p[0][0]}" if len(p) >= 2 else (p[0] if p else "")


# Short forms that are not the start of the long form, each seen for one player under two spellings in 2024-2026.
NICKNAMES = (frozenset(("kenny", "kenneth")), frozenset(("mike", "michael")), frozenset(("nate", "nathan")),
             frozenset(("jody", "joseph")), frozenset(("kc", "kevin")), frozenset(("gabe", "gabriel")), frozenset(("dee", "dwayne")))


def _first(name: str) -> str:
    """The whole first name: an apostrophe does not split it ("D'Andre" is "dandre", not "d")."""
    p = norm_name(re.sub("['’`]", "", name or "")).split()
    if len(p) > 2 and len(p[0]) == 1:        # an already normalized key, "d andre swift"
        return p[0] + p[1]
    return p[0] if p else ""


def same_first(a: str, b: str) -> bool:
    """Whether two names' first names can be one person's: equal, a single initial or at least three letters that begin
    the other ("josh"/"joshua", "g"/"garrett", not "ty"/"tyler"), or a pair in NICKNAMES. Anything else is another
    player, left unmatched rather than guessed."""
    x, y = _first(a), _first(b)
    short, full = sorted((x, y), key=len)
    return bool(short) and (x == y or frozenset((x, y)) in NICKNAMES
                            or (len(short) != 2 and full.startswith(short)))


def game_key(a: str, b: str) -> str:
    """Teams in sorted order: neutral-site games may list home and away differently by source."""
    return "|".join(sorted((a, b)))
