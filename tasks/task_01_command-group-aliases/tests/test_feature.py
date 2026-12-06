import pytest
from click.testing import CliRunner
import click

def test_group_alias_execution():
    @click.group(aliases={"st": "status"})
    def cli():
        pass

    @cli.command()
    def status():
        click.echo("System is running")

    runner = CliRunner()
    result = runner.invoke(cli, ["st"])
    assert result.exit_code == 0
    assert "System is running" in result.output

def test_group_get_command_and_add_alias():
    group = click.Group(name="cli")

    @group.command()
    def info():
        pass

    group.add_alias("inf", "info")
    assert group.get_command(None, "inf") is info
    assert group.get_command(None, "info") is info
    assert group.get_command(None, "nonexistent") is None

    with pytest.raises(KeyError):
        group.add_alias("bad", "missing")

def test_group_alias_help_display():
    @click.group(aliases={"ci": "commit"})
    def cli():
        pass

    @cli.command()
    def commit():
        """Commit changes."""
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "commit (ci)" in result.output
