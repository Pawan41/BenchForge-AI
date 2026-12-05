import click
from click.testing import CliRunner


def test_dry_run_option_default():
    from click.decorators import dry_run_option
    @click.command()
    @dry_run_option()
    def cli(dry_run: bool):
        click.echo(f"dry_run={dry_run}")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert result.output.strip() == "dry_run=False"

    result = runner.invoke(cli, ["--dry-run"])
    assert result.exit_code == 0
    assert result.output.strip() == "dry_run=True"


def test_dry_run_option_custom_decls():
    from click.decorators import dry_run_option
    @click.command()
    @dry_run_option("-n", "--dry-run")
    def cli(dry_run: bool):
        click.echo(f"dry_run={dry_run}")

    runner = CliRunner()
    result = runner.invoke(cli, ["-n"])
    assert result.exit_code == 0
    assert result.output.strip() == "dry_run=True"


def test_dry_run_option_custom_kwargs():
    from click.decorators import dry_run_option
    custom_help = "Do not actually execute actions."

    @click.command()
    @dry_run_option(help=custom_help)
    def cli(dry_run: bool):
        click.echo(f"dry_run={dry_run}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert custom_help in result.output

    result = runner.invoke(cli, ["--dry-run"])
    assert result.exit_code == 0
    assert result.output.strip() == "dry_run=True"
