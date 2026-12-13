"""What can be read directly on a component that has no part number: 104, 4K7J, 01C, B10K,
"brown black red gold", T3.15A 250V... and the part numbers that contain the value (RC0805FR-0710KL).

The entry points are at the end: read_whole and read_words. The values are numbers or, for text
columns, text."""
import re
from ..database import parse_quantity

CHIP_SIZES = {"0201", "0402", "0603", "0805", "1206", "1210", "1812", "2010", "2220", "2512"}
METRIC_SIZES = {"0603": "0201", "1005": "0402", "1608": "0603", "2012": "0805", "3216": "1206", "3225": "1210",
                "5025": "2010", "6332": "2512"}     # 0603 is ambiguous: use it only where it's surely metric
TOLERANCES = {"B": 0.1, "C": 0.25, "D": 0.5, "F": 1, "G": 2, "J": 5, "K": 10, "M": 20}


# ___ SHARED ______________________________________________
def _clean(value):
    return float(f"{value:.9g}")        # without float noise

def _three_digits(code, unit=1.0):
    """104 -> 10 * 10^4, 4R7 -> 4.7, R47 -> 0.47, 1002 -> 100 * 10^2; None if it isn't a code like this."""
    if re.fullmatch(r"\d*R\d*", code) and len(code) > 1:
        return _clean(float(code.replace("R", ".")) * unit)
    if re.fullmatch(r"\d{3,4}", code):
        digit = int(code[-1])
        return _clean(int(code[:-1]) * 10.0 ** ({8: -2, 9: -1}.get(digit, digit) if unit != 1.0 else digit) * unit)
    return None

def _quantity(token, unit):
    """The value of a number that has either the unit or a prefix: '10uF', '4n7', '100n'."""
    m = re.fullmatch(r"([pnuµmkKMGR])(\d+)", token)     # p33, µ47, R22
    if m: token = f"0{m[1]}{m[2]}"
    values = parse_quantity(token)
    if not values or not re.search(r"[A-Za-zµΩ%]", token): return None
    last = token[-1].upper()
    if last.isalpha() and last not in unit + "PNUMKGR" and token[-1] != "µ": return None
    return _clean(values[0])

def _with_unit(token, unit):
    """Like _quantity but the unit must be there: '25V', '250mA'."""
    if token[-1:].upper() != unit: return None
    values = parse_quantity(token)
    return _clean(values[0]) if values else None


# ___ COLOR CODE __________________________________________
_COLORS = {"black": 0, "brown": 1, "red": 2, "orange": 3, "yellow": 4, "green": 5, "blue": 6, "violet": 7,
           "purple": 7, "grey": 8, "gray": 8, "white": 9, "gold": -1, "silver": -2,
           "bk": 0, "bn": 1, "br": 1, "rd": 2, "og": 3, "or": 3, "ye": 4, "yl": 4, "gn": 5, "gr": 5, "bu": 6, "bl": 6,
           "vt": 7, "vi": 7, "gy": 8, "wh": 9, "gd": -1, "au": -1, "sr": -2, "si": -2, "ag": -2}
_COLOR_TOLERANCES = {1: 1, 2: 2, 5: 0.5, 6: 0.25, 7: 0.1, 8: 0.05, -1: 5, -2: 10}

def _color_bands(text):
    """(value, tolerance, number of bands) or None."""
    words = [w for w in re.split(r"[\s,\-/]+", text.lower()) if w]
    if len(words) < 3 or any(w not in _COLORS for w in words): return None
    bands = [_COLORS[w] for w in words]
    n_digits = 2 if len(bands) <= 4 else 3
    digits = bands[:n_digits]
    if len(bands) > 6 or min(digits) < 0: return None
    value = _clean(int("".join(map(str, digits))) * 10.0 ** bands[n_digits])
    tolerance = _COLOR_TOLERANCES.get(bands[n_digits + 1]) if len(bands) > 3 else 20
    return value, tolerance, len(bands)


