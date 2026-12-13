import re
import sqlite3
from .paths import DATA_DIR

DB_PATH = DATA_DIR / "catalogue.db"

SCHEMAS = {
    "res": [("resistance", "REAL"),
            ("tolerance", "REAL"),
            ("power", "REAL"),
            ("bands", "INTEGER"),
            ("smd", "INTEGER"),
            ("package", "TEXT")],
    "cap": [("capacitance", "REAL"),
            ("voltage", "REAL"),
            ("type", "TEXT"),
            ("polarized", "INTEGER"),
            ("smd", "INTEGER"),
            ("package", "TEXT")],
    "ind": [("inductance", "REAL"),
            ("max_current", "REAL"),
            ("dcr", "REAL"),
            ("smd", "INTEGER"),
            ("package", "TEXT")],
    "dio": [("part", "TEXT"),
            ("type", "TEXT"),
            ("max_voltage", "REAL"),
            ("max_current", "REAL"),
            ("smd", "INTEGER")],
    "led": [("color", "TEXT"),
            ("vf", "REAL"),
            ("current", "REAL"),
            ("size", "TEXT"),
            ("smd", "INTEGER")],
    "bjt": [("part", "TEXT"),
            ("polarity", "TEXT"),
            ("vce_max", "REAL"),
            ("ic_max", "REAL"),
            ("package", "TEXT")],
    "mos": [("part", "TEXT"),
            ("channel", "TEXT"),
            ("vds_max", "REAL"),
            ("id_max", "REAL"),
            ("rds_on", "REAL"),
            ("package", "TEXT")],
    "rly": [("coil_voltage", "REAL"),
            ("contact_rating", "TEXT"),
            ("config", "TEXT"),
            ("package", "TEXT")],
    "fus": [("current", "REAL"),
            ("voltage", "REAL"),
            ("type", "TEXT"),
            ("package", "TEXT")],
    "pot": [("max_resistance", "REAL"),
            ("taper", "TEXT"),
            ("type", "TEXT"),
            ("mounting", "TEXT")],
    "msc": [("name", "TEXT"),
            ("details", "TEXT")],
}
COMMON = [("id", "INTEGER PRIMARY KEY AUTOINCREMENT"),
          ("qty", "INTEGER NOT NULL DEFAULT 0"),
          ("notes", "TEXT NOT NULL DEFAULT ''")]

# SI prefixes. Case matters here: m = milli, M = mega.
SI_PREFIXES = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3,
               "k": 1e3, "K": 1e3, "M": 1e6, "G": 1e9}
_PRE  = r"(?P<pre>[Mm][Ee][Gg]|[pnuµmkKMG])?"
_UNIT = r"(?P<unit>(?i:ohms?)|Ω|[RrFfHhVvAaWw]|%)?"
_PLAIN_RE = re.compile(rf"^(?P<num>\d+(?:\.\d*)?|\.\d+)\s*{_PRE}{_UNIT}$")
_RKM_RE   = re.compile(rf"^(?P<a>\d+)(?P<pre>[pnuµmkKMGRr])(?P<b>\d+){_UNIT}$")   # 4k7, 2M2, 4R7
_TOKEN_RE = re.compile(r"^(?:(?P<col>[A-Za-z_]+):)?(?P<op>>=|<=|>|<|=)?(?P<body>.*)$")

# words that mean "this boolean column has this value"
FLAGS = {"smd": ("smd", 1), "smt": ("smd", 1), "tht": ("smd", 0), "polarized": ("polarized", 1)}

REL_TOL = 1e-6   # relative tolerance for numeric comparisons (float noise)


def parse_quantity(text: str):
    """'4k7', '4,7k', '10uF', '100nF', '2.2Meg', '5%' -> list of candidate values, or None."""
    text = text.strip().replace(",", ".")
    m = _PLAIN_RE.match(text)
    if m:
        value, pre = float(m["num"]), m["pre"]
    else:
        m = _RKM_RE.match(text)
        if not m:
            return None
        value, pre = float(f"{m['a']}.{m['b']}"), m["pre"]
        if pre in ("R", "r"):
            pre = None
    if pre:
        value *= SI_PREFIXES.get(pre, 1e6)      # any spelling of "meg" -> 1e6
    if m["unit"] == "%":
        return [value, value / 100]             # tolerance may be stored as 5 or 0.05
    return [value]


