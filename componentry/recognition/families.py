"""Parts whose name follows a rule: 1N4007, BZX84C5V1, MBR1045, 7805, 74HC595...
Each function gets the code in upper case, without spaces, and returns {column: value} or None.
What comes after the name (package, reel...) is ignored."""
import re

# ___ DIODES ______________________________________________
_STEPS = [50, 100, 200, 400, 600, 800, 1000]                # 1N4001 ... 1N4007
_FINE_STEPS = [50, 100, 200, 300, 400, 600, 800, 1000]      # HER101 ... HER108
_LONG_STEPS = [50, 100, 200, 300, 400, 500, 600, 800, 1000] # 1N5400 ... 1N5408
_LETTERS = {"A": 50, "B": 100, "C": 150, "D": 200, "E": 300, "G": 400, "J": 600, "K": 800, "M": 1000}

_ZENERS_1W = [3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1, 10, 11, 12, 13, 15, 16, 18, 20, 22,
              24, 27, 30, 33, 36, 39, 43, 47, 51, 56, 62, 68, 75, 82, 91, 100]
_ZENERS_5W = [3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6, 6.2, 6.8, 7.5, 8.2, 8.7, 9.1, 10, 11, 12, 13, 14, 15, 16, 17,
              18, 19, 20, 22, 24, 25, 27, 28, 30, 33, 36, 39, 43, 47, 51, 56, 60, 62, 68, 75, 82, 87, 91, 100,
              110, 120, 130, 140, 150, 160, 170, 180, 190, 200]
_ZENERS_HALF_W = [2.4, 2.5, 2.7, 2.8, 3] + _ZENERS_5W
# first number: (voltages, power)
_ZENER_NUMBERS = {4728: (_ZENERS_1W, 1), 5221: (_ZENERS_HALF_W, 0.5), 5333: (_ZENERS_5W, 5),
                  746: ([3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1, 10, 12], 0.5),
                  957: ([6.8, 7.5, 8.2, 9.1, 10, 11, 12, 13, 15, 16, 18, 20, 22, 24, 27, 30, 33], 0.5)}
# the ones with the voltage in the name: (power, smd)
_ZENER_SERIES = {"BZX55": (0.5, 0), "BZX79": (0.5, 0), "BZX83": (0.5, 0), "BZX85": (1.3, 0), "ZPD": (0.5, 0),
                 "ZPY": (1.3, 0), "BZY97": (1.5, 0), "BZV85": (1.3, 0), "BZX84": (0.25, 1), "BZV55": (0.5, 1),
                 "BZT52": (0.5, 1), "BZT55": (0.5, 1), "BZX384": (0.3, 1), "BZG05": (1.25, 1), "ZMM": (0.5, 1),
                 "TZMC": (0.5, 1), "BZD27": (0.8, 1)}


def _diode(kind, voltage, current=None, smd=None):
    return {"type": kind, "max_voltage": voltage, "max_current": current, "smd": smd}

def _zener(voltage, power, smd):
    # the current that gives the maximum power
    return _diode("zener", voltage, float(f"{power / voltage:.2g}"), smd)

def _zener_by_number(code):
    m = re.match(r"(1N|MMSZ|MMBZ|ZMM|SMAZ)(\d{3,4})(?!\d)", code)
    if not m: return None
    number = int(m[2])
    for first, (voltages, power) in _ZENER_NUMBERS.items():
        if first <= number < first + len(voltages):
            if m[1] != "1N" and first != 5221: return None
            return _zener(voltages[number - first], power, int(m[1] != "1N"))

def _zener_by_voltage(code):
    m = re.match(rf"({'|'.join(_ZENER_SERIES)})-?[ABCF]?(\d{{1,3}})(?:[V.](\d)?)?(?!\d)", code)
    if not m or not float(m[2]): return None
    power, smd = _ZENER_SERIES[m[1]]
    return _zener(float(f"{m[2]}.{m[3] or 0}"), power, smd)

