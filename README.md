## 1. Running the Application

Start the spreadsheet directly with MicroPython:

```bash
micropython spreadsheet.py

or
python spreadsheet.py
```

---

## 2. Keyboard Shortcuts & Navigation

### Cursor Movement
| Key | Action |
| :--- | :--- |
| **Arrow Keys**  | Move cursor Up, Left, Down, Right |
| **Grid Auto-Expansion** | Moving past the bottom row or rightmost column automatically expands the grid |

### Editing & Clipboard
| Key | Action |
| :--- | :--- |
| `Enter` | Overwrite the current cell (type new text, number, or `=FORMULA`) |
| `e` | Edit the existing contents of the current cell |
| `Backspace` / `Del` | Clear the current cell |
| `y` | **Yank (Copy)** the current cell to the clipboard |
| `v` | **Paste** clipboard into the current cell (automatically shifts relative references) |
| `u` | **Undo** the last grid, edit, sort, or structural change (up to 25 steps) |

### Rows, Columns & Layout
| Key | Action |
| :--- | :--- |
| `r` | Insert a new row above the cursor (shifts formula references down) |
| `R` | Delete the current row (shifts formula references up; broken targets become `#REF!`) |
| `c` | Insert a new column to the left of the cursor (shifts formula references right) |
| `C` | Delete the current column (shifts formula references left) |
| `+` | Widen the current column by 2 characters (max 40) |
| `-` | Narrow the current column by 2 characters (min 4) |
| `f` | Autofit current column |
| `F` | Autofit all columns |

### Data, Search & Files
| Key | Action |
| :--- | :--- |
| `z` | Sort rows **Ascending** (A–Z / lowest to highest) by the current column |
| `Z` | Sort rows **Descending** (Z–A / highest to lowest) by the current column |
| `/` | Search for text or evaluated values across the sheet |
| `s` | **Save** the spreadsheet to a `.csv` file (preserves custom column widths) |
| `o` | **Open (Load)** a `.csv` file |
| `?` | Open the built-in quick help screen |
| `q` | Quit the application |

---

## 3. Cell References & Shifting Rules

Formulas begin with an equals sign (`=`). Cell coordinates can be **relative**, **absolute**, or **mixed**:

* **Relative (`A1`)**: Adjusts both column and row when copied/pasted or when rows/columns are inserted or deleted.
* **Absolute (`$A$1`)**: Locked to column `A` and row `1`; never shifts during copy/paste or structural edits.
* **Mixed (`$A1` or `A$1`)**: Locks only the coordinate prefixed with `$`.
* **Ranges (`A1:C10`)**: Rectangular block of cells from top-left to bottom-right.

---

## 4. Operators & Data Types

* **Arithmetic**: `+`, `-`, `*`, `/`, parentheses `(...)`
* **String Concatenation**: `&` (e.g., `=A1 & " " & B1`)
* **Comparison**: `=`, `<>`, `!=`, `<`, `>`, `<=`, `>=` (string comparisons are case-insensitive)
* **Booleans**: `TRUE`, `FALSE`
* **Strings**: Enclosed in double quotes `"..."` (escape literal quotes as `""`)

---

## 5. Function Reference

### Aggregation & Math
| Function | Syntax | Description | Example |
| :--- | :--- | :--- | :--- |
| **SUM** | `SUM(range_or_vals)` | Adds all numeric values in ranges or arguments | `=SUM(A1:A10)` |
| **AVG / AVERAGE** | `AVG(range_or_vals)` | Arithmetic mean of numeric values | `=AVG(B1:B5, 100)` |
| **MIN** | `MIN(range_or_vals)` | Smallest numeric value | `=MIN(C1:C20)` |
| **MAX** | `MAX(range_or_vals)` | Largest numeric value | `=MAX(C1:C20)` |
| **COUNT** | `COUNT(range_or_vals)` | Counts cells containing numbers | `=COUNT(A1:D10)` |
| **ROUND** | `ROUND(num, [digits])` | Rounds `num` to `digits` decimal places (default `0`) | `=ROUND(A1/3, 2)` |
| **ABS** | `ABS(num)` | Absolute value of a number | `=ABS(A1 - B1)` |
| **INT** | `INT(num)` | Rounds a number down to the nearest integer | `=INT(4.9)` → `4` |
| **MOD** | `MOD(num, divisor)` | Remainder after division | `=MOD(10, 3)` → `1` |
| **SQRT** | `SQRT(num)` | Square root of a non-negative number | `=SQRT(144)` → `12` |

