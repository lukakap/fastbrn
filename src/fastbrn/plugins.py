"""Plugin system for importing predefined command packs."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml

# Plugin directories
BUILTIN_PLUGINS_DIR = Path(__file__).parent / "plugins"
USER_PLUGINS_DIR = Path.home() / ".fastbrn" / "plugins"


@dataclass
class CommandEntry:
    """A command entry from a plugin."""

    description: str
    command: str
    tags: list[str]


@dataclass
class Plugin:
    """A plugin containing a collection of commands."""

    name: str
    description: str
    tags: list[str]
    commands: list[CommandEntry]
    path: Path

    @classmethod
    def from_file(cls, path: Path) -> "Plugin":
        """Load a plugin from a YAML file."""
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)

        commands = []
        for cmd in data.get("commands", []):
            commands.append(
                CommandEntry(
                    description=cmd["description"],
                    command=cmd["command"],
                    tags=cmd.get("tags", []),
                )
            )

        return cls(
            name=data["name"],
            description=data.get("description", ""),
            tags=data.get("tags", []),
            commands=commands,
            path=path,
        )


def get_plugin_paths() -> dict[str, Path]:
    """Get all available plugin paths, keyed by plugin name.

    User plugins override built-in plugins with the same name.
    """
    plugins: dict[str, Path] = {}

    # Load built-in plugins first
    if BUILTIN_PLUGINS_DIR.exists():
        for f in BUILTIN_PLUGINS_DIR.glob("*.yaml"):
            name = f.stem
            plugins[name] = f

    # User plugins override built-in
    if USER_PLUGINS_DIR.exists():
        for f in USER_PLUGINS_DIR.glob("*.yaml"):
            name = f.stem
            plugins[name] = f

    return plugins


def list_plugins() -> list[tuple[str, str, str]]:
    """List all available plugins.

    Returns list of (name, description, source) tuples.
    """
    result = []
    paths = get_plugin_paths()

    for _name, path in sorted(paths.items()):
        try:
            plugin = Plugin.from_file(path)
            source = (
                "user"
                if USER_PLUGINS_DIR in path.parents or path.parent == USER_PLUGINS_DIR
                else "built-in"
            )
            result.append((plugin.name, plugin.description, source))
        except Exception:
            # Skip invalid plugins
            continue

    return result


def load_plugin(name_or_path: str) -> Optional[Plugin]:
    """Load a plugin by name or file path.

    Args:
        name_or_path: Either a plugin name (e.g., "kubectl") or a file path

    Returns:
        Plugin if found and valid, None otherwise
    """
    # Check if it's a file path
    if os.path.exists(name_or_path):
        return Plugin.from_file(Path(name_or_path))

    # Look up by name
    paths = get_plugin_paths()
    if name_or_path in paths:
        return Plugin.from_file(paths[name_or_path])

    return None