# (name with the position in the voltages as last digit, type, voltages, first position, current, smd)
# current None: it's in the name, 10 = 1 A, 15 = 1.5 A...
_NUMBERED = [
    (r"1N400([1-7])", "rectifier", _STEPS, 1, 1, 0),
    (r"1N493([3-7])", "fast", [50, 100, 200, 400, 600], 3, 1, 0),
    (r"1N539([1-9])", "rectifier", _LONG_STEPS, 1, 1.5, 0),
    (r"1N540([0-8])", "rectifier", _LONG_STEPS, 0, 3, 0),
    (r"1N581([7-9])", "schottky", [20, 30, 40], 7, 1, 0),
    (r"1N582([0-2])", "schottky", [20, 30, 40], 0, 3, 0),
    (r"1N582([3-5])", "schottky", [20, 30, 40], 3, 5, 0),
    (r"S[MK]400([1-7])", "rectifier", _STEPS, 1, 1, 1),
    (r"(?:S[MK]|B)581([7-9])", "schottky", [20, 30, 40], 7, 1, 1),
    (r"M([1-7])$", "rectifier", _STEPS, 1, 1, 1),
    (r"UF400([1-7])", "fast", _STEPS, 1, 1, 0),
    (r"UF540([0-8])", "fast", _LONG_STEPS, 0, 3, 0),
    (r"FR(?P<amps>10|15|20|30)([1-7])", "fast", _STEPS, 1, None, 0),
    (r"HER(?P<amps>10|15|20|30)([1-8])", "fast", _FINE_STEPS, 1, None, 0),
    (r"RL(?P<amps>10|15|20)([1-7])", "rectifier", _STEPS, 1, None, 0),
    (r"DB(?P<amps>10|15|20)([1-7])", "bridge", _STEPS, 1, None, 0),
    (r"RS(?P<amps>10|15|20|40|60)([1-7])", "bridge", _STEPS, 1, None, 0),
]

def _by_position(code):
    """The last digit is the position in a list of voltages: 1N4007 is the 7th."""
    for pattern, kind, voltages, first, current, smd in _NUMBERED:
        m = re.match(pattern + r"(?!\d)", code)
        if m: return _diode(kind, voltages[int(m[m.re.groups]) - first], current or int(m["amps"]) / 10, smd)

def _by_letter(code):
    """The letter is the voltage: S1M, US1J, ES2D."""
    for pattern, kind in [(r"(?:S|GS|GF)([1-3])([ABDGJKM])", "rectifier"),
                          (r"(?:US|RS|ES|HS|EGF)([1-5])([A-EGJKM])", "fast")]:
        m = re.match(pattern + r"(?![A-Z0-9])", code)
        if m: return _diode(kind, _LETTERS[m[2]], int(m[1]), 1)
    m = re.match(r"P600([ABDGJKM])", code)
    if m: return _diode("rectifier", _LETTERS[m[1]], 6, 0)
    m = re.match(r"(6|10)A(05|10|[1-8])(?!\d)", code)
    if m: return _diode("rectifier", {"05": 50}.get(m[2], int(m[2]) * 100), int(m[1]), 0)

def _schottky(code):
    """The current and then the voltage: SS14 = 1 A 40 V, SB560, MBR10100."""
    for pattern, scale, smd in [(r"(?:SS|SK)([1-58])([2-9]|1[05]|20)", 10, 1),
                                (r"(?:SB|SR)([1-58])([2-9]0|1[05]0|200)", 1, 0),
                                (r"B([1-58])([2-9]0|100)", 1, 1),
                                (r"MBRS([1-58])([2-9]0|100)", 1, 1)]:
        m = re.match(pattern + r"(?!\d)", code)
        if m: return _diode("schottky", int(m[2]) * scale, int(m[1]), smd)
    m = re.match(r"MBR([AFDB]?)(05|7|[1-9]\d|[1-58])(20|30|35|40|45|50|60|80|90|100|150|200)(?!\d)", code)
    if m:
        current = {"05": 0.5, "7": 7.5}.get(m[2], int(m[2]))
        return _diode("schottky", int(m[3]), current, int(m[1] in ("A", "B", "D") or m[2] == "05"))
    m = re.match(r"STPS(\d{1,2})[HLMS]?(20|30|40|45|60|80|100|150|170|200)(?!\d)", code)
    if m: return _diode("schottky", int(m[2]), int(m[1]))
    m = re.match(r"PMEG(\d\d)(\d\d)", code)
    if m and int(m[1]) and int(m[2]): return _diode("schottky", int(m[1]), int(m[2]) / 10, 1)

