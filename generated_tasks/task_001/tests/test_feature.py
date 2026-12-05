import re
import pytest
import click
from click.testing import CliRunner


def test_regex_valid_string_pattern():
    from click.types import Regex
    regex_type = Regex(r"^\d{3}-\d{2}-\d{4}$")

    @click.command()
    @click.option("--ssn", type=regex_type)
    def cli(ssn):
        click.echo(f"SSN: {ssn}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--ssn", "123-45-6789"])
    assert result.exit_code == 0
    assert result.output == "SSN: 123-45-6789\n"


def test_regex_invalid_raises_bad_parameter():
    from click.types import Regex
    regex_type = Regex(r"^\d{3}-\d{2}-\d{4}$")

    @click.command()
    @click.option("--ssn", type=regex_type)
    def cli(ssn):
        click.echo(f"SSN: {ssn}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--ssn", "invalid-ssn"])
    assert result.exit_code != 0
    assert "invalid-ssn" in result.output
    assert "does not match the pattern" in result.output
    pattern = r"^\d{3}-\d{2}-\d{4}$"
    assert pattern in result.output or repr(pattern) in result.output


def test_regex_compiled_pattern_and_flags():
    from click.types import Regex
    compiled = re.compile(r"^[a-z]+$", re.IGNORECASE)
    regex_type = Regex(compiled)

    @click.command()
    @click.argument("word", type=regex_type)
    def cli(word):
        click.echo(f"Word: {word}")

    runner = CliRunner()
    result = runner.invoke(cli, ["Hello"])
    assert result.exit_code == 0
    assert result.output == "Word: Hello\n"


def test_regex_match_entire_false():
    from click.types import Regex
    # Partial matching
    regex_type = Regex(r"\d{3}", match_entire=False)

    @click.command()
    @click.option("--code", type=regex_type)
    def cli(code):
        click.echo(f"Code: {code}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--code", "abc123xyz"])
    assert result.exit_code == 0
    assert result.output == "Code: abc123xyz\n"

    # Full match fails if match_entire=True (default)
    regex_full = Regex(r"\d{3}")

    @click.command()
    @click.option("--code", type=regex_full)
    def cli2(code):
        click.echo(f"Code: {code}")

    result2 = runner.invoke(cli2, ["--code", "abc123xyz"])
    assert result2.exit_code != 0


def test_regex_metavar_and_help():
    from click.types import Regex
    regex_type = Regex(r"[0-9]+")

    @click.command()
    @click.option("--num", type=regex_type, help="A number option.")
    def cli(num):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert "--num [0-9]+" in result.output

    regex_custom_name = Regex(r"[0-9]+", name="NUM_PATTERN")

    @click.command()
    @click.option("--num", type=regex_custom_name, help="A number option.")
    def cli2(num):
        pass

    result2 = runner.invoke(cli2, ["--help"])
    assert "--num NUM_PATTERN" in result2.output


def test_regex_string_pattern_with_flags():
    from click.types import Regex

    regex_type = Regex(r"[a-z]+", flags=re.IGNORECASE)

    @click.command()
    @click.argument("word", type=regex_type)
    def cli(word):
        click.echo(word)

    runner = CliRunner()

    result = runner.invoke(cli, ["HELLO"])
    assert result.exit_code == 0
    assert result.output == "HELLO\n"

    result = runner.invoke(cli, ["123"])
    assert result.exit_code != 0
