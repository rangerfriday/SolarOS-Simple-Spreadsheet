# MicroPython Terminal Spreadsheet Application
# Solar OS MicroPython terminals

import sys
import solaros
import gc


from solaros import tui



ESC = ""
CLEAR_SCREEN = "\x13"
HIDE_CURSOR = ESC
SHOW_CURSOR = ESC
REV_VIDEO = "\x12"
BOLD = "\x11"
RESET = "\x10"




def is_alpha(ch):
    return ("A" <= ch <= "Z") or ("a" <= ch <= "z")


def is_digit(ch):
    return "0" <= ch <= "9"


def is_alnum(ch):
    return is_alpha(ch) or is_digit(ch)


def is_digits_only(s):
    if not s:
        return False
    for ch in s:
        if not is_digit(ch):
            return False
    return True


def pad_right(s, width, fill=" "):
    if len(s) >= width:
        return s
    return s + (fill * (width - len(s)))


def pad_left(s, width, fill=" "):
    if len(s) >= width:
        return s
    return (fill * (width - len(s))) + s


def trim_spaces(s):
    start = 0
    end = len(s)
    while start < end and s[start] in (" ", "\t", "\r", "\n"):
        start += 1
    while end > start and s[end - 1] in (" ", "\t", "\r", "\n"):
        end -= 1
    return s[start:end]


def rtrim_chars(s, chars):
    end = len(s)
    while end > 0 and s[end - 1] in chars:
        end -= 1
    return s[:end]


def move_cursor(r, c):
    return ESC + "\x14" + f"{r:04d}" + f"{c:04d}"


def col_to_name(idx):
    if idx < 0:
        return "#REF!"
    name = ""
    while idx >= 0:
        name = chr(idx % 26 + 65) + name
        idx = idx // 26 - 1
    return name


def name_to_col(name):
    if not name:
        return -1
    idx = 0
    for ch in name.upper():
        if "A" <= ch <= "Z":
            idx = idx * 26 + (ord(ch) - 64)
        else:
            return -1
    return idx - 1

def parse_cell_ref(ref):
    ref = trim_spaces(ref).upper()
    if not ref:
        return None
    if ref.startswith("$"):
        ref = ref[1 + 0:]
    i = 0
    while i < len(ref) and "A" <= ref[i] <= "Z":
        i += 1
    if i == 0 or i == len(ref):
        return None
    col_str = ref[:i]
    rest = ref[i:]
    if rest.startswith("$"):
        rest = rest[1 + 0:]
    if not is_digits_only(rest):
        return None
    c = name_to_col(col_str)
    r = int(rest) - 1
    if c < 0 or r < 0:
        return None
    return (r, c)


def parse_cell_ref_with_locks(token):
    """Parses optional $ locks like $A$1, $A1, A$1, A1.
    Returns (r, c, lock_col, lock_row) or None.
    """
    if not token:
        return None
    idx = 0
    lock_col = False
    if idx < len(token) and token[idx] == "$":
        lock_col = True
        idx += 1
    col_start = idx
    while idx < len(token) and is_alpha(token[idx]):
        idx += 1
    if idx == col_start or idx >= len(token):
        return None
    col_str = token[col_start:idx].upper()
    lock_row = False
    if idx < len(token) and token[idx] == "$":
        lock_row = True
        idx += 1
    row_str = token[idx:]
    if not is_digits_only(row_str):
        return None
    c = name_to_col(col_str)
    r = int(row_str) - 1
    if c < 0 or r < 0:
        return None
    return (r, c, lock_col, lock_row)


def format_cell_ref_with_locks(r, c, lock_col, lock_row):
    if r < 0 or c < 0:
        return "#REF!"
    prefix_c = "$" if lock_col else ""
    prefix_r = "$" if lock_row else ""
    return prefix_c + col_to_name(c) + prefix_r + str(r + 1)


def shift_formula_refs(formula, mode, index=0, delta=0, row_offset=0, col_offset=0):
    """Shifts cell references inside a formula string outside double quotes.
    mode:
      'insert_row', 'delete_row', 'insert_col', 'delete_col', 'copy'
    """
    if not formula.startswith("="):
        return formula
    expr = formula[1 + 0:]
    out = []
    i = 0
    n = len(expr)
    in_quotes = False

    while i < n:
        ch = expr[i]
        if ch == '"':
            in_quotes = not in_quotes
            out.append(ch)
            i += 1
            continue

        if in_quotes:
            out.append(ch)
            i += 1
            continue

        is_ref_start = (ch == "$") or is_alpha(ch)
        prev_ok = (i == 0) or (not is_alnum(expr[i - 1]) and expr[i - 1] not in ("_", "$"))

        if is_ref_start and prev_ok:
            j = i
            while j < n and (is_alnum(expr[j]) or expr[j] in ("_", "$")):
                j += 1
            token = expr[i:j]
            next_is_paren = (j < n and expr[j] == "(")
            parsed = None if next_is_paren else parse_cell_ref_with_locks(token)
            if parsed is not None:
                r, c, lock_c, lock_r = parsed
                invalid = False
                if mode == "insert_row":
                    if r >= index:
                        r += 1
                elif mode == "delete_row":
                    if r == index:
                        invalid = True
                    elif r > index:
                        r -= 1
                elif mode == "insert_col":
                    if c >= index:
                        c += 1
                elif mode == "delete_col":
                    if c == index:
                        invalid = True
                    elif c > index:
                        c -= 1
                elif mode == "copy":
                    if not lock_r:
                        r += row_offset
                    if not lock_c:
                        c += col_offset
                    if r < 0 or c < 0:
                        invalid = True

                if invalid:
                    out.append("#REF!")
                else:
                    out.append(format_cell_ref_with_locks(r, c, lock_c, lock_r))
                i = j
                continue

        out.append(ch)
        i += 1

    return "=" + "".join(out)

def split_args(arg_str):
    """Splits comma-separated arguments respecting parentheses and double quotes."""
    args = []
    curr = []
    depth = 0
    in_quotes = False
    for ch in arg_str:
        if ch == '"':
            in_quotes = not in_quotes
            curr.append(ch)
        elif not in_quotes:
            if ch == "(":
                depth += 1
                curr.append(ch)
            elif ch == ")":
                depth -= 1
                curr.append(ch)
            elif ch == "," and depth == 0:
                args.append(trim_spaces("".join(curr)))
                curr = []
            else:
                curr.append(ch)
        else:
            curr.append(ch)
    if curr or arg_str.endswith(","):
        args.append(trim_spaces("".join(curr)))
    return args


