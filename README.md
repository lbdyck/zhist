# zhist

`zhist.py` is an interactive terminal interface for searching, sorting, editing,
running, and deleting commands in a shell history file.

Current version: **0.1**

## Requirements

- Python 3
- A terminal and a Python build with the `curses` module (typically available
  on Unix-like systems)

The script uses only Python's standard library.

See [zhist.1](zhist.1) for the manual page.

## Installation

Install from PyPI:

```sh
python3 -m pip install zhist
```

Then run:

```sh
zhist
```

The manual page is installed with the package when supported by the
installation environment:

```sh
man zhist
```

## Installation from source

From the project directory:

```sh
python3 -m pip install .
```

To install directly without pip:

```sh
python3 install.py --prefix /usr/local
```

The installer copies the executable to `bin/zhist` and the manual page to
`share/man/man1/zhist.1` under the prefix. The prefix must be absolute; it
defaults to `$PREFIX` or `/usr/local`.

On z/OS USS, the installer tags installed files as ISO8859-1 when `chtag` is
available. Install the zopen `man-db` package before running `mandb`; it
provides that command. If installing into a zopen environment, run `mandb`
from that environment to refresh its manual page database.

For manual installation on z/OS USS, ensure the executable is executable and
tagged as ISO8859-1:

```sh
chmod 755 /usr/local/bin/zhist
chtag -tc ISO8859-1 /usr/local/bin/zhist
```

The manual page belongs in `/usr/local/share/man/man1/` (section 1, user
commands). Run `mandb` after installing or updating it to refresh the manual
page database. Then use `zhist` to start the program and `man zhist` to read
its manual.

## Usage

```sh
python3 zhist.py
```

After installation, run `zhist` instead. Use `zhist --version` to display the
installed version.

By default, the history file is selected in this order:

1. The path passed with `--histfile`
2. The `HISTFILE` environment variable
3. `~/.zsh_history` when `SHELL` contains `zsh`; otherwise `~/.bash_history`

For example:

```sh
python3 zhist.py --histfile ~/.zsh_history
```

## Controls

In the history list:

- **Up/Down** or **Page Up/Page Down**: move through matches
- **Type**: filter commands by a case-insensitive substring
- **Backspace**: remove the last filter character
- **Ctrl+U**: clear the filter
- **Ctrl+O** or **F2**: cycle through Recent, Oldest, Frequency, and A-Z sorting
- **F1**: open help; scroll with Up/Down or Page Up/Page Down, and close with
  F1, Esc, or Enter
- **Enter**: edit the selected command, then press Enter to run it
- **Delete** or **Ctrl+D**: delete the selected history entry
- **Esc** or **Ctrl+C**: quit

The editor supports Left/Right, Home/Ctrl+A, End/Ctrl+E, Backspace, Delete,
Ctrl+U (clear before the cursor), and Ctrl+K (clear after the cursor). Press
Enter to execute the edited command, or Esc/Ctrl+C to return without running it.

## Notes

- Deleting an entry writes the updated contents directly to the selected history
  file. In Frequency sort, deleting a command removes all of its matching
  entries.
- Running a command executes it through the shell specified by `SHELL`, or
  `/bin/bash` if `SHELL` is unset. Review edited commands before running them.
- Zsh extended-history timestamps are hidden in the list and preserved when
  saving entries that were not deleted.

## License

This project is distributed under the [MIT License](LICENSE).