# ___ RESISTORS ___________________________________________
# EIA-96: 2 digits = position in the E96 series, letter = multiplier
_E96 = [100, 102, 105, 107, 110, 113, 115, 118, 121, 124, 127, 130, 133, 137, 140, 143, 147, 150, 154, 158,
        162, 165, 169, 174, 178, 182, 187, 191, 196, 200, 205, 210, 215, 221, 226, 232, 237, 243, 249, 255,
        261, 267, 274, 280, 287, 294, 301, 309, 316, 324, 332, 340, 348, 357, 365, 374, 383, 392, 402, 412,
        422, 432, 442, 453, 464, 475, 487, 499, 511, 523, 536, 549, 562, 576, 590, 604, 619, 634, 649, 665,
        681, 698, 715, 732, 750, 768, 787, 806, 825, 845, 866, 887, 909, 931, 953, 976]
_EIA96_MULTIPLIERS = {"Z": 1e-3, "Y": 1e-2, "R": 1e-2, "X": 1e-1, "S": 1e-1, "A": 1, "B": 10, "H": 10, "C": 100,
                      "D": 1e3, "E": 1e4, "F": 1e5}

def _resistor_part(code):
    """Part numbers of SMD resistors: (size, value, tolerance letter)."""
    m = re.match(r"(?:RC|AC|RT|RL|AF)(\d{4})([BDFJ])[A-Z]-?(?:07|13|10|7D|7W)(\d+[RKM]\d*)L?", code)     # Yageo
    if m: return m[1], m[3], m[2]
    m = re.match(r"CRCW(\d{4})(\d+[RKM]\d*)([DFJ])?", code)                             # Vishay
    if m: return m[1], m[2], m[3]
    m = re.match(r"ERJ-?([123468]|14|12)[A-Z]{2,3}?([FJ])(\d*R\d+|\d{3,4})[A-Z]?$", code)      # Panasonic
    if m:
        size = {"1": "0201", "2": "0402", "3": "0603", "6": "0805", "8": "1206", "14": "1210", "12": "2010"}.get(m[1])
        return (size, m[3], m[2]) if size else None
    m = re.match(r"(\d{4})W[A-Z0-9]([DFJ])(\d{3,4}|\d*R\d+)", code)                        # Uniroyal
    if m:
        # always 4 characters, 5% ones have a 0 in front: 0103 = 10k, 100J = 10
        digits = m[3][1:] if m[2] == "J" and m[3][0] == "0" else m[3]
        return m[1], digits, m[2]
    m = re.match(r"RC(1005|1608|2012|3216|3225|5025|6432)([DFJ])(\d{3,4}|\d*R\d+)", code)    # Samsung
    if m: return METRIC_SIZES.get(m[1]), m[3], m[2]
    m = re.match(r"RS-?(02|03|05|06|10|12)([KLR])(\d{3,4}|\d*R\d+)([FJ])", code)             # Fenghua
    if m:
        size = {"02": "0402", "03": "0603", "05": "0805", "06": "1206", "10": "2010", "12": "2512"}[m[1]]
        return size, m[3], m[4]

def _resistor(text):
    color = _color_bands(text)
    if color:
        value, tolerance, bands = color
        return {"resistance": value, "tolerance": tolerance, "bands": bands, "smd": 0, "package": "axial"}
    code = text.upper().replace(" ", "")
    part = _resistor_part(code)
    if not part: return None
    size, value, tolerance = part
    ohms = _three_digits(value)
    if ohms is None: ohms = _quantity(value.replace("K", "k"), "Ω")
    return {"resistance": ohms, "tolerance": TOLERANCES.get(tolerance), "package": size, "smd": 1}