def extract_func_call(expr, func_name):
    """Finds func_name(...) handling nested parentheses.
    Returns (start_idx, end_idx, inner_str) or None.
    """
    upper_expr = expr.upper()
    target = func_name.upper() + "("
    in_quotes = False
    i = 0
    n = len(expr)
    while i < n:
        if expr[i] == '"':
            in_quotes = not in_quotes
        elif not in_quotes and upper_expr.startswith(target, i):
            if i == 0 or not (is_alnum(expr[i - 1]) or expr[i - 1] == "_"):
                start = i
                depth = 0
                q = False
                j = i + len(target) - 1
                while j < n:
                    if expr[j] == '"':
                        q = not q
                    elif not q:
                        if expr[j] == "(":
                            depth += 1
                        elif expr[j] == ")":
                            depth -= 1
                            if depth == 0:
                                return (start, j + 1, expr[i + len(target):j])
                    j += 1
        i += 1
    return None


def split_top_level_op(expr):
    """Finds top-level comparison operator outside quotes/parens."""
    ops = ["<=", ">=", "<>", "!=", "=", "<", ">"]
    depth = 0
    in_quotes = False
    i = 0
    n = len(expr)
    while i < n:
        ch = expr[i]
        if ch == '"':
            in_quotes = not in_quotes
            i += 1
        elif not in_quotes:
            if ch == "(":
                depth += 1
                i += 1
            elif ch == ")":
                depth -= 1
                i += 1
            elif depth == 0:
                for op in ops:
                    if expr.startswith(op, i):
                        return (trim_spaces(expr[:i]), op, trim_spaces(expr[i + len(op):]))
                i += 1
            else:
                i += 1
        else:
            i += 1
    return None


def wildcard_match(text, pattern):
    """Case-insensitive wildcard match supporting * and ? without regex."""
    t = text.lower()
    p = pattern.lower()
    ti = 0
    pi = 0
    star_idx = -1
    match_idx = 0
    while ti < len(t):
        if pi < len(p) and (p[pi] == "?" or p[pi] == t[ti]):
            ti += 1
            pi += 1
        elif pi < len(p) and p[pi] == "*":
            star_idx = pi
            match_idx = ti
            pi += 1
        elif star_idx != -1:
            pi = star_idx + 1
            match_idx += 1
            ti = match_idx
        else:
            return False
    while pi < len(p) and p[pi] == "*":
        pi += 1
    return pi == len(p)


def pure_sqrt(x):
    if x < 0:
        return None
    if x == 0:
        return 0.0
    guess = x / 2.0 if x > 1 else 1.0
    for _ in range(40):
        next_g = 0.5 * (guess + x / guess)
        if abs(next_g - guess) < 1e-12:
            return next_g
        guess = next_g
    return guess

class Spreadsheet:
    SCREEN_HEIGHT, SCREEN_WIDTH = tui.size()
    DEFAULT_COL_WIDTH = 3
    MIN_COL_WIDTH = 3
    MAX_COL_WIDTH = int(SCREEN_WIDTH / 2)

    def __init__(self, rows=4, cols=4):
        self.rows = rows
        self.cols = cols
        self.cells = {}
        self.col_widths = {}
        self.default_width = self.DEFAULT_COL_WIDTH
        self.cur_r = 0
        self.cur_c = 0
        self.scroll_r = 0
        self.scroll_c = 0
        self.view_rows = max(1, self.SCREEN_HEIGHT - 5)
        self.status_msg = "Ready. Arrows/hjkl move | Enter/e edit | ? help | q quit"
        self.undo_stack = []
        self.filename = "sheet.csv"
        self.clipboard = None  # (raw_str, src_r, src_c)

    def write_out(self, s):
        sl=0
        scy=0
        for line in s.splitlines():
            sp=0
            scx=0
            padd=0
            sl += 1
            inc=1
            tmode=0
            txl=len(line)
            ss=["\x13","\x10","\x11","\x12","\x14"]
            contains = any (sub in line for sub in ss)
            if contains:
                while sp < txl:
                    curr_char=line[sp]
                    if curr_char == "\x13":
                        tui.clear()
                        scx=0
                        scy=0
                    if curr_char == "\x10": 
                        tmode=0
                        inc=0
                    if curr_char == "\x11": 
                        inc=0
                        tmode=1
                    if curr_char == "\x12": 
                        inc=0
                        tmode=2
                    if curr_char == "\x15":
                        for padd in range (scx,self.SCREEN_WIDTH):
                            tui.move(scy,padd)
                            print (" ")
                        inc=0
                        tui.move(scy,scx)
                    if curr_char == "\x14":
                        inc=0
                        scx=int(line[sp+1]+line[sp+2]+line[sp+3]+line[sp+4])
                        scy=int(line[sp+5]+line[sp+6]+line[sp+7]+line[sp+8])
                        sp += 8
                        tmode=0
                        tui.putch(1,1,scx)
                    tui.putch(scy,scx,curr_char,tmode)
                    sp += 1
                    scx += inc
                    inc = 1
                for padd in range (scx,self.SCREEN_WIDTH):
                    tui.addstr(scy,padd," ")
                tui.move(scy,scx)
                scy +=1
            if not contains:
                tui.addstr(scy,scx, line)
                padd=self.SCREEN_WIDTH-len(line)
                tui.addstr(scy,len(line)," "*padd)
                scy += 1

    def read_byte(self):
        ch = tui.getch(88000)
        if not ch:
            return ""
            exit
        if ch == tui.KEY_UP:
            ch = "\x10"
            ch = ord(ch)
        if ch == tui.KEY_DOWN:
            ch = "\x11"
            ch = ord(ch)
        if ch == tui.KEY_LEFT:
            ch = "\x12"
            ch = ord(ch)
        if ch == tui.KEY_RIGHT:
            ch = "\x13"
            ch = ord(ch)
        if ch == tui.KEY_PAGE_UP:
            ch = "\x15"
            ch = ord(ch)
        if ch == tui.KEY_PAGE_DOWN:
            ch = "\x16"
            ch = ord(ch)
        if ch == tui.KEY_DELETE:
            ch = "\x14"
            ch = ord(ch)
        if ch == tui.KEY_ESCAPE:
            ch = "\x09"
            ch = ord(ch)

        return chr(ch)
