import click
from click.testing import CliRunner


class CustomError(Exception):
    pass


class SpecificCustomError(CustomError):
    pass


def test_exit_code_map_command_level():
    @click.command(exit_code_map={CustomError: 42})
    def cli():
        raise CustomError("boom")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 42


def test_exit_code_map_unmapped_exception():
    @click.command(exit_code_map={CustomError: 42})
    def cli():
        raise ValueError("standard error")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 1
    assert isinstance(result.exception, ValueError)


def test_exit_code_map_subclass_resolution_order():
    @click.command(
        exit_code_map={
            SpecificCustomError: 20,
            CustomError: 10,
        }
    )
    def cli():
        raise SpecificCustomError("specific boom")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 20


def test_exit_code_map_context_level_and_inheritance():
    @click.group(exit_code_map={CustomError: 55})
    def cli():
        pass

    @cli.command()
    def sub():
        raise CustomError("sub boom")

    runner = CliRunner()
    result = runner.invoke(cli, ["sub"])
    assert result.exit_code == 55
