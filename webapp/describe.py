"""Lists every script with its options as JSON, so that the web app can draw a form for each.

It asks the scripts themselves, so a new script or option shows up in the web app without changes here.
"""
import argparse
import json
import runpy
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


class Parsed(BaseException):
    """Carries a script's parser out of it. Not an Exception, so that no script catches it."""


def stop_at_parsing(parser, *_args, **_options):
    """Stands in for ArgumentParser.parse_args, so that a script stops before it does anything."""
    raise Parsed(parser)


def find_parser(path):
    """Return the ArgumentParser that a script makes."""
    original, search, loaded = argparse.ArgumentParser.parse_args, list(sys.path), set(sys.modules)
    argparse.ArgumentParser.parse_args = stop_at_parsing
    sys.path.insert(0, str(path.parent))  # where a script finds its shared code when it is run normally
    try:
        runpy.run_path(str(path), run_name="__main__")
    except Parsed as parsed:
        return parsed.args[0]
    finally:
        argparse.ArgumentParser.parse_args = original
        sys.path[:] = search
        # Shared code adds folders to the path when it is loaded, so the next script has to load it again.
        for name in set(sys.modules) - loaded:
            if name.endswith("_common"):
                del sys.modules[name]
    raise RuntimeError(f"{path} doesn't use argparse")


def kind_of(action):
    """Return what sort of value an option takes, which decides the field in the form.

    The kinds in server.PATH_KINDS are paths, which the server keeps inside the allowed folders. A new sort of path
    has to be recognized here, or it would go to the script unchecked. A test lists the options that count as text.
    """
    if action.nargs == 0:
        return "flag"
    if action.choices:
        return "choice"
    name = getattr(action.type, "__qualname__", "")
    if name == "folder_argument":
        return "folder"
    if name == "path_argument":
        return "any" if action.nargs == "+" else "new_folder"
    if isinstance(action.type, type) and issubclass(action.type, Path):
        return "save" if action.dest == "output" else "file"
    if name == "timestamp":
        return "time"
    if name in ("int", "float") or name.startswith("number.") or isinstance(action.default, (int, float)):
        return "number"
    return "text"


def limits(action):
    """Return the lowest and highest number that video_common.number allows, if the option uses that."""
    if not getattr(action.type, "__qualname__", "").startswith("number."):
        return {}
    known = dict(zip(action.type.__code__.co_freevars, (cell.cell_contents for cell in action.type.__closure__)))
    return {"min": known["low"], "max": known["high"], "whole": known["kind"] is int}


def describe_option(action, groups):
    """Return what a form needs to know about one option."""
    kind = kind_of(action)
    default = action.default
    needed = action.required
    if kind == "new_folder" and action.nargs == "?":
        # find_space looks at the whole disk by default, which is outside the allowed folders.
        default, needed = None, True
    return {
        "name": action.dest,
        "flag": max(action.option_strings, key=len, default=None),
        "kind": kind,
        "many": action.nargs == "+",
        "repeat": isinstance(action, argparse._AppendAction),
        "required": bool(needed),
        "default": default if isinstance(default, (str, int, float)) else None,
        "choices": [str(choice) for choice in action.choices or ()],
        # What the choices mean, if the script says so. See add_effect_arguments in effects_common.py.
        "meanings": getattr(action, "meanings", {}),
        "hint": action.metavar or "",
        "help": (action.help or "") % {"default": default},
        "group": next((index for index, group in enumerate(groups) if action in group._group_actions), None),
        "group_required": any(group.required for group in groups if action in group._group_actions),
        **limits(action),
    }


def describe(path):
    """Return what the web app needs to know about one script."""
    parser = find_parser(path)
    groups = parser._mutually_exclusive_groups
    return {
        "id": path.stem,
        "category": path.parent.name,
        "summary": parser.description,
        # Text with its own line breaks is a list for the terminal, such as the names of the effects.
        "note": "" if parser.formatter_class is argparse.RawDescriptionHelpFormatter else parser.epilog or "",
        "options": [describe_option(action, groups) for action in parser._actions if action.dest != "help"],
    }


def main():
    paths = sorted(path for path in SCRIPTS.glob("*/*.py") if not path.stem.endswith("_common"))
    print(json.dumps([describe(path) for path in paths]))


if __name__ == "__main__":
    main()
