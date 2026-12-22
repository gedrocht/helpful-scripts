"""Access tokens for programs that use the API, such as Postman, curl or a script of your own.

A token is a long random text. Only its hash is saved, so a token can't be shown again.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import time

PREFIX = "hs_"  # so that a token is easy to recognize, also for programs that look for leaked secrets
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


class DamagedTokens(Exception):
    """The file with the tokens can't be understood."""


def write_private(path, data):
    """Save data as JSON in a file that only this user can read. The old file stays until the new one is complete."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    partial.unlink(missing_ok=True)  # so that the permissions below are really used
    with open(partial, "x", encoding="utf-8", opener=lambda name, flags: os.open(name, flags, 0o600)) as file:
        json.dump(data, file)
    os.replace(partial, path)


class Tokens:
    """The tokens in one file. It is read again for each check, so a removed token stops working at once."""

    def __init__(self, path):
        """The file doesn't have to exist yet."""
        self.path = path

    def read(self):
        """Return {name: {"hash", "read_only", "created"}}. Raise DamagedTokens if the file makes no sense."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except ValueError:
            data = None
        if not isinstance(data, dict) or not all(
                isinstance(token, dict) and re.fullmatch("[0-9a-f]{64}", str(token.get("hash")))
                and isinstance(token.get("read_only"), bool) and type(token.get("created")) is int
                and 0 <= token["created"] < 2 ** 32 for token in data.values()):
            raise DamagedTokens(f"{self.path} is damaged. Delete it, and make new tokens with --new-token")
        return data

    def add(self, name, read_only=False):
        """Save a new token and return it. Raise ValueError if the name can't be used."""
        if not NAME.fullmatch(name):
            raise ValueError("use only letters, digits, dots, - and _ in the name of a token")
        tokens = self.read()
        if name in tokens:
            raise ValueError(f"there is a token called {name} already. Remove it first, or choose another name")
        token = PREFIX + secrets.token_urlsafe(32)
        tokens[name] = {"hash": self.scramble(token), "read_only": read_only, "created": int(time.time())}
        write_private(self.path, tokens)
        return token

    def remove(self, name):
        """Forget a token. Raise ValueError if there is none with this name."""
        tokens = self.read()
        if name not in tokens:
            raise ValueError(f"there is no token called {name}")
        del tokens[name]
        write_private(self.path, tokens)

    def find(self, token):
        """Return (name, whether it may only read) for a token, or None if it isn't valid."""
        given = self.scramble(token)
        for name, known in self.read().items():
            if hmac.compare_digest(known["hash"], given):
                return name, known["read_only"]
        return None

    @staticmethod
    def scramble(token):
        """Return the hash of a token. A fast one is enough, because nobody can guess 256 random bits."""
        return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()