def _ultrafast(code):
    """The current and then the voltage / 10: MUR460 = 4 A 600 V, RHRP8120."""
    m = re.match(r"(MURS|MUR|RHRP|RURP|RHRG|RURG)([1348]|1[05]|16|30|50|60|80)(05|[1-9][05]|1[02]0)(?!\d)", code)
    if m: return _diode("fast", int(m[3]) * 10, int(m[2]), int(m[1] == "MURS"))
    m = re.match(r"HFA(\d\d)TB(60|120)", code)
    if m: return _diode("fast", int(m[2]) * 10, int(m[1]), 0)
    m = re.match(r"STTH(\d{1,2})R?(02|03|04|06|08|10|12)(?!\d)", code)
    if m: return _diode("fast", int(m[2]) * 100, int(m[1]))

def _bridge(code):
    for pattern, current in [(r"W(005|0[1-8]|10)[GM]?$", 1.5), (r"DF(005|0[1-8]|10)[MS]?", 1)]:
        m = re.match(pattern, code)
        if m: return _diode("bridge", {"005": 50}.get(m[1], int(m[1]) * 100), current, int(code.endswith("S")))
    m = re.match(r"MB(10|[12468])([SFM])", code)
    if m: return _diode("bridge", int(m[1]) * 100, 0.5, int(m[2] != "M"))
    m = re.match(r"ABS(10|[2468])(?!\d)", code)
    if m: return _diode("bridge", int(m[1]) * 100, 1, 1)
    m = re.match(r"(?:2W|2KBP|KBP2)(005|0[1-8]|10)(?!\d)", code)
    if m: return _diode("bridge", {"005": 50}.get(m[1], int(m[1]) * 100), 2, 0)
    m = re.match(r"(?:KBPC|GBPC|KBP|KBU|KBL|KBJ|GBU|GBJ|GBL|BR)(\d{1,2})(005|0[1-8]|10|1[24]|16)(?!\d)", code)
    if m and int(m[1]):
        return _diode("bridge", {"005": 50}.get(m[2], int(m[2]) * 100), int(m[1]), 0)
    m = re.match(r"(?:KBU|KBL|KBJ|GBU|GBJ|GBL)(\d{1,2})([ABDGJKM])(?![A-Z0-9])", code)
    if m: return _diode("bridge", _LETTERS[m[2]], int(m[1]), 0)

def _tvs(code):
    m = re.match(r"(SM[ABCF]J?|P6SMB|P4SMA|P6KE|P4KE|1\.5KE|1V5KE|5KP|SA)(\d{1,3})(?:[.V](\d))?(C?A)", code)
    if m: return _diode("tvs", float(f"{m[2]}.{m[3] or 0}"), None, int("SM" in m[1]))

def diode(code):
    for read in (_zener_by_number, _zener_by_voltage, _by_position, _by_letter, _schottky, _ultrafast,
                 _bridge, _tvs):
        values = read(code)
        if values and values["max_voltage"]: return values