def _resistor_word(token, first):
    upper = token.upper()
    if first:
        m = re.fullmatch(r"(\d\d)([ZYRXSABHCDEF])", upper)
        if m and 1 <= int(m[1]) <= 96 and m[2] != "R":
            return {"resistance": _clean(_E96[int(m[1]) - 1] * _EIA96_MULTIPLIERS[m[2]]), "tolerance": 1, "smd": 1}
        if re.fullmatch(r"0+", token): return {"resistance": 0}
        if re.fullmatch(r"\d{3,4}", token) or re.fullmatch(r"\d*R\d+", upper):
            return {"resistance": _three_digits(upper), "tolerance": 1 if len(token) == 4 else 5, "smd": 1}
        if re.fullmatch(r"\d{1,2}", token): return {"resistance": int(token)}
        # RKM code with the tolerance: 4K7J, 100RF, 10KF
        m = re.fullmatch(r"(\d+(?:[.,]\d+)?[RKM]\d*)([BCDFGJKM])", upper)
        if m: return {"resistance": _quantity(m[1].replace("K", "k"), "ΩR"), "tolerance": TOLERANCES[m[2]]}
    if upper in CHIP_SIZES: return {"package": upper, "smd": 1}
    if upper in ("AXIAL", "THT"): return {"package": "axial", "smd": 0}
    if upper in ("SMD", "SMT"): return {"smd": 1}
    if token.endswith("%"):
        values = parse_quantity(token)
        return {"tolerance": values[0]} if values else None
    m = re.fullmatch(r"(?:(\d+)/(\d+)|([\d.]+m?))W", token, re.IGNORECASE)
    if m:
        if m[1]: return {"power": int(m[1]) / int(m[2])} if int(m[2]) else None
        values = parse_quantity(token)
        return {"power": values[0]} if values else None
    ohms = _quantity(re.sub(r"(?i)ohms?$", "Ω", token), "ΩR")
    return {"resistance": ohms} if ohms is not None else None


# ___ CAPACITORS __________________________________________
# EIA voltage codes: 2A104J, GRM21BR71H104
_EIA_VOLTS = {"0E": 2.5, "0G": 4, "0J": 6.3, "1A": 10, "1C": 16, "1D": 20, "1E": 25, "1V": 35, "1H": 50, "1J": 63,
              "1K": 80, "2A": 100, "2C": 160, "2Z": 180, "2D": 200, "2E": 250, "2V": 350, "2G": 400, "2W": 450,
              "2H": 500, "2J": 630, "3A": 1000, "3C": 1600, "3D": 2000, "3F": 3150}
_TANTALUM_VOLTS = {"G": 4, "J": 6.3, "A": 10, "C": 16, "D": 20, "E": 25, "V": 35, "T": 50}
_CAP_TYPES = {"ceramic": "ceramic", "mlcc": "ceramic", "x7r": "ceramic", "x5r": "ceramic", "x7s": "ceramic",
              "y5v": "ceramic", "z5u": "ceramic", "c0g": "ceramic", "cog": "ceramic", "np0": "ceramic",
              "npo": "ceramic", "film": "film", "mkt": "film", "mkp": "film", "mks": "film", "polyester": "film",
              "x2": "film", "wima": "film", "tantalum": "tantalum", "tant": "tantalum",
              "electrolytic": "electrolytic", "elco": "electrolytic", "mica": "mica"}

def _farads(code):
    return _three_digits(code, 1e-12)

def _mlcc(size, volts, code):
    return {"capacitance": _farads(code), "voltage": volts, "type": "ceramic", "polarized": 0, "smd": 1, "package": size}