### Logic & Conditionals
| Function | Syntax | Description | Example |
| :--- | :--- | :--- | :--- |
| **IF** | `IF(test, val_true, [val_false])` | Returns `val_true` if `test` is true/non-zero, else `val_false` | `=IF(A1>=100, "Pass", "Fail")` |
| **AND** | `AND(cond1, cond2, ...)` | Returns `TRUE` if all conditions evaluate to true | `=IF(AND(A1>0, B1="Yes"), 1, 0)` |
| **OR** | `OR(cond1, cond2, ...)` | Returns `TRUE` if at least one condition is true | `=IF(OR(A1=1, A1=2), "Valid", "No")` |
| **NOT** | `NOT(cond)` | Reverses the logical value of its argument | `=IF(NOT(A1=""), "Filled", "Empty")` |

### String Manipulation (1-Indexed)
| Function | Syntax | Description | Example |
| :--- | :--- | :--- | :--- |
| **INSTR** | `INSTR([start], str1, str2, [cmp])` | 1-based position of `str2` in `str1` (`0` if not found). `cmp`: `0` = case-sensitive (default), `1` = case-insensitive | `=INSTR(1, A1, "error", 1)` |
| **LEFT** | `LEFT(text, n)` | Returns the first `n` characters from the left | `=LEFT(A1, 4)` |
| **RIGHT** | `RIGHT(text, n)` | Returns the last `n` characters from the right | `=RIGHT(A1, 3)` |
| **MID** | `MID(text, start, len)` | Extracts `len` characters starting at 1-based `start` | `=MID("ABCDEF", 2, 3)` → `"BCD"` |
| **LEN** | `LEN(text)` | Returns the character length of `text` | `=LEN(A1)` |
| **UPPER** | `UPPER(text)` | Converts text to uppercase | `=UPPER(A1)` |
| **LOWER** | `LOWER(text)` | Converts text to lowercase | `=LOWER(A1)` |
| **TRIM** | `TRIM(text)` | Removes leading, trailing, and duplicate spaces | `=TRIM(A1)` |
| **REPLACE / SUBSTITUTE** | `REPLACE(text, old, new, [n])` | Replaces occurrences of `old` with `new` (all if `n` omitted) | `=REPLACE(A1, "-", "/")` |

### Conditional Aggregation & Lookups
| Function | Syntax | Description | Example |
| :--- | :--- | :--- | :--- |
| **COUNTIF** | `COUNTIF(range, criteria)` | Counts cells matching criteria (`>`, `<`, `>=`, `<=`, `<>`, `*`, `?`) | `=COUNTIF(A1:A20, "*urgent*")` |
| **SUMIF** | `SUMIF(range, criteria, [sum_rng])` | Sums cells in `range` (or `sum_rng`) where `criteria` matches | `=SUMIF(A1:A10, "Food", B1:B10)` |
| **VLOOKUP** | `VLOOKUP(key, table, col, [approx])` | Searches first column of `table` and returns value from 1-based `col`. `approx`: `FALSE`/`0` (exact, default) or `TRUE`/`1` | `=VLOOKUP("ItemA", $A$1:$C$10, 3, FALSE)` |

---

## 6. Formula Recipes

* **Check if a cell contains a substring (case-insensitive):**
  ```excel
  =IF(INSTR(1, A1, "urgent", 1) > 0, "High Priority", "Normal")
  ```
* **Extract domain name after `@` in an email address:**
  ```excel
  =MID(A1, INSTR(A1, "@") + 1, LEN(A1))
  ```
* **Category total using locked range anchors:**
  ```excel
  =SUMIF($A$2:$A$50, "Utilities", $C$2:$C$50)
  ```

---

## 7. Error Codes

| Error | Meaning |
| :--- | :--- |
| `#REF!` | Invalid cell range or reference deleted when a row/column was removed |
| `#VALUE!` | Wrong argument count or incompatible data type passed to a function |
| `#DIV/0!` | Division or modulo by zero |
| `#CYCLE!` | Circular formula reference detected (e.g., `A1` references `B1` and `B1` references `A1`) |
| `#N/A` | `VLOOKUP` could not find a matching key |
| `#ERR!` | General formula syntax error |