DIODES = ([f"1N400{n}" for n in range(1, 8)] + [f"1N540{n}" for n in range(9)]
          + ["1N5817", "1N5818", "1N5819", "1N5820", "1N5821", "1N5822"]
          + [f"1N{n}A" for n in range(4728, 4765)] + [f"1N{n}B" for n in range(5226, 5268)]
          + [f"{series}{v}" for series in ("BZX55C", "BZX79C", "BZX85C", "BZX84C", "BZV55C", "BZT52C", "ZMM")
             for v in ("2V7", "3V3", "3V6", "3V9", "4V3", "4V7", "5V1", "5V6", "6V2", "6V8", "7V5", "8V2", "9V1",
                       "10", "12", "15", "18", "24", "30")]
          + [f"UF400{n}" for n in range(1, 8)] + [f"UF540{n}" for n in range(9)]
          + [f"{s}{n}" for s in ("FR10", "FR15", "FR20", "FR30", "RL20") for n in range(1, 8)]
          + [f"{s}{n}" for s in ("HER10", "HER20", "HER30") for n in range(1, 9)]
          + [f"M{n}" for n in range(1, 8)]
          + [f"{s}{n}{v}" for s in ("S", "US", "RS", "ES") for n in "123" for v in "ABDGJKM"
             if s != "ES" or v not in "KM"]
          + [f"SS{n}{v}" for n in "1235" for v in ("2", "3", "4", "5", "6", "8", "10")]
          + [f"{s}{n}{v}" for s in ("SB", "SR") for n in "1235" for v in ("20", "40", "60", "100")]
          + ["MBR0520", "MBR0540", "MBR745", "MBR1045", "MBR1060", "MBR10100", "MBR1645", "MBR2045", "MBR20100",
             "MBR3045", "MBR3060", "MBR4045", "MBRS140", "MBRS340", "MBRS360"]
          + ["MUR120", "MUR160", "MUR420", "MUR460", "MUR820", "MUR860", "MUR1560", "MUR3060", "MURS120", "MURS160"]
          + ["6A05", "6A1", "6A2", "6A4", "6A6", "6A8", "6A10", "10A10"]
          + [f"DB10{n}" for n in range(1, 8)] + ["W04M", "W06M", "W10M", "2W10", "MB2S", "MB4S", "MB6S", "MB10S",
             "DF04M", "DF06M", "DF10M", "KBP206", "KBP210", "KBP307", "GBU406", "GBU806", "GBU4J", "GBU8K", "KBU6J",
             "KBU8K", "KBPC1010", "KBPC2510", "KBPC3510", "KBPC5010"]
          + [f"{s}{v}" for s in ("SMAJ", "SMBJ", "P6KE") for v in ("5.0A", "6.8A", "12A", "15A", "18A", "24A", "33CA")])


# ___ MOSFETS _____________________________________________
def mosfet_guess(code):
    """30N06 = 30 A, N, 60 V. Most makers do this but it's only a guess: nothing guarantees it."""
    m = re.match(r"[A-Z]{0,5}(\d{1,3})([NP])[A-Z]{0,2}(\d{2}|1[0257]0)(?!\d)[A-Z0-9-]*$", code)
    if not m or not int(m[1]) or not int(m[3]): return None
    return {"channel": m[2], "vds_max": int(m[3]) * 10, "id_max": int(m[1])}