def _capacitor(text):
    code = text.upper().replace(" ", "")
    CODE = r"(\d{3}|\dR\d|R\d\d)"
    m = re.match(rf"GR[MT]-?(03|15|18|21|31|32)\w(\w\w)([0-3][A-Z]){CODE}", code)      # Murata
    if m:
        sizes = {"03": "0201", "15": "0402", "18": "0603", "21": "0805", "31": "1206", "32": "1210"}
        return _mlcc(sizes[m[1]], _EIA_VOLTS.get(m[3]), m[4])
    m = re.match(rf"CL(03|05|10|21|31|32)[A-Z]{CODE}[A-Z]([A-Z])", code)               # Samsung
    if m:
        sizes = {"03": "0201", "05": "0402", "10": "0603", "21": "0805", "31": "1206", "32": "1210"}
        volts = {"R": 4, "Q": 6.3, "P": 10, "O": 16, "A": 25, "L": 35, "B": 50, "C": 100, "D": 200, "E": 250, "G": 500}
        return _mlcc(sizes[m[1]], volts.get(m[3]), m[2])
    m = re.match(rf"CC(\d{{4}})[A-Z]{{2}}(?:X7R|X5R|NPO|Y5V|X7S|X6S)(\d)[A-Z]{{2}}{CODE}", code)    # Yageo
    if m:
        volts = {"4": 4, "5": 6.3, "6": 10, "7": 16, "8": 25, "9": 50, "0": 100}
        return _mlcc(m[1], volts.get(m[2]), m[3])
    m = re.match(rf"C(\d{{4}})C{CODE}[A-Z](\d)", code)                                   # Kemet
    if m:
        volts = {"9": 6.3, "8": 10, "4": 16, "3": 25, "6": 35, "5": 50, "1": 100, "2": 200}
        return _mlcc(m[1], volts.get(m[3]), m[2])
    m = re.match(rf"(0201|0402|0603|0805|1206|1210)([46ZY3D512])[ACGD]{CODE}", code)     # AVX
    if m:
        volts = {"4": 4, "6": 6.3, "Z": 10, "Y": 16, "3": 25, "D": 35, "5": 50, "1": 100, "2": 200}
        return _mlcc(m[1], volts[m[2]], m[3])
    m = re.match(rf"C(1005|1608|2012|3216|3225)[A-Z0-9]{{3}}([0-3][A-Z]){CODE}", code)        # TDK
    if m: return _mlcc(METRIC_SIZES[m[1]], _EIA_VOLTS.get(m[2]), m[3])
    m = re.match(r"(?:TAJ|TPS|T491|T495|T494|TMCM|293D)([A-EV])(\d{3})[KM](\d{3})", code)            # tantalum, AVX and Kemet
    if m:
        return {"capacitance": _farads(m[2]), "voltage": {"006": 6.3, "002": 2.5}.get(m[3], int(m[3])),
                "type": "tantalum", "polarized": 1, "smd": 1, "package": m[1]}

def _capacitor_word(token, first):
    upper = token.upper()
    if first:
        m = re.fullmatch(r"([0-3][A-Z])(\d{3})([A-Z])?", upper)
        if m and m[1] in _EIA_VOLTS:
            kind = "film" if m[3] in ("J", "G") or (m[3] == "K" and m[1][0] == "2") else "ceramic"
            return {"capacitance": _farads(m[2]), "voltage": _EIA_VOLTS[m[1]], "type": kind, "polarized": 0, "smd": 0}
        # tantalum: C107 or 107C. 105K and 106M are ceramic ones with a tolerance, J could be both
        m = re.fullmatch(r"(?P<volts>[GJACDEVT])(?P<code>\d{3})", upper) \
            or re.fullmatch(r"(?P<code>\d{2}[678])(?P<volts>[GACDEVT])", upper)
        if m:
            return {"capacitance": _farads(m["code"]), "voltage": _TANTALUM_VOLTS[m["volts"]], "type": "tantalum",
                    "polarized": 1, "smd": 1}
        m = re.fullmatch(r"(\d{3}|\d*R\d+)([BCDFGJKMZ])?", upper)
        if m:
            farads = _farads(m[1])
            if farads >= 33e-6:     # no small ceramic is this large
                return {"capacitance": farads, "type": "tantalum", "polarized": 1, "smd": 1}
            return {"capacitance": farads, "type": "ceramic", "polarized": 0}
        if re.fullmatch(r"\d{1,2}", token) and int(token):
            return {"capacitance": _clean(int(token) * 1e-12), "type": "ceramic", "polarized": 0}
        if re.fullmatch(r"0?[.,]\d+", token) and float(token.replace(",", ".")):    # .1 = 0.1 µF
            return {"capacitance": _clean(float(token.replace(",", ".")) * 1e-6), "polarized": 0}
    if upper in CHIP_SIZES: return {"package": upper, "smd": 1}
    if upper in ("SMD", "SMT"): return {"smd": 1}
    if upper in ("RADIAL", "AXIAL", "BOX", "DISC"): return {"package": upper.lower(), "smd": 0}
    if token.lower() in _CAP_TYPES:
        kind = _CAP_TYPES[token.lower()]
        return {"type": kind, "polarized": int(kind in ("tantalum", "electrolytic"))}
    volts = _with_unit(token, "V")
    if volts: return {"voltage": volts}
    farads = _quantity(re.sub(r"(?i)mfd$|uf$", "uF", token), "F")
    if farads is not None and farads < 100:
        # only electrolytic ones are this large (and the common small ones)
        kind = {"type": "electrolytic", "polarized": 1, "smd": 0} if farads >= 22e-6 else {}
        return {"capacitance": farads, **kind}


