#!/usr/bin/env python3
"""Make a small picture with a percentage, such as the coverage badge in the README."""
import argparse
from html import escape
from pathlib import Path


def color(percent):
    """Return green for much, yellow for less and red for little."""
    return "#2f8f4e" if percent >= 90 else "#a87b00" if percent >= 75 else "#c0392b"


def badge(words, percent):
    """Return the badge as SVG."""
    left, right = 14 + 7 * len(words), 14 + 8 * len(f"{percent}%")
    text = f"{escape(words)}: {percent}%"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{left + right}" height="20" role="img" aria-label="{text}">'
            f"<title>{text}</title><clipPath id=\"round\"><rect width=\"{left + right}\" height=\"20\" rx=\"3\"/></clipPath>"
            f'<g clip-path="url(#round)"><rect width="{left}" height="20" fill="#444"/>'
            f'<rect x="{left}" width="{right}" height="20" fill="{color(percent)}"/></g>'
            '<g fill="#fff" text-anchor="middle" font-family="Verdana,DejaVu Sans,sans-serif" font-size="11">'
            f'<text x="{left / 2}" y="14">{escape(words)}</text><text x="{left + right / 2}" y="14">{percent}%</text></g></svg>\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("words", help="what the number is about")
    parser.add_argument("percent", type=int)
    parser.add_argument("output", type=Path, help="where to save the .svg file")
    args = parser.parse_args()
    args.output.write_text(badge(args.words, args.percent), encoding="utf-8")


if __name__ == "__main__":
    main()