# ___ MISCELLANEOUS _______________________________________
_74XX = {
    "00": "quad NAND, DIP-14", "02": "quad NOR, DIP-14", "04": "hex inverter, DIP-14",
    "05": "hex inverter open drain, DIP-14", "06": "hex inverter open collector, DIP-14",
    "07": "hex buffer open collector, DIP-14", "08": "quad AND, DIP-14", "10": "triple 3-input NAND, DIP-14",
    "11": "triple 3-input AND, DIP-14", "14": "hex schmitt inverter, DIP-14", "20": "dual 4-input NAND, DIP-14",
    "21": "dual 4-input AND, DIP-14", "27": "triple 3-input NOR, DIP-14", "30": "8-input NAND, DIP-14",
    "32": "quad OR, DIP-14", "42": "BCD to decimal decoder, DIP-16", "47": "BCD to 7-segment driver, DIP-16",
    "48": "BCD to 7-segment driver, DIP-16", "73": "dual JK flip-flop, DIP-14", "74": "dual D flip-flop, DIP-14",
    "75": "quad D latch, DIP-16", "85": "4-bit comparator, DIP-16", "86": "quad XOR, DIP-14",
    "90": "decade counter, DIP-14", "93": "4-bit binary counter, DIP-14", "107": "dual JK flip-flop, DIP-14",
    "109": "dual JK flip-flop, DIP-16", "112": "dual JK flip-flop, DIP-16", "123": "dual monostable, DIP-16",
    "125": "quad tri-state buffer, DIP-14", "126": "quad tri-state buffer, DIP-14",
    "132": "quad schmitt NAND, DIP-14", "138": "3 to 8 decoder, DIP-16", "139": "dual 2 to 4 decoder, DIP-16",
    "147": "10 to 4 priority encoder, DIP-16", "148": "8 to 3 priority encoder, DIP-16",
    "151": "8-input multiplexer, DIP-16", "153": "dual 4-input multiplexer, DIP-16",
    "154": "4 to 16 decoder, DIP-24", "157": "quad 2-input multiplexer, DIP-16",
    "160": "decade counter, DIP-16", "161": "4-bit binary counter, DIP-16", "163": "4-bit binary counter, DIP-16",
    "164": "8-bit shift register, serial in, DIP-14", "165": "8-bit shift register, parallel in, DIP-16",
    "173": "quad D register, DIP-16", "174": "hex D flip-flop, DIP-16", "175": "quad D flip-flop, DIP-16",
    "181": "4-bit ALU, DIP-24", "189": "64-bit RAM, DIP-16", "190": "up/down decade counter, DIP-16",
    "191": "up/down binary counter, DIP-16", "192": "up/down decade counter, DIP-16",
    "193": "up/down binary counter, DIP-16", "194": "4-bit shift register, DIP-16",
    "221": "dual monostable, DIP-16", "240": "octal inverting buffer, DIP-20", "241": "octal buffer, DIP-20",
    "244": "octal buffer, DIP-20", "245": "octal bus transceiver, DIP-20",
    "257": "quad 2-input multiplexer, DIP-16", "259": "8-bit addressable latch, DIP-16",
    "273": "octal D flip-flop, DIP-20", "283": "4-bit adder, DIP-16", "373": "octal D latch, DIP-20",
    "374": "octal D flip-flop, DIP-20", "390": "dual decade counter, DIP-16",
    "393": "dual 4-bit binary counter, DIP-14", "541": "octal buffer, DIP-20", "573": "octal D latch, DIP-20",
    "574": "octal D flip-flop, DIP-20", "590": "8-bit counter with register, DIP-16",
    "595": "8-bit shift register with latch, DIP-16", "597": "8-bit shift register, parallel in, DIP-16",
    "688": "8-bit comparator, DIP-20",
}
_40XX = {
    "4000": "dual 3-input NOR, DIP-14", "4001": "quad NOR, DIP-14", "4002": "dual 4-input NOR, DIP-14",
    "4006": "18-bit shift register, DIP-14", "4007": "dual complementary pair, DIP-14",
    "4008": "4-bit adder, DIP-16", "4009": "hex inverter, DIP-16", "4010": "hex buffer, DIP-16",
    "4011": "quad NAND, DIP-14", "4012": "dual 4-input NAND, DIP-14", "4013": "dual D flip-flop, DIP-14",
    "4014": "8-bit shift register, DIP-16", "4015": "dual 4-bit shift register, DIP-16",
    "4016": "quad analog switch, DIP-14", "4017": "decade counter, 10 outputs, DIP-16",
    "4018": "divide by N counter, DIP-16", "4019": "quad AND/OR select, DIP-16",
    "4020": "14-bit binary counter, DIP-16", "4021": "8-bit shift register, parallel in, DIP-16",
    "4022": "octal counter, 8 outputs, DIP-16", "4023": "triple 3-input NAND, DIP-14",
    "4024": "7-bit binary counter, DIP-14", "4025": "triple 3-input NOR, DIP-14",
    "4026": "decade counter, 7-segment outputs, DIP-16", "4027": "dual JK flip-flop, DIP-16",
    "4028": "BCD to decimal decoder, DIP-16", "4029": "up/down counter, DIP-16", "4030": "quad XOR, DIP-14",
    "4033": "decade counter, 7-segment outputs, DIP-16", "4035": "4-bit shift register, DIP-16",
    "4040": "12-bit binary counter, DIP-16", "4042": "quad D latch, DIP-16", "4043": "quad SR latch, DIP-16",
    "4044": "quad SR latch, DIP-16", "4046": "PLL, DIP-16", "4047": "monostable/astable, DIP-14",
    "4049": "hex inverting buffer, DIP-16", "4050": "hex buffer, DIP-16",
    "4051": "8-channel analog multiplexer, DIP-16", "4052": "dual 4-channel analog multiplexer, DIP-16",
    "4053": "triple 2-channel analog multiplexer, DIP-16", "4060": "14-bit counter with oscillator, DIP-16",
    "4066": "quad analog switch, DIP-14", "4068": "8-input NAND, DIP-14", "4069": "hex inverter, DIP-14",
    "4070": "quad XOR, DIP-14", "4071": "quad OR, DIP-14", "4072": "dual 4-input OR, DIP-14",
    "4073": "triple 3-input AND, DIP-14", "4075": "triple 3-input OR, DIP-14", "4076": "quad D register, DIP-16",
    "4077": "quad XNOR, DIP-14", "4078": "8-input NOR, DIP-14", "4081": "quad AND, DIP-14",
    "4082": "dual 4-input AND, DIP-14", "4093": "quad schmitt NAND, DIP-14",
    "4094": "8-bit shift register with latch, DIP-16", "4098": "dual monostable, DIP-16",
    "40106": "hex schmitt inverter, DIP-14",
    "4510": "up/down BCD counter, DIP-16", "4511": "BCD to 7-segment driver, DIP-16",
    "4514": "4 to 16 decoder, DIP-24", "4515": "4 to 16 decoder, DIP-24", "4516": "up/down binary counter, DIP-16",
    "4518": "dual BCD counter, DIP-16", "4520": "dual binary counter, DIP-16", "4521": "24-stage divider, DIP-16",
    "4528": "dual monostable, DIP-16", "4538": "dual monostable, DIP-16", "4541": "programmable timer, DIP-14",
    "4543": "BCD to 7-segment driver, DIP-16", "4553": "3-digit BCD counter, DIP-16",
}