# ___ INDUCTORS ___________________________________________
def _henries(code):
    m = re.fullmatch(r"(\d*)N(\d*)", code)
    if m and (m[1] or m[2]): return _clean(float(f"{m[1] or 0}.{m[2] or 0}") * 1e-9)     # 10N, 4N7
    return _three_digits(code, 1e-6)

def _inductor(text):
    color = _color_bands(text)
    if color: return {"inductance": _clean(color[0] * 1e-6), "smd": 0, "package": "axial"}
    code = text.upper().replace(" ", "")
    m = re.match(r"(CDRH\d+[A-Z]?\d*|CD\d{2,3}|SR[RNPU]\d{4}[A-Z]{0,2}|NRS?\d{4}T?|SLF\d{4,5}T?|SWPA\d{4}S?|MSS\d{4}"
                 r"|FNR\d{4}S?|IHLP\d{4}|VLS\d+|LQH\d+[A-Z]*|CB\d{4}|LPS\d{4})[T-]*(\d{3}|\d?R\d{1,2})(?!\d)", code)
    if m: return {"inductance": _henries(m[2]), "smd": 1, "package": m[1].rstrip("T")}

def _inductor_word(token, first):
    upper = token.upper()
    if first:
        m = re.fullmatch(r"(\d{3}|\d*R\d+|\d+N\d*)([BCDFGJKMNS])?", upper)
        if m: return {"inductance": _henries(m[1]), "smd": 1}
    if upper in CHIP_SIZES: return {"package": upper, "smd": 1}
    if upper in ("RADIAL", "AXIAL", "TOROID"): return {"package": upper.lower(), "smd": 0}
    if upper in ("SMD", "SMT"): return {"smd": 1}
    amps = _with_unit(token, "A")
    if amps: return {"max_current": amps}
    if re.search(r"(?i)(ohm|Ω|\dR\d*)$", token):
        ohms = _quantity(re.sub(r"(?i)ohms?$", "Ω", token), "ΩR")
        return {"dcr": ohms} if ohms is not None else None
    henries = _quantity(re.sub(r"(?i)uh$", "uH", token), "H")
    if henries is not None and henries <= 100: return {"inductance": henries}


# ___ LEDS ________________________________________________
_LED_COLORS = {"red": "red", "green": "green", "blue": "blue", "yellow": "yellow", "orange": "orange",
               "white": "white", "amber": "amber", "pink": "pink", "uv": "uv", "ultraviolet": "uv", "ir": "ir",
               "infrared": "ir", "rgb": "rgb", "warm": "warm white"}
