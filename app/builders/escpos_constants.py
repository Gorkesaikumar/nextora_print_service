"""Standard ESC/POS binary command constants."""

# Control Characters
ESC = b"\x1b"
GS = b"\x1d"
FS = b"\x1c"
LF = b"\n"

# Initialization
INIT = ESC + b"@"

# Text Alignment
ALIGN_LEFT = ESC + b"a\x00"
ALIGN_CENTER = ESC + b"a\x01"
ALIGN_RIGHT = ESC + b"a\x02"

# Text Formatting
BOLD_ON = ESC + b"E\x01"
BOLD_OFF = ESC + b"E\x00"
UNDERLINE_ON = ESC + b"-\x01"
UNDERLINE_OFF = ESC + b"-\x00"
INVERT_ON = GS + b"B\x01"
INVERT_OFF = GS + b"B\x00"

# Text Size (GS ! n)
SIZE_NORMAL = GS + b"!\x00"
SIZE_DOUBLE_HEIGHT = GS + b"!\x01"
SIZE_DOUBLE_WIDTH = GS + b"!\x10"
SIZE_DOUBLE = GS + b"!\x11"

# Line Feed & Spacing
LINE_SPACING_DEFAULT = ESC + b"2"

# Paper Cut
FULL_CUT = GS + b"V\x00"
PARTIAL_CUT = GS + b"V\x01"
FEED_AND_FULL_CUT = GS + b"VA\x03"
# Cash Drawer Kick Pulse (RJ12 connector)
CASH_DRAWER_PIN2 = ESC + b"p\x00\x19\xfa"
CASH_DRAWER_PIN5 = ESC + b"p\x01\x19\xfa"

# Standard Paper Width Constants
PAPER_80MM_CHARS = 48
PAPER_58MM_CHARS = 32
PAPER_80MM_DOTS = 576
PAPER_58MM_DOTS = 384
