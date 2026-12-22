"""Counts what the web app does, in the text format that Prometheus and Grafana read."""
import threading
import time

HELP = {
    "helpful_start_time_seconds": ("gauge", "When the web app started, in seconds since 1970."),
    "helpful_runs_running": ("gauge", "Scripts that are running now."),
    "helpful_runs_total": ("counter", "Runs that ended, by script and result."),
    "helpful_run_seconds_total": ("counter", "Time that runs took, by script."),
    "helpful_http_requests_total": ("counter", "Answered requests, by method and status."),
    "helpful_http_request_seconds_total": ("counter", "Time that answering took, without live output."),
    "helpful_wrong_passwords_total": ("counter", "Refused attempts to sign in."),
}


class Metrics:
    """The counters. Restarting the web app sets them back to zero, which Prometheus expects."""

    def __init__(self):
        """Start counting."""
        self.values = {("helpful_start_time_seconds", ()): time.time(), ("helpful_wrong_passwords_total", ()): 0}
        self.lock = threading.Lock()

    def add(self, name, amount=1, **labels):
        """Raise a counter. Labels must come from a small fixed set, because each combination is kept."""
        key = name, tuple(labels.items())
        with self.lock:
            self.values[key] = self.values.get(key, 0) + amount

    def text(self, running):
        """Return everything as text. running is the number of scripts that are running."""
        with self.lock:
            values = {**self.values, ("helpful_runs_running", ()): running}
        lines = []
        for name, (kind, about) in HELP.items():
            lines += [f"# HELP {name} {about}", f"# TYPE {name} {kind}"]
            for (which, labels), value in sorted(values.items()):
                if which == name:
                    shown = ",".join(f'{label}="{content}"' for label, content in labels)
                    lines.append(f"{name}{{{shown}}} {value:.15g}" if shown else f"{name} {value:.15g}")
        return "\n".join(lines) + "\n"
