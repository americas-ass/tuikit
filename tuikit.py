#!/usr/bin/env python3
"""
TUIKit — Terminal UI toolkit for building rich CLI apps
UNIQUE: Build interactive TUIs with widgets, layouts, and themes in
<50 lines. Like textual but zero-dependency (pure ANSI escape codes).
Ships as ONE file. Great for CLI tools that need more than argparse.
"""
import sys, os, re, signal, termios, tty, select
from dataclasses import dataclass, field
from typing import Callable, Optional

__version__ = "1.0.0"

# ANSI escape codes
ESC = "\033"
CSI = f"{ESC}["

class Color:
    RESET = f"{CSI}0m"
    BOLD = f"{CSI}1m"
    DIM = f"{CSI}2m"
    ITALIC = f"{CSI}3m"
    UNDERLINE = f"{CSI}4m"

    BLACK = f"{CSI}30m"
    RED = f"{CSI}31m"
    GREEN = f"{CSI}32m"
    YELLOW = f"{CSI}33m"
    BLUE = f"{CSI}34m"
    MAGENTA = f"{CSI}35m"
    CYAN = f"{CSI}36m"
    WHITE = f"{CSI}37m"

    BG_BLACK = f"{CSI}40m"
    BG_RED = f"{CSI}41m"
    BG_GREEN = f"{CSI}42m"
    BG_YELLOW = f"{CSI}43m"
    BG_BLUE = f"{CSI}44m"
    BG_MAGENTA = f"{CSI}45m"
    BG_CYAN = f"{CSI}46m"
    BG_WHITE = f"{CSI}47m"

    @staticmethod
    def rgb(r: int, g: int, b: int) -> str:
        return f"{CSI}38;2;{r};{g};{b}m"

    @staticmethod
    def bg_rgb(r: int, g: int, b: int) -> str:
        return f"{CSI}48;2;{r};{g};{b}m"


class Screen:
    """Low-level terminal control."""

    @staticmethod
    def clear():
        sys.stdout.write(f"{CSI}2J{CSI}H")

    @staticmethod
    def move(row: int, col: int):
        sys.stdout.write(f"{CSI}{row};{col}H")

    @staticmethod
    def hide_cursor():
        sys.stdout.write(f"{CSI}?25l")

    @staticmethod
    def show_cursor():
        sys.stdout.write(f"{CSI}?25h")

    @staticmethod
    def size() -> tuple[int, int]:
        try:
            cols, rows = os.get_terminal_size()
            return rows, cols
        except OSError:
            return 24, 80

    @staticmethod
    def write(text: str, row: int = 0, col: int = 0):
        if row and col:
            sys.stdout.write(f"{CSI}{row};{col}H{text}")
        else:
            sys.stdout.write(text)

    @staticmethod
    def flush():
        sys.stdout.flush()

    @staticmethod
    def enter_alt():
        sys.stdout.write(f"{CSI}?1049h")

    @staticmethod
    def exit_alt():
        sys.stdout.write(f"{CSI}?1049l")


class Input:
    """Raw keyboard input handler."""

    def __init__(self):
        self._old_settings = None

    def enable_raw(self):
        fd = sys.stdin.fileno()
        self._old_settings = termios.tcgetattr(fd)
        tty.setraw(fd)

    def disable_raw(self):
        if self._old_settings:
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, self._old_settings)

    def read_key(self, timeout: float = 0.1) -> str:
        fd = sys.stdin.fileno()
        if select.select([fd], [], [], timeout)[0]:
            ch = os.read(fd, 1).decode('utf-8', errors='ignore')
            if ch == '\x1b':
                extra = b''
                while select.select([fd], [], [], 0.01)[0]:
                    extra += os.read(fd, 1)
                seq = extra.decode('utf-8', errors='ignore')
                if seq == '[A': return 'UP'
                if seq == '[B': return 'DOWN'
                if seq == '[C': return 'RIGHT'
                if seq == '[D': return 'LEFT'
                if seq == '[H': return 'HOME'
                if seq == '[F': return 'END'
                if seq == '[3~': return 'DELETE'
                if seq == '[5~': return 'PGUP'
                if seq == '[6~': return 'PGDN'
                return 'ESCAPE'
            if ch == '\r' or ch == '\n': return 'ENTER'
            if ch == '\t': return 'TAB'
            if ch == '\x7f' or ch == '\x08': return 'BACKSPACE'
            if ord(ch) < 32: return f'CTRL+{chr(ord(ch)+64)}'
            return ch
        return ''