_WAVELENGTHS = [(240, "uv"), (431, "blue"), (491, "green"), (576, "yellow"), (598, "orange"), (613, "red"),
                (720, "ir"), (1101, None)]      # first nm of each color

def _led(text):
    m = re.match(r"LTST-?C(19|17|15)\d[A-Z]*?(KR|KG|KY|KF|KS|TB|TG|KA|CK|EK|GK|YK)K?T?", text.upper())     # Lite-On
    if m:
        color = {"KR": "red", "CK": "red", "EK": "red", "KG": "green", "TG": "green", "GK": "green", "KY": "yellow",
                 "KS": "yellow", "YK": "yellow", "KF": "orange", "KA": "orange", "TB": "blue"}[m[2]]
        return {"color": color, "size": {"19": "0603", "17": "0805", "15": "1206"}[m[1]], "smd": 1}

def _led_word(token, first):
    lower = token.lower()
    if lower in _LED_COLORS: return {"color": _LED_COLORS[lower]}
    m = re.fullmatch(r"(\d{3,4})nm", lower)
    if m:
        colors = [color for start, color in _WAVELENGTHS if int(m[1]) >= start]
        return {"color": colors[-1]} if colors and colors[-1] else None
    if re.fullmatch(r"(1\.8|3|5|8|10)mm", lower): return {"size": lower, "smd": 0}
    if lower in CHIP_SIZES | {"2835", "3528", "5050", "5730", "3014", "3535", "2020"}: return {"size": lower, "smd": 1}
    if lower in ("smd", "smt"): return {"smd": 1}
    volts, amps = _with_unit(token, "V"), _with_unit(token, "A")
    if volts: return {"vf": volts}
    if amps: return {"current": amps}


# ___ RELAYS ______________________________________________
COIL_VOLTAGES = {3, 4.5, 5, 6, 9, 12, 15, 18, 24, 36, 48, 60, 110, 220, 230}

def coil_voltage(rest):
    """From what follows the name of the series: -05VDC-SL-C, /012-1ZS, -S-105D, DC24."""
    for pattern in (r"DC(\d+(?:\.5)?)", r"(\d+(?:\.5)?)V", r"(?:^|[/\-.])[^\d]*1?(0\d{1,2})(?!\d)",
                    r"(?:^|-)(\d+)", r"\.(\d+)\."):
        m = re.search(pattern, rest)
        if m and float(m[1]) in COIL_VOLTAGES: return float(m[1])

def relay_config(rest):
    """Contacts at the end of a Songle code: SRD-05VDC-SL-A/B/C."""
    m = re.search(r"-S?[LH]?-?([ABC])$", rest)
    return {"A": "SPST-NO", "B": "SPST-NC", "C": "SPDT"}[m[1]] if m else None

def _relay_word(token, first):
    upper = token.upper()
    if upper in ("SPDT", "DPDT", "DPST", "4PDT", "SPST-NO", "SPST-NC"): return {"config": upper}
    if upper in ("SPST", "SPNO"): return {"config": "SPST-NO"}
    m = re.fullmatch(r"(\d+)A", upper)
    if m: return {"contact_rating": upper}
    m = re.fullmatch(r"(\d+)V(AC|DC)", upper)
    if m and not first: return {"contact_rating": upper}    # joined to the current by read_words
    m = re.fullmatch(r"(\d+(?:\.5)?)V(?:DC|AC)?", upper)
    if m: return {"coil_voltage": float(m[1])}


# ___ FUSES _______________________________________________
_BLADE_COLORS = {"violet": 3, "pink": 4, "tan": 5, "brown": 7.5, "red": 10, "blue": 15, "yellow": 20, "clear": 25,
                 "white": 25, "green": 30, "orange": 40, "grey": 2}

