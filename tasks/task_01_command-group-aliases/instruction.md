# Feature Instruction: Subcommand Alias Support for Group Commands

## Overview
Add subcommand alias mapping support to `click.Group` and the `click.group` decorator in pallets/click (version 8.5.1). This allows users to invoke existing subcommands via alternate names or short aliases without having to duplicate command instances.

## Specification

### 1. `click.Group` Updates
- Add an `aliases` parameter to the `Group.__init__` constructor:
  - Signature: `aliases: dict[str, str] | None = None`
  - If provided, maps alias strings to target subcommand names. Defaults to an empty dictionary.
- Add a method `add_alias(self, alias: str, command_name: str) -> None`:
  - Registers an alias for an existing command.
  - If `command_name` does not exist in `self.commands`, raise a `KeyError` with an appropriate error message (e.g., `KeyError("Command '...' not found.")`).
- Update `Group.get_command(self, ctx: Context, cmd_name: str) -> Command | None`:
  - Resolve `cmd_name` using the alias mapping if present, then return the underlying `Command` instance.
- Update help text generation for subcommands:
  - When displaying subcommands in group help text, format subcommands that have aliases to show the aliases next to the target command name (e.g., `command_name (alias1, alias2)`).

### 2. `click.group` Decorator Updates
- Update `click.group` to accept an `aliases` parameter:
  - Signature: `aliases: dict[str, str] | None = None`
  - Pass the `aliases` attribute through to the underlying `Group` initialization attributes.

## Edge Cases & Behaviors
- Invoking the CLI with an alias successfully resolves and executes the target subcommand's callback with exit code 0 on success.
- `Group.get_command` returns the correct `Command` object for both the primary command name and its defined aliases, and returns `None` for nonexistent aliases.
- Help output displays aliases correctly next to their respective primary subcommands.