def strip_ansi(text: str) -> str:
    return re.sub(r'\033\[[^m]*m', '', text)


def visible_len(text: str) -> int:
    return len(strip_ansi(text))


# ━━━ WIDGETS ━━━

class Widget:
    """Base widget."""
    def render(self, width: int, height: int) -> list[str]:
        return []


class Text(Widget):
    def __init__(self, text: str, style: str = ""):
        self.text = text
        self.style = style

    def render(self, width: int, height: int) -> list[str]:
        return [f"{self.style}{self.text}{Color.RESET}"]


class Box(Widget):
    """Bordered box with title."""
    STYLES = {
        "single": "┌─┐│└─┘│",
        "double": "╔═╗║╚═╝║",
        "round": "╭─╮│╰─╯│",
        "heavy": "┏━┓┃┗━┛┃",
    }

    def __init__(self, child: Widget = None, title: str = "", style: str = "single",
                 border_color: str = ""):
        self.child = child
        self.title = title
        chars = self.STYLES.get(style, self.STYLES["single"])
        self.tl, self.th, self.tr, self.vl, self.bl, self.bh, self.br, self.vr = chars
        self.border_color = border_color

    def render(self, width: int, height: int) -> list[str]:
        bc = self.border_color
        rs = Color.RESET if bc else ""
        lines = []

        # Top border with title
        title_text = f" {self.title} " if self.title else ""
        bar_len = max(0, width - 2 - visible_len(title_text))
        lines.append(f"{bc}{self.tl}{self.th}{title_text}{self.th * bar_len}{self.tr}{rs}")

        # Content
        inner_w = width - 2
        inner_h = height - 2
        if self.child:
            child_lines = self.child.render(inner_w, inner_h)
        else:
            child_lines = []

        for i in range(max(0, inner_h)):
            content = child_lines[i] if i < len(child_lines) else ""
            padding = inner_w - visible_len(content)
            lines.append(f"{bc}{self.vl}{rs}{content}{' ' * max(0, padding)}{bc}{self.vr}{rs}")

        # Bottom border
        lines.append(f"{bc}{self.bl}{self.bh * (width - 2)}{self.br}{rs}")
        return lines


class Menu(Widget):
    """Interactive menu widget."""
    def __init__(self, items: list[str], selected: int = 0,
                 highlight_color: str = "", prefix: str = "▸ ", normal_prefix: str = "  "):
        self.items = items
        self.selected = selected
        self.highlight = highlight_color or f"{Color.BOLD}{Color.CYAN}"
        self.prefix = prefix
        self.normal_prefix = normal_prefix

    def render(self, width: int, height: int) -> list[str]:
        lines = []
        for i, item in enumerate(self.items):
            if i == self.selected:
                lines.append(f"{self.highlight}{self.prefix}{item}{Color.RESET}")
            else:
                lines.append(f"{self.normal_prefix}{item}")
        return lines

    def up(self):
        self.selected = (self.selected - 1) % len(self.items)

    def down(self):
        self.selected = (self.selected + 1) % len(self.items)

    @property
    def current(self) -> str:
        return self.items[self.selected]


