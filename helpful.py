#!/usr/bin/env python3
"""One command for all the scripts: list them, find the right one, run it, and save several as a job."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "files")]

from files_common import run, say

from toolkit import VERSION, catalog, jobs, setup

EXAMPLES = """examples:
  helpful find duplicate                   look for a script by what it does
  helpful compress_video talk.mov          run a script
  helpful compress_video --help            show its options
  helpful job new nightly                  save several scripts as one job
"""


def list_scripts(args):
    """Print every script with what it does, or only those in one category."""
    scripts = catalog.scripts()
    if args.category:
        scripts = [script for script in scripts if script.category == args.category]
    show(scripts)
    if not args.category:
        say('\nRun one with "helpful NAME", or see its options with "helpful NAME --help".')


def show(scripts):
    """Print scripts under the names of their categories."""
    width = max(len(script.name) for script in scripts)
    category = None
    for script in scripts:
        if script.category != category:
            say(f"{'' if category is None else chr(10)}{script.category.capitalize()}")
            category = script.category
        say(f"  {script.name:{width}}  {script.summary}")


def find_scripts(args):
    """Print the scripts that have to do with some words. Exit with 1 if there are none."""
    found = catalog.search(args.words)
    if not found:
        sys.exit(f"No script is about {' '.join(args.words)}. \"helpful list\" shows them all.")
    show(found)


def show_docs(args):
    """Print the documentation page of a script."""
    say(catalog.find(args.script).page.read_text(encoding="utf-8").rstrip())


def job_parser(commands):
    """Add the job command and what can be done with a job."""
    parser = commands.add_parser("job", help="run several scripts in order", description=jobs.__doc__)
    parser.set_defaults(action=jobs.show_all)
    actions = parser.add_subparsers(metavar="ACTION")
    for name, action, about in (
            ("list", jobs.show_all, "show the saved jobs, which is also what happens without an action"),
            ("new", jobs.create, "make a job for you to fill in"),
            ("check", jobs.check, "look for mistakes in a job without running it"),
            ("run", jobs.run_job, "run a job"),
            ("log", jobs.show_log, "show what the last run printed"),
            ("schedule", jobs.schedule, "show how to run a job every day")):
        one = actions.add_parser(name, help=about, description=f"{about[0].upper()}{about[1:]}.")
        one.set_defaults(action=action)
        if name != "list":
            one.add_argument("name", type=jobs.job_name, help="name of the job")
        if name == "run":
            one.add_argument("--quiet", action="store_true", help="print nothing unless something fails")
        if name == "schedule":
            one.add_argument("time", type=jobs.time_of_day, help="when to start it, such as 2:30 or 14:00")


def make_parser():
    """Return the parser for everything except running a script or the web app."""
    parser = argparse.ArgumentParser(prog="helpful", description=__doc__, epilog=EXAMPLES,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.set_defaults(action=list_scripts, category=None)
    parser.add_argument("--version", action="version", version=f"helpful scripts {VERSION}")
    commands = parser.add_subparsers(metavar="COMMAND")

    one = commands.add_parser("list", help="show every script", description="Show every script.")
    one.add_argument("category", nargs="?", choices=catalog.categories(), help="only the scripts in this category")
    one.set_defaults(action=list_scripts)

    one = commands.add_parser("find", help="look for a script by what it does",
                              description="Look for a script by what it does.")
    one.add_argument("words", nargs="+", metavar="word", help="such as: photos date")
    one.set_defaults(action=find_scripts)

    one = commands.add_parser("docs", help="read the page about a script", description="Read the page about a script.")
    one.add_argument("script", help="name of the script")
    one.set_defaults(action=show_docs)

    job_parser(commands)

    # Only here for the list of commands. main() hands everything after "web" to the web app.
    commands.add_parser("web", help="run the scripts from a web browser", add_help=False)

    one = commands.add_parser("doctor", help="check that this computer has what the scripts need",
                              description="Check that this computer has what the scripts need.")
    one.set_defaults(action=setup.doctor)

    one = commands.add_parser("install", help='make "helpful" work from any folder',
                              description='Make "helpful" work from any folder, for your account only.')
    one.add_argument("--remove", action="store_true", help="undo it. The scripts and jobs stay")
    one.set_defaults(action=setup.install)
    return parser, set(commands.choices)


def main():
    parser, commands = make_parser()
    words = sys.argv[1:]
    if words and words[0].lower() == "help":
        words = [*words[1:2], "--help"]  # many commands work this way, so people try it
    elif words and words[0].lower() in commands:
        words[0] = words[0].lower()
    try:
        if words and words[0] == "web":
            catalog.start(ROOT / "webapp" / "server.py", words[1:])
        elif words and not words[0].startswith("-") and words[0] not in commands:
            # A script gets the rest exactly as it was typed, because it has its own options.
            catalog.start(catalog.find(words[0]).path, words[1:])
        else:
            args = parser.parse_args(words)
            run(lambda: args.action(args))
    except catalog.Problem as problem:
        sys.exit(f"Error: {problem}")


if __name__ == "__main__":
    main()