def _fuse(text):
    code = text.upper().replace(" ", "")
    m = re.match(r"(MF-?R|RXEF?|RUEF?|MF-?MSMF|MF-?NSMF|MF-?PSMF|MF-?USMF|SMD|MINISMDC|NANOSMDC|MICROSMD)(\d{3})(?!\d)", code)
    if m:       # resettable ones: the number is the hold current / 10 mA
        series, current = m[1].replace("-", ""), int(m[2]) / 100
        if not current: return None
        voltage = {"RXE": 72, "RXEF": 72, "RUE": 30, "RUEF": 30}.get(series)
        if series == "MFR": voltage = 60 if current <= 0.9 else 30
        package = {"MFMSMF": "1812", "MINISMDC": "1812", "MFNSMF": "1206", "NANOSMDC": "1206", "MFPSMF": "0805",
                   "MFUSMF": "1210", "MICROSMD": "1210", "SMD": "1812"}.get(series, "radial")
        return {"current": current, "voltage": voltage, "type": "resettable", "package": package}

def _fuse_word(token, first):
    upper, lower = token.upper(), token.lower()
    if first and lower in _BLADE_COLORS:
        return {"current": _BLADE_COLORS[lower], "voltage": 32, "type": "blade", "package": "ATO"}
    # IEC marking: T3.15AH250V, F500mAL250V
    m = re.fullmatch(r"(FF|TT|F|T|M)?(\d*[.,]?\d+m?)A[LHE]?(?:(\d+)V?)?", token, re.IGNORECASE)
    if m:
        milli = m[2][-1] in "mM"
        values = {"current": _clean(float(m[2].rstrip("mM").replace(",", ".")) * (1e-3 if milli else 1))}
        if m[1]: values["type"] = "slow" if m[1][0] in "tT" else "fast"
        if m[3]: values["voltage"] = int(m[3])
        return values
    m = re.fullmatch(r"[LHE]?(\d+)V(AC|DC)?", upper)
    if m: return {"voltage": int(m[1])}
    if re.fullmatch(r"5X20(MM)?", upper): return {"package": "5x20mm"}
    if re.fullmatch(r"6(\.3)?X3[02](MM)?", upper): return {"package": "6x30mm"}
    if upper in CHIP_SIZES: return {"package": upper}
    if lower in ("mini", "micro", "ato", "maxi"): return {"package": "ATO" if lower == "ato" else lower, "type": "blade"}
    kinds = {"t": "slow", "slow": "slow", "f": "fast", "fast": "fast", "ptc": "resettable", "blade": "blade",
             "thermal": "thermal", "resettable": "resettable"}
    if lower in kinds: return {"type": kinds[lower]}


# ___ POTENTIOMETERS ______________________________________
_POT_SERIES = {     # type, mounting
    "3296": ("multiturn", "PCB"), "3266": ("multiturn", "PCB"), "3006": ("multiturn", "PCB"), "3299": ("multiturn", "PCB"),
    "3590": ("multiturn", "panel"), "534": ("multiturn", "panel"),
    "3386": ("trimmer", "PCB"), "3362": ("trimmer", "PCB"), "3323": ("trimmer", "PCB"), "3306": ("trimmer", "PCB"),
    "3314": ("trimmer", "SMD"), "3224": ("multiturn", "SMD"), "3303": ("trimmer", "SMD"), "TC33": ("trimmer", "SMD"),
    "RM065": ("trimmer", "PCB"), "RM063": ("trimmer", "PCB"), "WH06": ("trimmer", "PCB"), "CA6": ("trimmer", "PCB"),
    "WH148": ("rotary", "panel"), "WH138": ("rotary", "panel"), "RV24": ("rotary", "panel"), "RV16": ("rotary", "panel"),
    "RV09": ("rotary", "PCB"), "RK097": ("rotary", "PCB"), "RK09": ("rotary", "PCB"), "PTV09": ("rotary", "PCB"),
    "RV17": ("rotary", "panel"), "P160": ("rotary", "panel"), "PTA": ("slide", "panel"), "RA60": ("slide", "panel"),
}
_TAPERS = {"A": "log", "B": "linear", "C": "antilog"}