class ProgressBar(Widget):
    def __init__(self, value: float = 0, max_value: float = 100,
                 fill: str = "█", empty: str = "░", color: str = ""):
        self.value = value
        self.max_value = max_value
        self.fill = fill
        self.empty = empty
        self.color = color or Color.GREEN

    def render(self, width: int, height: int) -> list[str]:
        pct = self.value / max(self.max_value, 1)
        bar_width = width - 8
        filled = int(bar_width * pct)
        bar = f"{self.color}{self.fill * filled}{Color.RESET}{self.empty * (bar_width - filled)}"
        return [f"{bar} {pct*100:5.1f}%"]


class Table(Widget):
    def __init__(self, headers: list[str], rows: list[list], style: str = "single"):
        self.headers = headers
        self.rows = rows
        self.style = style

    def render(self, width: int, height: int) -> list[str]:
        # Calculate column widths
        col_widths = [len(h) for h in self.headers]
        for row in self.rows:
            for i, cell in enumerate(row):
                if i < len(col_widths):
                    col_widths[i] = max(col_widths[i], len(str(cell)))

        sep = "─"
        lines = []

        # Header
        header = " │ ".join(f"{Color.BOLD}{h:<{col_widths[i]}}{Color.RESET}" for i, h in enumerate(self.headers))
        lines.append(header)
        lines.append("─┼─".join(sep * w for w in col_widths))

        # Rows
        for row in self.rows:
            cells = []
            for i, cell in enumerate(row):
                w = col_widths[i] if i < len(col_widths) else 10
                cells.append(f"{str(cell):<{w}}")
            lines.append(" │ ".join(cells))

        return lines


# ━━━ APP ━━━

class App:
    """Simple TUI application loop."""

    def __init__(self, title: str = "TUIKit App"):
        self.title = title
        self.running = False
        self._input = Input()
        self._widgets: list[tuple[Widget, int, int]] = []
        self._on_key: dict[str, Callable] = {}
        self._on_render: Optional[Callable] = None

    def add(self, widget: Widget, row: int = 1, col: int = 1):
        self._widgets.append((widget, row, col))

    def on_key(self, key: str, callback: Callable):
        self._on_key[key] = callback

    def set_render(self, callback: Callable):
        self._on_render = callback

    def render(self):
        rows, cols = Screen.size()
        Screen.clear()

        if self._on_render:
            self._on_render(rows, cols)

        for widget, row, col in self._widgets:
            lines = widget.render(cols - col + 1, rows - row)
            for i, line in enumerate(lines):
                Screen.write(line, row + i, col)

        Screen.flush()

    def run(self):
        self.running = True
        Screen.enter_alt()
        Screen.hide_cursor()
        self._input.enable_raw()

        try:
            self.render()
            while self.running:
                key = self._input.read_key()
                if key:
                    if key == 'CTRL+C' or key == 'CTRL+Q':
                        break
                    handler = self._on_key.get(key)
                    if handler:
                        handler()
                    self.render()
        finally:
            self._input.disable_raw()
            Screen.show_cursor()
            Screen.exit_alt()

    def quit(self):
        self.running = False


# ━━━ Convenience functions ━━━

def select(items: list[str], title: str = "Select an option:") -> Optional[str]:
    """Quick interactive selection."""
    menu = Menu(items)
    box = Box(child=menu, title=title, style="round", border_color=Color.CYAN)
    app = App()
    result = [None]

    def on_enter():
        result[0] = menu.current
        app.quit()

    app.add(box, 2, 2)
    app.on_key("UP", menu.up)
    app.on_key("DOWN", menu.down)
    app.on_key("ENTER", on_enter)
    app.run()
    return result[0]


def confirm(message: str) -> bool:
    """Quick yes/no prompt."""
    result = select(["Yes", "No"], title=message)
    return result == "Yes"


def main():
    print(f"🎨 TUIKit v{__version__} — Terminal UI Toolkit")
    print("=" * 50)
    print("\nDemo: Interactive Menu")
    print("(Use arrow keys, Enter to select, Ctrl+C to quit)\n")

    choice = select(
        ["Dashboard", "Settings", "Reports", "Help", "Quit"],
        title="Main Menu"
    )
    print(f"\nYou selected: {choice}")

if __name__ == "__main__":
    main()
