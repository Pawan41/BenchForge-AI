Add `format_table(headers, rows, col_spacing=2, max_width=None)` to `src/click/formatting.py` for rendering aligned tabular CLI output with ANSI awareness, divider lines, uneven row padding, and max_width adaptation.
Work in /app. Preserve existing behavior and tests.

Requirements:
- Measure column widths using visible characters, ignoring ANSI styling.
- Pad every column, including the final column.
- Support missing headers and uneven rows.
- Wrap long cells without discarding their content.
- Respect max_width, including column spacing.
- Raise ValueError if max_width cannot accommodate all columns.