#        return ch

    def get_col_width(self, c):
        return self.col_widths.get(c, self.default_width)

    def auto_fit_col(self, c, record_undo=True):
        if record_undo:
            self.save_undo()
        max_len = max(self.MIN_COL_WIDTH, len(col_to_name(c)) + 1)
        for (r, col_idx) in self.cells.keys():
            if col_idx == c:
                disp = self.format_display(self.eval_cell(r, c))
                if len(disp) > max_len:
                    max_len = len(disp)
        self.col_widths[c] = min(self.MAX_COL_WIDTH, max_len+2)
        if record_undo:
            self.status_msg = "Auto-fit column " + col_to_name(c) + " (" + str(self.col_widths[c]) + ")."

    def auto_fit_all(self, record_undo=True):
        if record_undo:
            self.save_undo()
        used_cols = set(c for (_, c) in self.cells.keys())
        for c in range(self.cols):
            if c in used_cols or c in self.col_widths:
                self.auto_fit_col(c, record_undo=False)
        if record_undo:
            self.status_msg = "Auto-fit all columns."

    def save_undo(self):
        snapshot = (
            self.rows,
            self.cols,
            dict(self.cells),
            dict(self.col_widths),
        )
        self.undo_stack.append(snapshot)
        if len(self.undo_stack) > 25:
            self.undo_stack.pop(0)

    def undo(self):
        if not self.undo_stack:
            self.status_msg = "Nothing to undo."
            return
        self.rows, self.cols, self.cells, self.col_widths = self.undo_stack.pop()
        self.cur_r = min(self.cur_r, self.rows - 1)
        self.cur_c = min(self.cur_c, self.cols - 1)
        self.status_msg = "Undid last action."

    def expand_grid_if_needed(self, r, c):
        if r >= self.rows:
            self.rows = r + 1
        if c >= self.cols:
            self.cols = c + 1

    def set_cell(self, ref, value, record_undo=False):
        """Sets a cell by reference string (e.g. 'D2') and value (e.g. '=B2 * C2' or 42)."""
        parsed = parse_cell_ref(ref)
        if not parsed:
            self.status_msg = "Invalid cell reference: " + str(ref)
            return False
        r, c = parsed
        if record_undo:
            self.save_undo()
        self.expand_grid_if_needed(r, c)
        val_str = "" if value is None else str(value)
        if val_str == "":
            self.cells.pop((r, c), None)
        else:
            self.cells[(r, c)] = val_str
        return True


    def parse_range_bounds(self, range_str):
        if ":" not in range_str:
            c1 = parse_cell_ref(range_str)
            if not c1:
                return None
            return (c1[0 + 0], c1[1 + 0], c1[0 + 0], c1[1 + 0])
        p1, p2 = range_str.split(":", 1)
        c1 = parse_cell_ref(p1)
        c2 = parse_cell_ref(p2)
        if not c1 or not c2:
            return None
        return (min(c1[0 + 0], c2[0 + 0]), min(c1[1 + 0], c2[1 + 0]), max(c1[0 + 0], c2[0 + 0]), max(c1[1 + 0], c2[1 + 0]))

    def get_range_values(self, r1, c1, r2, c2, visited):
        r_start, r_end = min(r1, r2), max(r1, r2)
        c_start, c_end = min(c1, c2), max(c1, c2)
        vals = []
        for r in range(r_start, r_end + 1):
            for c in range(c_start, c_end + 1):
                v = self.eval_cell(r, c, visited)
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    vals.append(v)
        return vals

    def matches_criteria(self, cell_val, crit_val):
        if isinstance(crit_val, (int, float)) and not isinstance(crit_val, bool):
            return isinstance(cell_val, (int, float)) and not isinstance(cell_val, bool) and cell_val == crit_val

        crit_str = trim_spaces(str(crit_val))
        for op in ("<=", ">=", "<>", "!=", "=", "<", ">"):
            if crit_str.startswith(op):
                rhs_raw = trim_spaces(crit_str[len(op):])
                try:
                    rhs_num = float(rhs_raw) if "." in rhs_raw else int(rhs_raw)
                except ValueError:
                    rhs_num = None

                if rhs_num is not None:
                    if not isinstance(cell_val, (int, float)) or isinstance(cell_val, bool):
                        return op in ("<>", "!=")
                    if op == "=":
                        return cell_val == rhs_num
                    if op in ("<>", "!="):
                        return cell_val != rhs_num
                    if op == "<":
                        return cell_val < rhs_num
                    if op == ">":
                        return cell_val > rhs_num
                    if op == "<=":
                        return cell_val <= rhs_num
                    if op == ">=":
                        return cell_val >= rhs_num
                else:
                    c_str = str(cell_val)
                    if op == "=":
                        return wildcard_match(c_str, rhs_raw)
                    if op in ("<>", "!="):
                        return not wildcard_match(c_str, rhs_raw)
                    if op == "<":
                        return c_str.lower() < rhs_raw.lower()
                    if op == ">":
                        return c_str.lower() > rhs_raw.lower()
                    if op == "<=":
                        return c_str.lower() <= rhs_raw.lower()
                    if op == ">=":
                        return c_str.lower() >= rhs_raw.lower()

        return wildcard_match(str(cell_val), crit_str)

    # --- Spreadsheet Built-In Functions ---
    def eval_instr(self, inner_str, visited):
        args = split_args(inner_str)
        if len(args) < 2 or len(args) > 4:
            return "#VALUE!"
        start_pos = 1
        compare = 0
        if len(args) == 2:
            s1_raw, s2_raw = args[0 + 0], args[1 + 0]
        elif len(args) == 3:
            first_val = self.eval_expr(args[0 + 0], visited)
            if isinstance(first_val, (int, float)) and not isinstance(first_val, bool):
                start_pos = int(first_val)
                s1_raw, s2_raw = args[1 + 0], args[2 + 0]
            else:
                s1_raw, s2_raw = args[0 + 0], args[1 + 0]
                cmp_val = self.eval_expr(args[2 + 0], visited)
                if not isinstance(cmp_val, (int, float)):
                    return "#VALUE!"
                compare = int(cmp_val)
        else:
            st_val = self.eval_expr(args[0 + 0], visited)
            cmp_val = self.eval_expr(args[3 + 0], visited)
            if not isinstance(st_val, (int, float)) or not isinstance(cmp_val, (int, float)):
                return "#VALUE!"
            start_pos = int(st_val)
            s1_raw, s2_raw = args[1 + 0], args[2 + 0]
            compare = int(cmp_val)

        if start_pos < 1:
            return "#VALUE!"
        s1 = self.eval_expr(s1_raw, visited)
        s2 = self.eval_expr(s2_raw, visited)
        if isinstance(s1, str) and s1.startswith("#"):
            return s1
        if isinstance(s2, str) and s2.startswith("#"):
            return s2
        s1 = str(s1) if s1 is not None else ""
        s2 = str(s2) if s2 is not None else ""
        if start_pos > len(s1):
            return 0
        if len(s2) == 0:
            return start_pos
        haystack = s1 if compare == 0 else s1.lower()
        needle = s2 if compare == 0 else s2.lower()
        idx = haystack.find(needle, start_pos - 1)
        return idx + 1 if idx != -1 else 0

    def eval_if(self, inner_str, visited):
        args = split_args(inner_str)
        if len(args) < 2 or len(args) > 3:
            return "#VALUE!"
        cond_res = self.eval_condition(args[0 + 0], visited)
        if isinstance(cond_res, str) and cond_res.startswith("#"):
            return cond_res
        if cond_res:
            return self.eval_expr(args[1 + 0], visited)
        if len(args) == 2:
            return False
        return self.eval_expr(args[2 + 0], visited)

    def eval_logical_comb(self, fn, inner_str, visited):
        args = split_args(inner_str)
        if not args or (fn == "NOT" and len(args) != 1):
            return "#VALUE!"
        results = []
        for a in args:
            r = self.eval_condition(a, visited)
            if isinstance(r, str) and r.startswith("#"):
                return r
            results.append(bool(r))
        if fn == "AND":
            return all(results)
        if fn == "OR":
            return any(results)
        return not results[0 + 0]

    def eval_string_func(self, fn, inner_str, visited):
        args = split_args(inner_str)
        if fn in ("LEN", "UPPER", "LOWER", "TRIM"):
            if len(args) != 1:
                return "#VALUE!"
            v = self.eval_expr(args[0 + 0], visited)
            if isinstance(v, str) and v.startswith("#"):
                return v
            s = str(v)
            if fn == "LEN":
                return len(s)
            if fn == "UPPER":
                return s.upper()
            if fn == "LOWER":
                return s.lower()
            return trim_spaces(s)

        if fn in ("LEFT", "RIGHT"):
            if len(args) < 1 or len(args) > 2:
                return "#VALUE!"
            v = self.eval_expr(args[0 + 0], visited)
            if isinstance(v, str) and v.startswith("#"):
                return v
            s = str(v)
            n = 1
            if len(args) == 2:
                nv = self.eval_expr(args[1 + 0], visited)
                if not isinstance(nv, (int, float)) or int(nv) < 0:
                    return "#VALUE!"
                n = int(nv)
            if n == 0:
                return ""
            return s[:n] if fn == "LEFT" else s[-n:]

        if fn == "MID":
            if len(args) != 3:
                return "#VALUE!"
            v = self.eval_expr(args[0 + 0], visited)
            st = self.eval_expr(args[1 + 0], visited)
            ln = self.eval_expr(args[2 + 0], visited)
            if isinstance(v, str) and v.startswith("#"):
                return v
            if not isinstance(st, (int, float)) or not isinstance(ln, (int, float)):
                return "#VALUE!"
            st_i, ln_i = int(st), int(ln)
            if st_i < 1 or ln_i < 0:
                return "#VALUE!"
            s = str(v)
            return s[st_i - 1:st_i - 1 + ln_i]

        if fn in ("REPLACE", "SUBSTITUTE"):
            if len(args) < 3 or len(args) > 4:
                return "#VALUE!"
            v = self.eval_expr(args[0 + 0], visited)
            old_v = self.eval_expr(args[1 + 0], visited)
            new_v = self.eval_expr(args[2 + 0], visited)
            if isinstance(v, str) and v.startswith("#"):
                return v
            s = str(v)
            old_s = str(old_v)
            new_s = str(new_v)
            if len(args) == 4:
                cnt = self.eval_expr(args[3 + 0], visited)
                if not isinstance(cnt, (int, float)) or int(cnt) < 1:
                    return "#VALUE!"
                return s.replace(old_s, new_s, int(cnt))
            return s.replace(old_s, new_s)

        return "#ERR!"

    def eval_math_func(self, fn, inner_str, visited):
        args = split_args(inner_str)
        if fn in ("ABS", "INT", "SQRT"):
            if len(args) != 1:
                return "#VALUE!"
            v = self.eval_expr(args[0 + 0], visited)
            if isinstance(v, str) and v.startswith("#"):
                return v
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                return "#VALUE!"
            if fn == "ABS":
                return abs(v)
            if fn == "INT":
                iv = int(v)
                return iv - 1 if (v < 0 and v != iv) else iv
            res = pure_sqrt(v)
            return "#NUM!" if res is None else res

        if fn == "ROUND":
            if len(args) < 1 or len(args) > 2:
                return "#VALUE!"
            v = self.eval_expr(args[0 + 0], visited)
            if not isinstance(v, (int, float)) or isinstance(v, bool):
                return "#VALUE!"
            digits = 0
            if len(args) == 2:
                dv = self.eval_expr(args[1 + 0], visited)
                if not isinstance(dv, (int, float)):
                    return "#VALUE!"
                digits = int(dv)
            return round(v, digits) if digits > 0 else int(round(v, digits))

        if fn == "MOD":
            if len(args) != 2:
                return "#VALUE!"
            n = self.eval_expr(args[0 + 0], visited)
            d = self.eval_expr(args[1 + 0], visited)
            if not isinstance(n, (int, float)) or not isinstance(d, (int, float)):
                return "#VALUE!"
            if d == 0:
                return "#DIV/0!"
            return n % d

        return "#ERR!"

    def eval_cond_agg(self, fn, inner_str, visited):
        args = split_args(inner_str)
        if fn == "COUNTIF":
            if len(args) != 2:
                return "#VALUE!"
            bounds = self.parse_range_bounds(args[0 + 0])
            if not bounds:
                return "#REF!"
            crit = self.eval_expr(args[1 + 0], visited)
            r1, c1, r2, c2 = bounds
            count = 0
            for r in range(r1, r2 + 1):
                for c in range(c1, c2 + 1):
                    val = self.eval_cell(r, c, visited)
                    if self.matches_criteria(val, crit):
                        count += 1
            return count

        if fn == "SUMIF":
            if len(args) < 2 or len(args) > 3:
                return "#VALUE!"
            bounds = self.parse_range_bounds(args[0 + 0])
            if not bounds:
                return "#REF!"
            crit = self.eval_expr(args[1 + 0], visited)
            r1, c1, r2, c2 = bounds
            if len(args) == 3:
                sbounds = self.parse_range_bounds(args[2 + 0])
                if not sbounds:
                    return "#REF!"
                sr1, sc1, _, _ = sbounds
            else:
                sr1, sc1 = r1, c1

            total = 0
            for dr in range(r2 - r1 + 1):
                for dc in range(c2 - c1 + 1):
                    val = self.eval_cell(r1 + dr, c1 + dc, visited)
                    if self.matches_criteria(val, crit):
                        sval = self.eval_cell(sr1 + dr, sc1 + dc, visited)
                        if isinstance(sval, (int, float)) and not isinstance(sval, bool):
                            total += sval
            return total

        return "#ERR!"

    def eval_vlookup(self, inner_str, visited):
        args = split_args(inner_str)
        if len(args) < 3 or len(args) > 4:
            return "#VALUE!"
        key = self.eval_expr(args[0 + 0], visited)
        if isinstance(key, str) and key.startswith("#"):
            return key
        bounds = self.parse_range_bounds(args[1 + 0])
        if not bounds:
            return "#REF!"
        col_idx = self.eval_expr(args[2 + 0], visited)
        if not isinstance(col_idx, (int, float)):
            return "#VALUE!"
        col_idx = int(col_idx)
        r1, c1, r2, c2 = bounds
        if col_idx < 1 or c1 + col_idx - 1 > c2:
            return "#REF!"

        approx = False
        if len(args) == 4:
            ap = self.eval_expr(args[3 + 0], visited)
            approx = bool(ap) if not isinstance(ap, str) else (ap.upper() == "TRUE")

        target_c = c1 + col_idx - 1
        if not approx:
            for r in range(r1, r2 + 1):
                cell_v = self.eval_cell(r, c1, visited)
                if isinstance(key, str) and isinstance(cell_v, str):
                    if wildcard_match(cell_v, key):
                        return self.eval_cell(r, target_c, visited)
                elif cell_v == key:
                    return self.eval_cell(r, target_c, visited)
            return "#N/A"
        else:
            best_r = None
            for r in range(r1, r2 + 1):
                cell_v = self.eval_cell(r, c1, visited)
                try:
                    if cell_v <= key:
                        best_r = r
                except TypeError:
                    continue
            if best_r is None:
                return "#N/A"
            return self.eval_cell(best_r, target_c, visited)

    def eval_condition(self, cond_expr, visited):
        split_res = split_top_level_op(cond_expr)
        if split_res is None:
            val = self.eval_expr(cond_expr, visited)
            if isinstance(val, str) and val.startswith("#"):
                return val
            if isinstance(val, bool):
                return val
            if isinstance(val, (int, float)):
                return val != 0
            if isinstance(val, str):
                u = trim_spaces(val).upper()
                if u == "TRUE":
                    return True
                if u in ("FALSE", ""):
                    return False
                return "#VALUE!"
            return bool(val)

        left_str, op, right_str = split_res
        left = self.eval_expr(left_str, visited)
        right = self.eval_expr(right_str, visited)
        if isinstance(left, str) and left.startswith("#"):
            return left
        if isinstance(right, str) and right.startswith("#"):
            return right

        if left == "" and isinstance(right, (int, float)):
            left = 0
        elif right == "" and isinstance(left, (int, float)):
            right = 0

        if isinstance(left, str) and isinstance(right, str):
            l_cmp, r_cmp = left.lower(), right.lower()
        else:
            l_cmp, r_cmp = left, right

        try:
            if op == "=":
                return l_cmp == r_cmp
            if op in ("<>", "!="):
                return l_cmp != r_cmp
            if op == "<":
                return l_cmp < r_cmp
            if op == ">":
                return l_cmp > r_cmp
            if op == "<=":
                return l_cmp <= r_cmp
            if op == ">=":
                return l_cmp >= r_cmp
        except TypeError:
            return False
        return "#VALUE!"

    def _substitute_func(self, expr, fn_name, handler, visited):
        while True:
            match = extract_func_call(expr, fn_name)
            if not match:
                return expr, False, None
            s, e, inner = match
            res = handler(inner, visited)
            if isinstance(res, str) and res.startswith("#"):
                return expr, True, res
            if s == 0 and e == len(expr):
                return expr, True, res
            if isinstance(res, bool):
                rep = "True" if res else "False"
            elif isinstance(res, str):
                rep = '"' + res.replace('"', '\\"') + '"'
            else:
                rep = str(res)
            expr = expr[:s] + rep + expr[e:]

    def eval_expr(self, expr, visited):
        expr = trim_spaces(expr)
        if not expr:
            return ""
        if expr == "#REF!":
            return "#REF!"

        if len(expr) >= 2 and expr[0 + 0] == '"' and expr[-1] == '"':
            inner = expr[1:-1]
            if '"' not in inner.replace('""', ""):
                return inner.replace('""', '"')

        upper = expr.upper()
        if upper == "TRUE":
            return True
        if upper == "FALSE":
            return False

        try:
            return float(expr) if "." in expr else int(expr)
        except ValueError:
            pass

        # 1. Conditional & Logical
        expr, done, val = self._substitute_func(expr, "IF", self.eval_if, visited)
        if done:
            return val
        for lfn in ("AND", "OR", "NOT"):
            expr, done, val = self._substitute_func(
                expr, lfn, lambda inn, vis, f=lfn: self.eval_logical_comb(f, inn, vis), visited
            )
            if done:
                return val

        # 2. String functions & InStr
        expr, done, val = self._substitute_func(expr, "INSTR", self.eval_instr, visited)
        if done:
            return val
        for sfn in ("LEFT", "RIGHT", "MID", "LEN", "UPPER", "LOWER", "TRIM", "REPLACE", "SUBSTITUTE"):
            expr, done, val = self._substitute_func(
                expr, sfn, lambda inn, vis, f=sfn: self.eval_string_func(f, inn, vis), visited
            )
            if done:
                return val

        # 3. Math functions
        for mfn in ("ROUND", "ABS", "INT", "MOD", "SQRT"):
            expr, done, val = self._substitute_func(
                expr, mfn, lambda inn, vis, f=mfn: self.eval_math_func(f, inn, vis), visited
            )
            if done:
                return val

        # 4. Conditional Aggregation & VLOOKUP
        for cfn in ("COUNTIF", "SUMIF"):
            expr, done, val = self._substitute_func(
                expr, cfn, lambda inn, vis, f=cfn: self.eval_cond_agg(f, inn, vis), visited
            )
            if done:
                return val
        expr, done, val = self._substitute_func(expr, "VLOOKUP", self.eval_vlookup, visited)
        if done:
            return val

        # 5. Range Aggregations
        for fn in ("SUM", "AVG", "AVERAGE", "MIN", "MAX", "COUNT"):
            while True:
                match = extract_func_call(expr, fn)
                if not match:
                    break
                s, e, inner = match
                vals = []
                for part in split_args(inner):
                    if ":" in part:
                        bounds = self.parse_range_bounds(part)
                        if not bounds:
                            return "#REF!"
                        vals.extend(self.get_range_values(bounds[0 + 0], bounds[1 + 0], bounds[2 + 0], bounds[3 + 0], visited))
                    else:
                        v = self.eval_expr(part, visited)
                        if isinstance(v, (int, float)) and not isinstance(v, bool):
                            vals.append(v)
                if fn == "SUM":
                    ans = sum(vals)
                elif fn in ("AVG", "AVERAGE"):
                    ans = sum(vals) / len(vals) if vals else 0
                elif fn == "MIN":
                    ans = min(vals) if vals else 0
                elif fn == "MAX":
                    ans = max(vals) if vals else 0
                else:
                    ans = len(vals)

                if s == 0 and e == len(expr):
                    return ans
                expr = expr[:s] + str(ans) + expr[e:]

        # 6. Single Cell Reference
        single_ref = parse_cell_ref(expr)
        if single_ref is not None:
            return self.eval_cell(single_ref[0 + 0], single_ref[1 + 0], visited)

        # 7. Substitute remaining cell refs
        out = []
        i = 0
        n = len(expr)
        in_quotes = False
        while i < n:
            ch = expr[i]
            if ch == '"':
                in_quotes = not in_quotes
                out.append(ch)
                i += 1
            elif not in_quotes and (ch == "$" or is_alpha(ch)):
                j = i
                while j < n and (is_alnum(expr[j]) or expr[j] in ("_", "$")):
                    j += 1
                token = expr[i:j]
                ref = parse_cell_ref(token)
                if ref is not None:
                    val = self.eval_cell(ref[0 + 0], ref[1 + 0], visited)
                    if isinstance(val, str) and val.startswith("#"):
                        return val
                    if val == "":
                        out.append("0")
                    elif isinstance(val, str):
                        escaped = val.replace('"', '\\"')
                        out.append('"' + escaped + '"')
                    elif isinstance(val, bool):
                        out.append("True" if val else "False")
                    else:
                        out.append(str(val))
                else:
                    out.append(token)
                i = j
            else:
                out.append(ch)
                i += 1

        compiled = self._replace_ampersand("".join(out))
        try:
            return eval(compiled, {"__builtins__": None}, {})
        except ZeroDivisionError:
            return "#DIV/0!"
        except Exception:
            return "#ERR!"

    def _replace_ampersand(self, s):
        res = []
        in_quotes = False
        for ch in s:
            if ch == '"':
                in_quotes = not in_quotes
                res.append(ch)
            elif ch == "&" and not in_quotes:
                res.append("+")
            else:
                res.append(ch)
        return "".join(res)

    def eval_cell(self, r, c, visited=None):
        if visited is None:
            visited = set()
        if (r, c) in visited:
            return "#CYCLE!"
        raw = self.cells.get((r, c), "")
        if not raw:
            return ""
        if raw.startswith("="):
            visited.add((r, c))
            val = self.eval_expr(raw[1 + 0:], visited)
            visited.remove((r, c))
            return val
        try:
            return float(raw) if "." in raw else int(raw)
        except ValueError:
            return raw

    def format_display(self, val):
        if isinstance(val, bool):
            return "TRUE" if val else "FALSE"
        if isinstance(val, float):
            if val == int(val):
                return str(int(val))
            s = "{:.4f}".format(val)
            s = rtrim_chars(s, "0")
            s = rtrim_chars(s, ".")
            return s
        return str(val)

    # --- Grid & Reference Shifting ---
    def insert_row(self, at_r):
        self.save_undo()
        new_cells = {}
        for (r, c), v in self.cells.items():
            shifted = shift_formula_refs(v, "insert_row", index=at_r)
            new_r = r + 1 if r >= at_r else r
            new_cells[(new_r, c)] = shifted
        self.cells = new_cells
        self.rows += 1
        self.status_msg = "Inserted row at " + str(at_r + 1) + "."

    def delete_row(self, at_r):
        self.save_undo()
        new_cells = {}
        for (r, c), v in self.cells.items():
            if r == at_r:
                continue
            shifted = shift_formula_refs(v, "delete_row", index=at_r)
            new_r = r - 1 if r > at_r else r
            new_cells[(new_r, c)] = shifted
        self.cells = new_cells
        self.rows = max(1, self.rows - 1)
        self.cur_r = min(self.cur_r, self.rows - 1)
        self.status_msg = "Deleted row " + str(at_r + 1) + "."

    def insert_col(self, at_c):
        self.save_undo()
        new_cells = {}
        for (r, c), v in self.cells.items():
            shifted = shift_formula_refs(v, "insert_col", index=at_c)
            new_c = c + 1 if c >= at_c else c
            new_cells[(r, new_c)] = shifted
        new_widths = {}
        for c, w in self.col_widths.items():
            new_widths[c + 1 if c >= at_c else c] = w
        self.cells = new_cells
        self.col_widths = new_widths
        self.cols += 1
        self.status_msg = "Inserted column at " + col_to_name(at_c) + "."

    def delete_col(self, at_c):
        self.save_undo()
        new_cells = {}
        for (r, c), v in self.cells.items():
            if c == at_c:
                continue
            shifted = shift_formula_refs(v, "delete_col", index=at_c)
            new_c = c - 1 if c > at_c else c
            new_cells[(r, new_c)] = shifted
        new_widths = {}
        for c, w in self.col_widths.items():
            if c == at_c:
                continue
            new_widths[c - 1 if c > at_c else c] = w
        self.cells = new_cells
        self.col_widths = new_widths
        self.cols = max(1, self.cols - 1)
        self.cur_c = min(self.cur_c, self.cols - 1)
        self.status_msg = "Deleted column " + col_to_name(at_c) + "."

    def yank_cell(self):
        raw = self.cells.get((self.cur_r, self.cur_c), "")
        self.clipboard = (raw, self.cur_r, self.cur_c)
        self.status_msg = "Copied " + col_to_name(self.cur_c) + str(self.cur_r + 1)

    def paste_cell(self):
        if self.clipboard is None:
            self.status_msg = "Clipboard is empty."
            return
        self.save_undo()
        raw, src_r, src_c = self.clipboard
        dr = self.cur_r - src_r
        dc = self.cur_c - src_c
        shifted = shift_formula_refs(raw, "copy", row_offset=dr, col_offset=dc)
        if shifted == "":
            self.cells.pop((self.cur_r, self.cur_c), None)
        else:
            self.cells[(self.cur_r, self.cur_c)] = shifted
        self.status_msg = "Pasted to " + col_to_name(self.cur_c) + str(self.cur_r + 1)

    def sort_column(self, col_idx, ascending=True):
        self.save_undo()
        used_rows = set(r for (r, _) in self.cells.keys())
        if not used_rows:
            return
        max_r = max(used_rows)
        row_data = []
        for r in range(max_r + 1):
            row_dict = {}
            for c in range(self.cols):
                if (r, c) in self.cells:
                    row_dict[c] = self.cells[(r, c)]
            sort_val = self.eval_cell(r, col_idx)
            is_empty = (sort_val == "")
            is_num = isinstance(sort_val, (int, float)) and not isinstance(sort_val, bool)
            key = (
                is_empty,
                0 if is_num else 1,
                sort_val if is_num else str(sort_val).lower(),
            )
            row_data.append((key, row_dict))

        row_data.sort(key=lambda x: x[0 + 0], reverse=not ascending)
        new_cells = {}
        for r, (_, row_dict) in enumerate(row_data):
            for c, val in row_dict.items():
                new_cells[(r, c)] = val
        self.cells = new_cells
        direction = "A-Z" if ascending else "Z-A"
        self.status_msg = "Sorted by " + col_to_name(col_idx) + " (" + direction + ")."


    # --- CSV Save / Load ---
    def save_csv(self, fname):
        try:
            max_r = max([r for (r, _) in self.cells.keys()] + [0 + 0])
            max_c = max([c for (_, c) in self.cells.keys()] + [0 + 0])
            with open(fname, "w") as f:
                if self.col_widths:
                    w_parts = [str(c) + ":" + str(w) for c, w in sorted(self.col_widths.items())]
                    f.write("#WIDTHS:" + ",".join(w_parts) + "\n")
                for r in range(max_r + 1):
                    row_vals = []
                    for c in range(max_c + 1):
                        val = self.cells.get((r, c), "")
                        if "," in val or '"' in val or "\n" in val:
                            val = '"' + val.replace('"', '""') + '"'
                        row_vals.append(val)
                    f.write(",".join(row_vals) + "\n")
            self.filename = fname
            self.status_msg = "Saved to " + fname
        except Exception as e:
            self.status_msg = "Save error: " + str(e)

    def load_csv(self, fname):
        try:
            with open(fname, "r") as f:
                lines = f.read().splitlines()
            self.save_undo()
            self.cells = {}
            self.col_widths = {}
            has_widths = False
            r_idx = 0
            for line in lines:
                if line.startswith("#WIDTHS:"):
                    has_widths = True
                    parts = line[8:].split(",")
                    for p in parts:
                        if ":" in p:
                            c_s, w_s = p.split(":", 1)
                            self.col_widths[int(c_s)] = int(w_s)
                    continue
                vals = self._parse_csv_line(line)
                for c_idx, val in enumerate(vals):
                    if val != "":
                        self.expand_grid_if_needed(r_idx, c_idx)
                        self.cells[(r_idx, c_idx)] = val
                r_idx += 1
            if not has_widths:
                self.auto_fit_all(record_undo=False)
            self.filename = fname
            self.cur_r = 0
            self.cur_c = 0
            self.scroll_r = 0
            self.scroll_c = 0
            self.status_msg = "Loaded " + fname
        except Exception as e:
            self.status_msg = "Load error: " + str(e)

    def _parse_csv_line(self, line):
        res = []
        curr = []
        in_quotes = False
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            if in_quotes:
                if ch == '"':
                    if i + 1 < n and line[i + 1] == '"':
                        curr.append('"')
                        i += 1
                    else:
                        in_quotes = False
                else:
                    curr.append(ch)
            else:
                if ch == '"':
                    in_quotes = True
                elif ch == ",":
                    res.append("".join(curr))
                    curr = []
                else:
                    curr.append(ch)
            i += 1
        res.append("".join(curr))
        return res

    # --- Rendering & Inline Line-Editor ---
    def ensure_visible(self):
        if self.cur_r < self.scroll_r:
            self.scroll_r = self.cur_r
        elif self.cur_r >= self.scroll_r + self.view_rows:
            self.scroll_r = self.cur_r - self.view_rows + 1

        if self.cur_c < self.scroll_c:
            self.scroll_c = self.cur_c
        while True:
            total_w = 5
            visible_cols = 0
            c = self.scroll_c
            while c < self.cols and total_w + self.get_col_width(c) + 1 <= self.SCREEN_WIDTH:
                total_w += self.get_col_width(c) + 1
                visible_cols += 1
                c += 1
            if visible_cols == 0:
                visible_cols = 1
            if self.cur_c >= self.scroll_c + visible_cols:
                self.scroll_c += 1
            else:
                break

    def render(self):
        self.ensure_visible()
        w_max = self.SCREEN_WIDTH
        out = [HIDE_CURSOR, move_cursor(0, 0)]
        cell_name = col_to_name(self.cur_c) + str(self.cur_r + 1)
        raw_val = self.cells.get((self.cur_r, self.cur_c), "")
        header_plain = "[" + cell_name + "] " + raw_val
        if len(header_plain) > w_max - 1:
            header_plain = header_plain[:w_max - 1]
        padded_hdr = pad_right(header_plain, w_max)
        hdr_prefix = BOLD + "[" + cell_name + "]" + RESET
        hdr_rest = padded_hdr[len("[" + cell_name + "]"):]
        out.append(hdr_prefix + hdr_rest + "\r\n")
        out.append("-" * w_max + "\r\n")

        col_hdr = "    |"
        c = self.scroll_c
        shown_cols = []
        while c < self.cols:
            w = self.get_col_width(c)
            if len(col_hdr) + w + 1 > w_max and shown_cols:
                break
            cname = col_to_name(c)
            p_left = (w - len(cname)) // 2
            p_right = w - len(cname) - p_left
            col_hdr += (" " * p_left + cname + " " * p_right) + "|"
            shown_cols.append(c)
            c += 1
        out.append(BOLD + pad_right(col_hdr, w_max) + RESET + "\r\n")

        for r in range(self.scroll_r, min(self.rows, self.scroll_r + self.view_rows)):
            r_num = pad_left(str(r + 1), 3)
            row_str = r_num + " |"
            for c in shown_cols:
                w = self.get_col_width(c)
                val = self.format_display(self.eval_cell(r, c))
                if len(val) > w:
                    disp = val[:w - 1] + "~"
                else:
                    disp = pad_right(val, w)
                if r == self.cur_r and c == self.cur_c:
                    #disp = val[:w]
                    disp = pad_right(val[:w-1], w)
                    row_str += "" + REV_VIDEO + disp + "" + RESET + "|"
                else:
                    row_str += disp + "|"