def _potentiometer_word(token, first):
    upper, lower = token.upper(), token.lower()
    for series, (kind, mounting) in _POT_SERIES.items():
        if upper.startswith(series):
            values = {"type": kind, "mounting": mounting}
            if kind in ("trimmer", "multiturn"): values["taper"] = "linear"
            m = re.search(r"-?([ABC]?)(\d{3}|\d+K\d?|\d+M)(?:LF)?$", upper[len(series):])
            if m:
                values["max_resistance"] = _pot_ohms(m[2])
                if m[1]: values["taper"] = _TAPERS[m[1]]
            return values
    m = re.fullmatch(r"(?P<taper>[ABC])(?P<ohms>\d+(?:\.\d+)?[KMR]?\d*)", upper) \
        or re.fullmatch(r"(?P<ohms>\d+(?:\.\d+)?[KM])(?P<taper>[ABC])", upper)
    if m:
        return {"max_resistance": _pot_ohms(m["ohms"]), "taper": _TAPERS[m["taper"]], "type": "rotary",
                "mounting": "panel"}
    m = re.fullmatch(r"[WPXYZ]?(\d{3})", upper)
    if m and first: return {"max_resistance": _pot_ohms(m[1]), "taper": "linear", "type": "trimmer", "mounting": "PCB"}
    m = re.fullmatch(r"W(\d{3})", upper)
    if m: return {"max_resistance": _pot_ohms(m[1])}
    if re.fullmatch(r"\d{3}", upper): return {"max_resistance": _pot_ohms(upper)}
    words = {"lin": ("taper", "linear"), "linear": ("taper", "linear"), "log": ("taper", "log"),
             "antilog": ("taper", "antilog"), "trimmer": ("type", "trimmer"), "trimpot": ("type", "trimmer"),
             "multiturn": ("type", "multiturn"), "rotary": ("type", "rotary"), "slide": ("type", "slide"),
             "slider": ("type", "slide"), "pcb": ("mounting", "PCB"), "panel": ("mounting", "panel")}
    if lower in words: return dict([words[lower]])
    ohms = _quantity(re.sub(r"(?i)ohms?$", "Ω", token), "ΩR")
    return {"max_resistance": ohms} if ohms is not None else None

def _pot_ohms(value):
    if re.fullmatch(r"\d{3}", value): return _three_digits(value)
    values = parse_quantity(value.replace("K", "k"))
    return _clean(values[0]) if values else None


# ___ ENTRY POINT _________________________________________
_WHOLE = {"res": _resistor, "cap": _capacitor, "ind": _inductor, "led": _led, "fus": _fuse}
_WORDS = {"res": _resistor_word, "cap": _capacitor_word, "ind": _inductor_word, "led": _led_word,
          "rly": _relay_word, "fus": _fuse_word, "pot": _potentiometer_word}

def read_whole(section, text):
    """Codes that have to be read all together: part numbers and colors. {column: value} or None."""
    values = _WHOLE[section](text) if section in _WHOLE else None
    main = next(iter(values.values())) if values else None      # the resistance, the capacitance...
    return values if main is not None else None

def read_words(section, text):
    """A description: each word is read on its own. ({column: value}, [words not understood])"""
    values, unknown = {}, []
    if section not in _WORDS: return values, unknown
    text = text.replace("\u2126", "Ω").replace("\u03bc", "µ")
    text = re.sub(r"(\d)\s+(?=(?:[pnuµmkM]?[FHVAWΩ]|[mk]?ohms?|mm|nm)\b)", r"\1", text)      # 10 uF -> 10uF
    for i, token in enumerate(text.split()):
        read = _WORDS[section](token, i == 0)
        if not read:
            unknown.append(token)
            continue
        if "contact_rating" in read and "contact_rating" in values:     # 10A 250VAC
            read = {"contact_rating": f"{values['contact_rating']} {read['contact_rating']}"}
        values.update(read)
    return values, unknown