def _numeric_alternatives(op, body):
    """-> list of alternatives, each a list of (sql_op, value) that must all hold; None if not numeric."""
    if ".." in body and not op:                 # range: 1k..10k, 1k.. , ..10k
        lo_txt, _, hi_txt = body.partition("..")
        lo = parse_quantity(lo_txt) if lo_txt else None
        hi = parse_quantity(hi_txt) if hi_txt else None
        if (lo_txt and not lo) or (hi_txt and not hi) or not (lo or hi):
            return None
        conds = []
        if lo: conds.append((">=", lo[0]))
        if hi: conds.append(("<=", hi[0]))
        return [conds]
    vals = parse_quantity(body)
    if not vals:
        return None
    if op in (">", ">=", "<", "<="):
        return [[(op, vals[0])]]
    return [[("=", v)] for v in vals]


def _cond(col, op, v):
    e = abs(v) * REL_TOL
    if op == "=":  return f'ABS("{col}" - ?) <= ?', [v, e]
    if op == ">=": return f'"{col}" >= ?', [v - e]
    if op == ">":  return f'"{col}" > ?',  [v + e]
    if op == "<=": return f'"{col}" <= ?', [v + e]
    return f'"{col}" < ?', [v - e]              # "<"

class Database:
    def __init__(self, path=DB_PATH):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        for section, extra in SCHEMAS.items():
            cols = ", ".join(f'"{n}" {t}' for n, t in COMMON + extra)
            self.conn.execute(f'CREATE TABLE IF NOT EXISTS "{section}" ({cols})')
        self.conn.commit()

    @staticmethod
    def columns(section):
        """All column names of a section, common ones first."""
        return [n for n, _ in COMMON + SCHEMAS[section]]

    @staticmethod
    def column_types(section):
        """{column name: SQL type} of a section, common ones first."""
        return dict(COMMON + SCHEMAS[section])

    def _check_columns(self, section, component):
        valid = set(self.columns(section)) - {"id"}
        unknown = set(component) - valid
        if unknown:
            raise ValueError(f"unknown columns for {section!r}: {sorted(unknown)}")

    def add_entry(self, section: str, component: dict) -> int:
        """Returns the id of the new entry."""
        self._check_columns(section, component)

        entry_id = self._insert(section, component)
        self.conn.commit()
        return entry_id

    def _insert(self, section, values) -> int:
        names = ", ".join(f'"{c}"' for c in values)
        marks = ", ".join("?" for _ in values)
        return self.conn.execute(f'INSERT INTO "{section}" ({names}) VALUES ({marks})',
                                 list(values.values())).lastrowid

    def update_entry(self, section: str, entry_id: int, changes: dict):
        """Changes only the given columns."""
        self._check_columns(section, changes)
        if not changes:
            return
        self._update(section, entry_id, changes)
        self.conn.commit()

    def _update(self, section, entry_id, changes):
        assignments = ", ".join(f'"{c}" = ?' for c in changes)
        self.conn.execute(f'UPDATE "{section}" SET {assignments} WHERE id = ?',
                          [*changes.values(), entry_id])

    def delete_entry(self, section: str, entry_id: int):
        self.conn.execute(f'DELETE FROM "{section}" WHERE id = ?', [entry_id])
        self.conn.commit()

    # many entries at once, for transfer.py: if something goes wrong nothing changes
    def apply_changes(self, changes, delete_missing=False):
        """changes: a list of transfer.SectionChanges."""
        with self.conn:
            for change in changes:
                if delete_missing:
                    self.conn.executemany(f'DELETE FROM "{change.section}" WHERE id = ?',
                                          [(entry_id,) for entry_id in change.missing])
                for entry_id, values in change.changed.items():
                    self._update(change.section, entry_id, values)
                # the ones without an id last, so they don't take the id of another one
                for values in sorted(change.new, key=lambda values: "id" not in values):
                    self._insert(change.section, values)

    def replace_sections(self, sections: dict[str, list[dict]]):
        with self.conn:
            for section, entries in sections.items():
                self.conn.execute(f'DELETE FROM "{section}"')
                for entry in entries:
                    self._insert(section, entry)

    def save_copy(self, path):
        copy = sqlite3.connect(path)
        try:
            self.conn.backup(copy)
        finally:
            copy.close()

    def count(self, section: str) -> int:
        return self.conn.execute(f'SELECT COUNT(*) FROM "{section}"').fetchone()[0]

    def total_qty(self, section: str) -> int:
        return self.conn.execute(f'SELECT COALESCE(SUM(qty), 0) FROM "{section}"').fetchone()[0]

    def get_entry(self, section: str, entry_id: int) -> dict:
        return dict(self.conn.execute(f'SELECT * FROM "{section}" WHERE id = ?', [entry_id]).fetchone())

    def common_values(self, section: str, column: str, limit=12) -> list:
        """The values already used in a column, most frequent first."""
        if column not in self.columns(section):
            raise ValueError(f"{section!r} has no column {column!r}")
        rows = self.conn.execute(
            f'SELECT "{column}" FROM "{section}" WHERE "{column}" IS NOT NULL AND "{column}" != \'\' '
            f'GROUP BY "{column}" ORDER BY COUNT(*) DESC, "{column}" LIMIT ?', [limit])
        return [r[0] for r in rows]

    def entries_named(self, section: str, column: str, names, except_id=None) -> list[dict]:
        """The entries with one of these names in a column, in any case. Last added first."""
        if column not in self.columns(section):
            raise ValueError(f"{section!r} has no column {column!r}")
        marks = ", ".join("UPPER(?)" for _ in names)
        rows = self.conn.execute(
            f'SELECT * FROM "{section}" WHERE UPPER("{column}") IN ({marks}) AND id IS NOT ? ORDER BY id DESC',
            [*names, except_id])
        return [dict(r) for r in rows]

    @staticmethod
    def _kinds(section):
        return {n: ("text" if t.startswith("TEXT") else "num") for n, t in COMMON + SCHEMAS[section]}

    def _resolve_column(self, section, name):
        """Exact column name or unique prefix ('tol' -> 'tolerance'); None if unknown/ambiguous."""
        name, cols = name.lower(), self.columns(section)
        if name in cols:
            return name
        hits = [c for c in cols if c.startswith(name)]
        return hits[0] if len(hits) == 1 else None

    def _token_clause(self, section, token):
        """One search token -> (sql, params). Columns inside a token are OR-ed."""
        kinds = self._kinds(section)
        col, op, body = None, None, token

        m = _TOKEN_RE.match(token)
        if m:
            scope = self._resolve_column(section, m["col"]) if m["col"] else None
            if scope or not m["col"]:           # unknown "foo:" prefix -> treat the whole token as text
                col, op, body = scope, m["op"], m["body"]
        if not body:                            # "res:" or ">" typed so far -> ignore for now
            return None, []

        if col:
            text_cols = [col] if kinds[col] == "text" else []
            num_cols  = [col] if kinds[col] == "num" else []
        else:                                   # unscoped numbers only hit real-valued columns
            text_cols = [c for c, k in kinds.items() if k == "text"]
            num_cols  = [n for n, t in SCHEMAS[section] if t == "REAL"]

        parts, params = [], []

        alts = _numeric_alternatives(op, body)
        if alts:
            for c in num_cols:
                or_parts = []
                for conds in alts:
                    and_parts = []
                    for sop, v in conds:
                        sql, p = _cond(c, sop, v)
                        and_parts.append(sql)
                        params += p
                    or_parts.append("(" + " AND ".join(and_parts) + ")")
                parts.append("(" + " OR ".join(or_parts) + ")")

        if not col and op is None and body.lower() in FLAGS:
            flag_col, flag_val = FLAGS[body.lower()]
            if flag_col in kinds:
                parts.append(f'"{flag_col}" = ?')
                params.append(flag_val)

        if op is None or alts is None:          # plain text match (case-insensitive for ASCII)
            like = "%" + body.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
            for c in text_cols:
                parts.append(f'"{c}" LIKE ? ESCAPE \'!\'')
                params.append(like)

        return (" OR ".join(parts) or "0"), params

    def get_entries(self, section: str, search=None, order="id", descending=False) -> list[dict]:
        if section not in SCHEMAS:
            return []
        if order not in self.columns(section):
            raise ValueError(f"{section!r} has no column {order!r}")

        sql = f'SELECT * FROM "{section}"'
        params = []
        where = []
        for token in (search or "").split():
            clause, p = self._token_clause(section, token)
            if clause:
                where.append(f"({clause})")
                params += p
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += f' ORDER BY "{order}" {"DESC" if descending else "ASC"}'

        return [dict(r) for r in self.conn.execute(sql, params)]

    def close(self):
        self.conn.close()
