"""Print .xlsx files as text for TextTest, with uitext's xlsx2ascii.

Works around uitext 1.4.0 problems: styles made without a colour, font name or
border side crash it, a gradient fill crashes it, theme and indexed colours are
left out, an empty sheet crashes it, it prints only one file, and characters
outside the Windows code page (emoji) fail on Windows.
"""
import sys
from uitext.ascii import xlsx2ascii

Writer = xlsx2ascii.WorkbookWriter

def color_text(color):
    if color is None:
        return None
    kind = getattr(color, "type", "rgb")
    if kind == "theme":
        tint = getattr(color, "tint", 0) or 0
        return f"theme {color.theme}" + (f" tint {tint:g}" if tint else "")
    if kind == "indexed":
        # 64 is the "automatic" (system foreground) colour Excel puts on most borders: no colour
        return f"indexed {color.indexed}" if color.indexed != 64 else None
    rgb = getattr(color, "rgb", None)
    return rgb if isinstance(rgb, str) and rgb != "00000000" else None


def fill_text(fill):
    if fill is None:
        return None
    if fill.tagname == "gradientFill":
        stops = [color_text(stop.color) or "?" for stop in fill.stop]
        return f"fill gradient {fill.type} ({' -> '.join(stops)})"
    if not fill.fill_type:
        return None
    text = "fill " + str(fill.fill_type)
    if color_text(fill.start_color):
        text += " (" + color_text(fill.start_color) + ")"
    return text

def style_description(self, cell):
    font = cell.font
    desc = f"{font.name or '(default font)'} {int(font.size) if font.size else ''}".rstrip()
    flags = [name for name, on in (("bold", font.b), ("italic", font.i), ("underline", font.u)) if on]
    default_font = cell.parent.parent._fonts[0]     # the workbook's default font
    if color_text(font.color) and font.color != default_font.color:
        flags.append(color_text(font.color))
    if flags:
        desc += " (" + ",".join(flags) + ")"
    parts = [desc]
    if fill_text(cell.fill):
        parts.append(fill_text(cell.fill))
    sides = []
    for side_name in ("top", "bottom", "left", "right", "diagonal"):
        side = getattr(cell.border, side_name, None)
        if side is not None and side.style:
            colour = color_text(side.color)
            sides.append(side_name + " " + side.style + (" " + colour if colour else ""))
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
