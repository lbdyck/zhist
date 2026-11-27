#!/usr/bin/env python3
"exec" "python3" "$0" "$@"
import argparse
import os
import re
import subprocess
import sys
from collections import Counter

__version__ = "0.01"

# Matches Zsh extended history format: ": 1700000000:0;command"
ZSH_EXT_RE = re.compile(r"^:\s*\d+:\d+;(.*)$")

SORT_MODES = [
    ("Recent", "recent"),
    ("Oldest", "oldest"),
    ("Frequency", "freq"),
    ("A-Z", "alpha"),
]


def detect_histfile(cli_path=None):
    if cli_path:
        return os.path.expanduser(cli_path)
    if os.environ.get("HISTFILE"):
        return os.path.expanduser(os.environ["HISTFILE"])
    shell = os.environ.get("SHELL", "")
    if "zsh" in shell:
        return os.path.expanduser("~/.zsh_history")
    return os.path.expanduser("~/.bash_history")


def parse_line(raw_line):
    line = raw_line.rstrip("\r\n")
    m = ZSH_EXT_RE.match(line)
    return m.group(1) if m else line


def load_history(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return [line.rstrip("\r\n") for line in f if line.strip()]


def save_history(path, raw_lines):
    with open(path, "w", encoding="utf-8", errors="replace") as f:
        for line in raw_lines:
            f.write(line + "\n")


def build_view(raw_lines, query, sort_key):
    q = query.lower()
    parsed = [(idx, parse_line(raw)) for idx, raw in enumerate(raw_lines)]

    if sort_key == "freq":
        counts = Counter(cmd for _, cmd in parsed)
        idx_map = {}
        for idx, cmd in parsed:
            idx_map.setdefault(cmd, []).append(idx)
        return [
            {
                "cmd": cmd,
                "label": f"[{count:>4}x] {cmd}",
                "indices": idx_map[cmd],
            }
            for cmd, count in counts.most_common()
            if q in cmd.lower()
        ]

    items = [
        {"cmd": cmd, "label": cmd, "indices": [idx]}
        for idx, cmd in parsed
        if q in cmd.lower()
    ]

    if sort_key == "recent":
        items.reverse()
    elif sort_key == "alpha":
        items.sort(key=lambda x: x["cmd"].lower())

    return items


def edit_command_modal(stdscr, initial_cmd):
    """Interactive edit screen. Returns modified command string or None if cancelled."""
    import curses
    buf = list(initial_cmd)
    cursor = len(buf)
    h_offset = 0

    while True:
        height, width = stdscr.getmaxyx()
        stdscr.erase()

        # Header
        header = " EDIT & EXECUTE COMMAND "
        stdscr.attron(curses.color_pair(3))
        stdscr.addnstr(0, 0, header.ljust(width - 1), width - 1)
        stdscr.attroff(curses.color_pair(3))

        # Centered edit panel dimensions
        box_w = max(20, min(width - 4, 100))
        box_h = 7
        start_y = max(2, (height - box_h) // 2)
        start_x = max(1, (width - box_w) // 2)
        inner_w = max(1, box_w - 4)

        # Draw panel box if terminal is tall enough
        if height >= start_y + box_h + 1:
            stdscr.addnstr(start_y, start_x, "+" + "-" * (box_w - 2) + "+", width - start_x - 1)
            for row in range(1, box_h - 1):
                stdscr.addnstr(
                    start_y + row,
                    start_x,
                    "|" + " " * (box_w - 2) + "|",
                    width - start_x - 1,
                )
            stdscr.addnstr(
                start_y + box_h - 1,
                start_x,
                "+" + "-" * (box_w - 2) + "+",
                width - start_x - 1,
            )

            title = " Modify command below: "
            stdscr.attron(curses.color_pair(2))
            stdscr.addnstr(start_y + 1, start_x + 2, title, inner_w)
            stdscr.attroff(curses.color_pair(2))

            # Horizontal scrolling for long commands
            if cursor < h_offset:
                h_offset = cursor
            elif cursor >= h_offset + inner_w:
                h_offset = cursor - inner_w + 1

            cmd_str = "".join(buf)
            visible_text = cmd_str[h_offset : h_offset + inner_w]

            input_y = start_y + 3
            input_x = start_x + 2
            stdscr.attron(curses.color_pair(1))
            stdscr.addnstr(input_y, input_x, visible_text.ljust(inner_w), inner_w)
            stdscr.attroff(curses.color_pair(1))

            # Action hints inside box
            actions = "[Enter] Execute    [Esc] Cancel & Back"
            stdscr.addnstr(start_y + 5, start_x + 2, actions, inner_w)

            # Footer keybindings
            footer = " [Left/Right] Move  [Home/Ctrl+A] Start  [End/Ctrl+E] End  [Ctrl+U] Clear Left  [Ctrl+K] Clear Right "
            stdscr.attron(curses.color_pair(3))
            stdscr.addnstr(height - 1, 0, footer.ljust(width - 1), width - 1)
            stdscr.attroff(curses.color_pair(3))

            # Position cursor inside the input field
            stdscr.move(input_y, min(input_x + (cursor - h_offset), width - 2))

        stdscr.refresh()

        try:
            key = stdscr.get_wch()
        except curses.error:
            continue

        # Cancel (Esc or Ctrl+C)
        if key in ("\x1b", "\x03"):
            return None

        # Execute (Enter)
        elif key in ("\n", "\r", curses.KEY_ENTER):
            final_cmd = "".join(buf).strip()
            return final_cmd if final_cmd else None

        # Cursor movement
        elif key == curses.KEY_LEFT:
            cursor = max(0, cursor - 1)
        elif key == curses.KEY_RIGHT:
            cursor = min(len(buf), cursor + 1)
        elif key in (curses.KEY_HOME, "\x01"):  # Home or Ctrl+A
            cursor = 0
        elif key in (curses.KEY_END, "\x05"):   # End or Ctrl+E
            cursor = len(buf)

        # Editing
        elif key in (curses.KEY_BACKSPACE, "\x7f", "\b"):
            if cursor > 0:
                del buf[cursor - 1]
                cursor -= 1
        elif key == curses.KEY_DC:
            if cursor < len(buf):
                del buf[cursor]
        elif key == "\x15":  # Ctrl+U: clear before cursor
            buf = buf[cursor:]
            cursor = 0
        elif key == "\x0b":  # Ctrl+K: clear after cursor
            buf = buf[:cursor]
        elif key == curses.KEY_RESIZE:
            pass
        elif isinstance(key, str) and key.isprintable():
            buf.insert(cursor, key)
            cursor += 1


def show_help(stdscr):
    import curses

    lines = [
        "History list:",
        "  Up/Down, Page Up/Down   Move through matches",
        "  Type                    Filter commands",
        "  Backspace               Remove the last filter character",
        "  Ctrl+U                  Clear the filter",
        "  Ctrl+O or F2            Cycle sort order",
        "  Enter                   Edit the selected command",
        "  Delete or Ctrl+D        Delete the selected entry",
        "  Esc or Ctrl+C           Quit",
        "",
        "Command editor:",
        "  Left/Right              Move the cursor",
        "  Home/Ctrl+A, End/Ctrl+E Move to the start or end",
        "  Backspace/Delete        Delete a character",
        "  Ctrl+U                  Clear before the cursor",
        "  Ctrl+K                  Clear after the cursor",
        "  Enter                   Run the edited command",
        "  Esc or Ctrl+C           Return without running it",
    ]
    scroll = 0

    while True:
        height, width = stdscr.getmaxyx()
        body_height = max(0, height - 2)
        scroll = min(scroll, max(0, len(lines) - body_height))
        stdscr.erase()

        header = " HISTORY TUI HELP "
        stdscr.attron(curses.color_pair(3))
        stdscr.addnstr(0, 0, header.ljust(max(0, width - 1)), max(0, width - 1))
        stdscr.attroff(curses.color_pair(3))

        for row, line in enumerate(lines[scroll : scroll + body_height], start=1):
            if line.endswith(":"):
                stdscr.attron(curses.color_pair(2))
                stdscr.addnstr(row, 0, line, max(0, width - 1))
                stdscr.attroff(curses.color_pair(2))
            else:
                stdscr.addnstr(row, 0, line, max(0, width - 1))

        if height > 1:
            footer = " [Up/Down, PgUp/PgDn] Scroll  [F1/Esc/Enter] Close "
            stdscr.attron(curses.color_pair(3))
            stdscr.addnstr(
                height - 1,
                0,
                footer.ljust(max(0, width - 1)),
                max(0, width - 1),
            )
            stdscr.attroff(curses.color_pair(3))

        stdscr.refresh()

        try:
            key = stdscr.get_wch()
        except curses.error:
            continue

        if key in ("\x1b", "\x03", "\n", "\r", curses.KEY_ENTER, curses.KEY_F1):
            return
        elif key == curses.KEY_UP:
            scroll = max(0, scroll - 1)
        elif key == curses.KEY_DOWN:
            scroll = min(max(0, len(lines) - body_height), scroll + 1)
        elif key == curses.KEY_PPAGE:
            scroll = max(0, scroll - max(1, body_height))
        elif key == curses.KEY_NPAGE:
            scroll = min(
                max(0, len(lines) - body_height),
                scroll + max(1, body_height),
            )
        elif key == curses.KEY_RESIZE:
            continue


def run_tui(stdscr, histfile):
    import curses

    curses.curs_set(1)
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_CYAN)   # Highlight / input
    curses.init_pair(2, curses.COLOR_YELLOW, -1)                 # Status / accent
    curses.init_pair(3, curses.COLOR_BLACK, curses.COLOR_WHITE)  # Header / footer

    raw_lines = load_history(histfile)
    query = ""
    sort_idx = 0
    selected = 0
    scroll_offset = 0
    status_msg = f"Loaded {len(raw_lines)} entries from {histfile}"

    while True:
        sort_name, sort_key = SORT_MODES[sort_idx]
        items = build_view(raw_lines, query, sort_key)

        if not items:
            selected = 0
            scroll_offset = 0
        else:
            selected = max(0, min(selected, len(items) - 1))

        height, width = stdscr.getmaxyx()
        list_top = 2
        list_height = max(1, height - 4)

        if selected < scroll_offset:
            scroll_offset = selected
        elif selected >= scroll_offset + list_height:
            scroll_offset = selected - list_height + 1

        stdscr.erase()

        # Header
        header = f" HISTORY TUI | Sort: {sort_name} | Matches: {len(items)}/{len(raw_lines)} "
        stdscr.attron(curses.color_pair(3))
        stdscr.addnstr(0, 0, header.ljust(width - 1), width - 1)
        stdscr.attroff(curses.color_pair(3))

        # Search prompt
        prompt = f"Filter: {query}"
        stdscr.addnstr(1, 0, prompt, width - 1)

        # Command list
        visible = items[scroll_offset : scroll_offset + list_height]
        for row_i, item in enumerate(visible):
            y = list_top + row_i
            abs_i = scroll_offset + row_i
            text = item["label"].replace("\t", "    ")
            if abs_i == selected:
                stdscr.attron(curses.color_pair(1))
                stdscr.addnstr(y, 0, f"> {text}".ljust(width - 1), width - 1)
                stdscr.attroff(curses.color_pair(1))
            else:
                stdscr.addnstr(y, 0, f"  {text}", width - 1)

        # Status line
        if height > 3:
            stdscr.attron(curses.color_pair(2))
            stdscr.addnstr(height - 2, 0, status_msg, width - 1)
            stdscr.attroff(curses.color_pair(2))

        # Footer
        if height > 2:
            help_bar = " [F1] Help  [Enter] Edit & Run  [Ctrl+O/F2] Sort  [Del/Ctrl+D] Delete  [Esc] Quit "
            stdscr.attron(curses.color_pair(3))
            stdscr.addnstr(height - 1, 0, help_bar.ljust(width - 1), width - 1)
            stdscr.attroff(curses.color_pair(3))

        stdscr.move(1, min(len(prompt), width - 2))
        stdscr.refresh()

        try:
            key = stdscr.get_wch()
        except curses.error:
            continue

        # Quit
        if key in ("\x1b", "\x03"):
            return None

        elif key == curses.KEY_F1:
            show_help(stdscr)

        # Open in-TUI editor for selected command
        elif key in ("\n", "\r", curses.KEY_ENTER):
            if items:
                edited = edit_command_modal(stdscr, items[selected]["cmd"])
                if edited is not None:
                    return edited
                status_msg = "Execution cancelled"

        # Navigation
        elif key == curses.KEY_UP:
            selected = max(0, selected - 1)
        elif key == curses.KEY_DOWN:
            selected = min(len(items) - 1, selected + 1)
        elif key == curses.KEY_PPAGE:
            selected = max(0, selected - list_height)
        elif key == curses.KEY_NPAGE:
            selected = min(len(items) - 1, selected + list_height)

        # Sort cycle
        elif key in ("\x0f", curses.KEY_F2):
            sort_idx = (sort_idx + 1) % len(SORT_MODES)
            selected = 0
            scroll_offset = 0
            status_msg = f"Sorted by: {SORT_MODES[sort_idx][0]}"

        # Delete entry
        elif key in (curses.KEY_DC, "\x04"):
            if items:
                target = items[selected]
                to_remove = set(target["indices"])
                raw_lines = [
                    line for i, line in enumerate(raw_lines) if i not in to_remove
                ]
                save_history(histfile, raw_lines)
                status_msg = f"Deleted {len(to_remove)} entry(s) matching: {target['cmd'][:40]}"

        # Filter editing
        elif key in (curses.KEY_BACKSPACE, "\x7f", "\b"):
            if query:
                query = query[:-1]
                selected = 0
                scroll_offset = 0
        elif key == "\x15":
            query = ""
            selected = 0
            scroll_offset = 0
        elif key == curses.KEY_RESIZE:
            pass
        elif isinstance(key, str) and key.isprintable():
            query += key
            selected = 0
            scroll_offset = 0


def main():
    parser = argparse.ArgumentParser(description="Interactive shell history TUI with editor")
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument("--histfile", help="Path to shell history file")
    args = parser.parse_args()

    import curses

    os.environ.setdefault("ESCDELAY", "25")
    histfile = detect_histfile(args.histfile)

    cmd_to_run = curses.wrapper(run_tui, histfile)

    if cmd_to_run:
        shell = os.environ.get("SHELL", "/bin/bash")
        print(f"$ {cmd_to_run}", flush=True)
        result = subprocess.run(cmd_to_run, shell=True, executable=shell)
        sys.exit(result.returncode)


if __name__ == "__main__":
    main()