def miscellaneous(code):
    m = re.match(r"(?:LM|L|UA|MC|KA|NJM|TA|BA|AN)?7([89])([LM]?)(05|06|08|09|10|12|15|18|24)(?!\d)", code)
    if m:
        current, package = {"L": ("100mA", "TO-92"), "M": ("500mA", "TO-220")}.get(m[2], ("1A", "TO-220"))
        sign = "" if m[1] == "8" else "-"
        return {"details": f"regulator {sign}{int(m[3])}V {current}, {package}"}
    m = re.match(r"(?:AMS|LM|LD|AP|NCP|TLV|REG|SPX|BM)1117[A-Z]*-?(ADJ|\d\.\d|33|50|18|25|12)?", code)
    if m:
        output = m[1] or "ADJ"
        output = "adjustable" if output == "ADJ" else f"{float(output if '.' in output else int(output) / 10):g}V"
        return {"details": f"LDO {output} 1A, SOT-223"}
    m = re.match(r"(?:SN|MC|M|DM|MM|TC|CD|U)?(?:74|54)([A-Z]{0,4})(\d{2,5})(?!\d)", code)
    if m:
        function = _74XX.get(m[2]) or (_40XX.get(m[2]) if m[1] else None)
        return {"details": function} if function else None
    m = re.match(r"(?:CD|HEF|HCF|MC1|TC|BU|K561)?(4[05]\d\d|40106)(?!\d)", code)
    if m and m[1] in _40XX: return {"details": _40XX[m[1]]}

MISCELLANEOUS = (["7805", "7806", "7808", "7809", "7812", "7815", "7824", "78L05", "78L12", "7905", "7912", "79L05",
                  "AMS1117-3.3", "AMS1117-5.0", "AMS1117-ADJ", "LM1117-3.3"]
                 + [f"74HC{n}" for n in _74XX] + [f"74LS{n}" for n in _74XX] + [f"CD{n}" for n in _40XX])


READERS = {"dio": diode, "msc": miscellaneous}
GUESSERS = {"mos": mosfet_guess}
NAMES = {"dio": DIODES, "msc": MISCELLANEOUS}
