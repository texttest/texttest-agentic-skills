"""Print .xlsx files as text for TextTest, with uitext's xlsx2ascii.

Works around uitext 1.4.0 problems: styles made without a colour, font name or
border side crash it, an empty sheet crashes it, it prints only one file, and
non-ASCII text fails on Windows.
"""
import sys
from uitext.ascii import xlsx2ascii

Writer = xlsx2ascii.WorkbookWriter

def color_text(color):
    rgb = getattr(color, "rgb", None)
    return rgb if isinstance(rgb, str) and rgb != "00000000" else None

def style_description(self, cell):
    font = cell.font
    desc = f"{font.name or '(default font)'} {int(font.size) if font.size else ''}".rstrip()
    flags = [name for name, on in (("bold", font.b), ("italic", font.i), ("underline", font.u)) if on]
    if color_text(font.color):
        flags.append(color_text(font.color))
    if flags:
        desc += " (" + ",".join(flags) + ")"
    parts = [desc]
    if cell.fill is not None and cell.fill.fill_type:
        fill = "fill " + str(cell.fill.fill_type)
        if color_text(cell.fill.start_color):
            fill += " (" + color_text(cell.fill.start_color) + ")"
        parts.append(fill)
    sides = []
    for side_name in ("top", "bottom", "left", "right", "diagonal"):
        side = getattr(cell.border, side_name, None)
        if side is not None and side.style:
            sides.append(side_name + " " + side.style + (color_text(side.color) or ""))
    if sides:
        parts.append("border " + " + ".join(sides))
    if cell.number_format != "General":
        parts.append("format " + cell.number_format)
    return ", ".join(parts)

Writer.get_style_description = style_description
Writer.get_color_description = lambda self, color: color_text(color)

_sheet = Writer.get_sheet_description
def sheet_description(self, sheet):
    if sheet.max_row == 1 and sheet.max_column == 1 and sheet.cell(1, 1).value is None:
        sheet.cell(1, 1).value = "(empty)"     # the grid formatter fails on an empty sheet
    return _sheet(self, sheet)
Writer.get_sheet_description = sheet_description

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for i, fn in enumerate(sys.argv[1:]):
        if i:
            print()
        Writer(fn).write()
