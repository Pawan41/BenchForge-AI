import pytest
from click import style
from click._compat import strip_ansi, term_len


def test_format_table_headers_and_divider():
    from click.formatting import format_table
    headers = ["Name", "Role"]
    rows = [["Alice", "Admin"], ["Bob", "User"]]
    result = format_table(headers, rows)
    lines = result.splitlines()

    assert len(lines) == 4
    assert lines[0] == "Name   Role "
    assert lines[1] == "-----  -----"
    assert lines[2] == "Alice  Admin"
    assert lines[3] == "Bob    User "


def test_format_table_no_headers():
    from click.formatting import format_table
    rows = [["Alice", "Admin"], ["Bob", "User"]]
    result = format_table(None, rows)
    lines = result.splitlines()

    assert len(lines) == 2
    assert lines[0] == "Alice  Admin"
    assert lines[1] == "Bob    User "


def test_format_table_ansi_awareness():
    from click.formatting import format_table
    styled_alice = style("Alice", fg="red", bold=True)
    styled_admin = style("Admin", fg="green")
    headers = ["Name", "Role"]
    rows = [[styled_alice, styled_admin], ["Bob", "User"]]

    result = format_table(headers, rows)
    plain_lines = [strip_ansi(line) for line in result.splitlines()]

    # Visible width should match plain alignment identically
    assert plain_lines[0] == "Name   Role "
    assert plain_lines[1] == "-----  -----"
    assert plain_lines[2] == "Alice  Admin"
    assert plain_lines[3] == "Bob    User "


def test_format_table_uneven_rows():
    from click.formatting import format_table
    headers = ["Col1", "Col2", "Col3"]
    rows = [
        ["A"],
        ["B", "C"],
        ["D", "E", "F"],
    ]
    result = format_table(headers, rows)
    lines = result.splitlines()

    assert len(lines) == 5
    assert lines[0] == "Col1  Col2  Col3"
    assert lines[1] == "----  ----  ----"
    assert lines[2] == "A" + " " * 15
    assert lines[3] == "B     C         "
    assert lines[4] == "D     E     F   "


def test_format_table_custom_spacing():
    from click.formatting import format_table
    headers = ["A", "B"]
    rows = [["1", "2"]]
    result = format_table(headers, rows, col_spacing=4)
    lines = result.splitlines()

    assert lines[0] == "A    B"
    assert lines[1] == "-    -"
    assert lines[2] == "1    2"


def test_format_table_max_width():
    from click.formatting import format_table
    headers = ["LongHeaderOne", "LongHeaderTwo"]
    rows = [["A" * 30, "B" * 30]]
    result = format_table(headers, rows, max_width=40)
    lines = result.splitlines()

    for line in lines:
        assert term_len(line) <= 40


def test_format_table_preserves_wrapped_content():
    from click.formatting import format_table

    result = format_table(
        None,
        [["A" * 30, "B" * 30]],
        max_width=40,
    )

    assert result.count("A") == 30
    assert result.count("B") == 30
    assert all(term_len(line) <= 40 for line in result.splitlines())


def test_format_table_impossible_width():
    from click.formatting import format_table

    with pytest.raises(ValueError):
        format_table(["A", "B"], [], max_width=2)


def test_format_table_ansi_short_cell_padding():
    from click.formatting import format_table

    styled_bob = style("Bob", fg="red", bold=True)
    styled_user = style("User", fg="green")

    result = format_table(
        ["Name", "Role"],
        [
            [styled_bob, styled_user],
            ["Alice", "Admin"],
        ],
    )

    lines = result.splitlines()
    plain_lines = [strip_ansi(line) for line in lines]

    assert plain_lines[0] == "Name   Role "
    assert plain_lines[1] == "-----  -----"
    assert plain_lines[2] == "Bob    User "
    assert plain_lines[3] == "Alice  Admin"

    assert styled_bob in lines[2]
    assert styled_user in lines[2]
    assert all(term_len(line) == 12 for line in lines)
