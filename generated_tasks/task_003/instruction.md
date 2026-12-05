Implement `hidden_cursor(file=None)` in `click.termui` to hide the terminal cursor using ANSI escape sequence `\033[?25l` on enter and restore it using `\033[?25h` and stream flush on exit, only emitting sequences if the stream is connected to an interactive tty.
Work in /app. Preserve existing behavior and tests.