#pad row
            out.append(row_str + ESC + "\r\n")

        out.append("-" * w_max +"\r\n")
        out.append(pad_right(self.status_msg[:w_max - 1], w_max) )
        out.append(SHOW_CURSOR)
        self.write_out("".join(out))

    def prompt_input(self, prompt_text, initial=""):
        """Interactive inline editor with pre-filled text, Left/Right, Home/End, Del, Ctrl+U/K."""
        prompt_row = 0 #self.view_rows + 5
        buf = list(initial)
        pos = len(buf)
        view_offset = 0
        max_field_w = max(10, self.SCREEN_WIDTH - 1 - len(prompt_text))

        while True:
            if pos < view_offset:
                view_offset = pos
            elif pos > view_offset + max_field_w:
                view_offset = pos - max_field_w

            visible_slice = "".join(buf[view_offset:view_offset + max_field_w])
            cursor_col = len(prompt_text) + 1 + (pos - view_offset)

            line = (
                HIDE_CURSOR
                + move_cursor(prompt_row, 0)
                + "\x15"
                + ""
                + prompt_text
                + visible_slice
                + move_cursor(cursor_col -1 , prompt_row)
                + "\x15"
            )
            self.write_out(line)

            ch = self.read_byte()
            if not ch:
                return None

            if ch in ("\r", "\n"):
                return "".join(buf)

            if ch == "\x1b":  # escape -> Clear entire line
                buf = []
                pos = 0
                view_offset = 0
            if ch in ("\x7f", "\x08"):  # Backspace
                if pos > 0:
                    buf.pop(pos - 1)
                    pos -= 1
            if ch == "\x12":
                if pos > 0:
                    pos -= 1
            if ch == "\x13":
                if pos < len(buf):
                    pos += 1
            elif ord(ch) >= 32:
                buf.insert(pos, ch)
                pos += 1

    def show_help(self):
        self.write_out(CLEAR_SCREEN)
        help_lines = [
            BOLD + "=== MicroPython Terminal Spreadsheet Help ===" + RESET,
            "Arrows        : Navigate cells",
            "Enter / e     : Edit current cell (pre-filled with current text)",
            "  Inside Edit : Left/Right, Home/End, Del",
            "Del / Backsp  : Clear cell",
            "y / v         : Copy (yank) / Paste cell (shifts relative refs)",
            "r / R         : Insert / Delete Row (auto-shifts formula refs)",
            "c / C         : Insert / Delete Column (auto-shifts formula refs)",
            "+ / -         : Widen / Narrow current column",
            "f / F         : Auto-fit current column / Auto-fit all columns",
            "z / Z         : Sort column Ascending / Descending",
            "/             : Search text in sheet",
            "u             : Undo last change",
            "s / o         : Save  / Open CSV",
            "q             : Quit",
            "",
            "Formulas: =IF, =INSTR, =AND, =OR, =NOT, =LEFT, =RIGHT, =MID, =LEN,",
            "          =UPPER, =LOWER, =TRIM, =REPLACE, =ROUND, =ABS, =INT, =MOD,",
            "          =SQRT, =SUM, =AVG, =MIN, =MAX, =COUNT, =COUNTIF, =SUMIF, =VLOOKUP",
            "",
            "Press any key to return..."
        ]
        self.write_out("\r\n".join(help_lines))
        self.read_byte()

    def search_text(self):
        term = self.prompt_input("Search: ")
        if not term:
            return
        t_low = term.lower()
        for r in range(self.rows):
            for c in range(self.cols):
                raw = self.cells.get((r, c), "")
                disp = self.format_display(self.eval_cell(r, c))
                if t_low in raw.lower() or t_low in disp.lower():
                    self.cur_r, self.cur_c = r, c
                    self.status_msg = "Found '" + term + "' at " + col_to_name(c) + str(r + 1)
                    return
        self.status_msg = "'" + term + "' not found."

    def run(self):
        self.write_out(CLEAR_SCREEN)
        while True:
            self.render()
            ch = self.read_byte()
            if not ch:
                break
            if ch == "\x10":
                self.cur_r = max(0, self.cur_r - 1)
            if ch == "\x11":
                self.cur_r += 1
                self.expand_grid_if_needed(self.cur_r, self.cur_c)
            if ch == "\x13":
                self.cur_c += 1
                self.expand_grid_if_needed(self.cur_r, self.cur_c)
            if ch == "\x12":
                self.cur_c = max(0, self.cur_c - 1)
            if ch == "\x14":
                if (self.cur_r, self.cur_c) in self.cells:  
                    self.save_undo()
                    del self.cells[(self.cur_r, self.cur_c)]
                    self.status_msg = "Cleared cell."
            if ch == "\x15":
                self.cur_r = max(0, self.cur_r - 10)
            if ch == "\x16":
                self.cur_r += 10
                self.expand_grid_if_needed(self.cur_r, self.cur_c)
            elif ch in ("\r", "\n", "e"):
                cur_val = self.cells.get((self.cur_r, self.cur_c), "")
                new_val = self.prompt_input("Edit: ", cur_val)
                if new_val is not None:
                    self.save_undo()
                    if new_val == "":
                        self.cells.pop((self.cur_r, self.cur_c), None)
                    else:
                        self.cells[(self.cur_r, self.cur_c)] = new_val
                    self.status_msg = "Updated cell."
            elif ch == "y":
                self.yank_cell()
            elif ch == "v":
                self.paste_cell()
            elif ch == "r":
                self.insert_row(self.cur_r)
            elif ch == "R":
                self.delete_row(self.cur_r)
            elif ch == "c":
                self.insert_col(self.cur_c)
            elif ch == "C":
                self.delete_col(self.cur_c)
            elif ch == "+":
                self.col_widths[self.cur_c] = min(self.MAX_COL_WIDTH, self.get_col_width(self.cur_c) + 2)
            elif ch == "-":
                self.col_widths[self.cur_c] = max(self.MIN_COL_WIDTH, self.get_col_width(self.cur_c) - 2)
            elif ch == "f":
                self.auto_fit_col(self.cur_c)
            elif ch == "F":
                self.auto_fit_all()
            elif ch == "z":
                self.sort_column(self.cur_c, ascending=True)
            elif ch == "Z":
                self.sort_column(self.cur_c, ascending=False)
            elif ch == "/":
                self.search_text()
            elif ch == "u":
                self.undo()
            elif ch == "s":
                fn = self.prompt_input("Save CSV [" + self.filename + "]: ", self.filename)
                if fn is not None:
                    self.save_csv(fn if trim_spaces(fn) else self.filename)
            elif ch == "o":
                fn = self.prompt_input("Open CSV [" + self.filename + "]: ", self.filename)
                if fn is not None:
                    self.load_csv(fn if trim_spaces(fn) else self.filename)
            elif ch == "?":
                self.show_help()
            elif ch == "q":
                self.write_out(CLEAR_SCREEN + SHOW_CURSOR)
                break


if __name__ == "__main__":
    app = Spreadsheet()
    app.run()

