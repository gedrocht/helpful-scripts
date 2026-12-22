#!/usr/bin/env python3
"""Describes the API of the web app in the OpenAPI format, which Swagger, Postman and code generators read.

The options of each script come from describe.py, so a new script shows up here without changes. Run this by itself to
write the description and a Postman collection to docs/api/.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from toolkit import VERSION

BASE = "/api/v1"
# A folder and a file in it, for the examples.
EXAMPLES = {"video": ("/home/you/Videos", "talk.mp4"), "audio": ("/home/you/Music", "interview.mp3"),
            "images": ("/home/you/Pictures", "photo.jpg"), "data": ("/home/you/Documents", "contacts.csv")}
ABOUT = f"""Runs the [helpful scripts](https://github.com/gedrocht/helpful-scripts) from any program.
The web page uses this API too, so it can do everything that the page can.

**Signing in.** Programs send an access token: `Authorization: Bearer hs_...`. Make one with
`python3 webapp/server.py --new-token NAME`. In a browser that is signed in to the web app, everything works without one.

**Running a script.** `POST {BASE}/scripts/NAME/runs` starts it and answers at once. Follow the run with
`GET {BASE}/runs/ID/events`, or ask for `GET {BASE}/runs/ID` until its `status` isn't `running`.

**Changing files.** A script that moves, renames or deletes files only shows a preview. If the finished run says
`can_apply`, then `POST {BASE}/runs/ID/apply` makes the changes.

**Paths** are those of the computer that runs the web app, and only the folders that it was started with can be used."""


def ref(name):
    """Point to a schema that several places use."""
    return {"$ref": f"#/components/schemas/{name}"}


def content(schema, kind="application/json", example=None):
    """Return the part that says what a request or an answer holds."""
    return {"content": {kind: {"schema": schema, **({"example": example} if example is not None else {})}}}


def thing(about, needed=None, /, **properties):
    """Return the schema of an object. Every property is required, unless needed lists the ones that are."""
    return {"type": "object", "description": about, "properties": properties,
            "required": list(properties) if needed is None else needed}


def text(about, **more):
    """Return the schema of a text."""
    return {"type": "string", "description": about, **more}


def maybe(schema):
    """Let a value also be null."""
    return {**schema, "type": [schema["type"], "null"]}


YES_NO, WHOLE, NUMBER = {"type": "boolean"}, {"type": "integer"}, {"type": "number"}
STATUS = text("How it is going. failed also covers a script that found a problem, such as a damaged video.",
              enum=["running", "done", "failed", "stopped"])
SUMMARY = {
    "id": text("Identifies the run."), "script": text("The name of the script."), "status": STATUS,
    "started": text("When it started, in UTC.", format="date-time"),
    "seconds": {**NUMBER, "description": "How long it took, or how long it has been running."},
    "applies": {**YES_NO, "description": "Whether this run makes the changes that a preview showed."},
}
DETAILS = {
    **SUMMARY,
    "exit_code": {"type": ["integer", "null"], "description": "0 if all went well, and null while it is running."},
    "options": {"type": "object", "description": "What the script was started with."},
    "command": text("What to type in a terminal to do the same."),
    "applied_by": maybe(text("The run that made the changes of this preview.")),
    "can_apply": {**YES_NO, "description": "Whether this was a preview with changes that can now be made."},
    "results": {"type": "array", "items": ref("Result"), "description": "The files that it made, once it is over. At "
                "most 1,000. Moved and renamed files aren't among them."},
    "output": text("What the script printed, from the character that was asked for."),
    "length": {**WHOLE, "description": "Length of the whole output in characters. Use it as `from` next time."},
}
SCHEMAS = {
    "Problem": thing("Why a request was refused, as in RFC 9457.", type=text("Always about:blank."),
                     title=text("What the status means."), status=WHOLE, detail=text("What is wrong, for people."),
                     request_id=text("Finds the request in the log.")),
    "RunSummary": thing("A run, without its output.", **SUMMARY),
    "Run": thing("One run of a script.", **DETAILS),
    "Result": thing("A file that a run made.", number={**WHOLE, "description": "Its number in this run."},
                    name=text("Its name."), path=text("Its whole path."), size={**WHOLE, "description": "In bytes."},
                    type=maybe(text("Its media type if browsers can show it, such as video/mp4. Otherwise null."))),
    "Option": thing(
        "One option of a script.", ["name", "kind", "required"], name=text("Its name in a request."),
        flag=maybe(text("Its name on the command line, or null if it has none there.")),
        kind=text("What sort of value it takes.",
                  enum=["flag", "choice", "number", "time", "text", "file", "folder", "new_folder", "any", "save"]),
        many={**YES_NO, "description": "Whether it takes a list."},
        repeat={**YES_NO, "description": "Whether it is an option that can be repeated, which also takes a list."},
        required=YES_NO, default={"description": "What happens without it."},
        choices={"type": "array", "items": {"type": "string"}}, hint=text("What to call the value."),
        meanings={"type": "object", "additionalProperties": {"type": "string"},
                  "description": "What the choices mean, if their names don't say enough."},
        help=text("What it does."), min=NUMBER, max=NUMBER, whole=YES_NO,
        group={"type": ["integer", "null"], "description": "Only one option of each group can be used."},
        group_required={**YES_NO, "description": "Whether one of the group is needed."}),
    "Script": thing("A script.", id=text("Its name."), category=text("Its folder."), summary=text("What it does."),
                    note=text("More about it, or nothing."), options={"type": "array", "items": ref("Option")}),
    "Folder": thing(
        "What is in a folder.", path=text("The folder, or nothing for the list of folders that can be used."),
        parent=maybe(text("The folder above it. Empty means the list of folders, and null means there is none.")),
        cut={**YES_NO, "description": "Whether there is more than fits. Use a filter to find the rest."},
        entries={"type": "array", "items": thing(
            "A file or a folder.", ["name", "path", "folder"], name=text("Its name."), path=text("Its whole path."),
            folder=YES_NO, size={**WHOLE, "description": "In bytes."},
            changed={**NUMBER, "description": "In seconds since 1970."})}),
    "Info": thing("About this web app.", version=text("Of the scripts."), computer=text("The name of the computer."),
                  most_running={**WHOLE, "description": "How many scripts can run at the same time."},
                  folders={"type": "array", "items": {"type": "string"}, "description": "What the scripts may use."},
                  read_only={**YES_NO, "description": "Whether your access token can only read."}),
}
REFUSALS = {
    400: "Something is wrong with the request.", 401: "Not signed in, or the access token isn't valid.",
    403: "Not allowed, such as a file outside the folders that can be used.", 404: "There is no such thing.",
    409: "Not possible now.", 413: "Too long.", 415: "Not JSON.", 416: "The file isn't that long.", 429: "Too much at once. Try again later.",
}


def option_schema(option, others):
    """Return the schema of the value for one option. others are the options that can't be used together with it."""
    kind = option["kind"]
    if kind == "flag":
        schema = {"type": "boolean"}
    elif kind == "number":
        schema = {"type": "integer" if option.get("whole") else "number"}
        schema.update({key: option[name] for key, name in (("minimum", "min"), ("maximum", "max")) if name in option})
    else:
        schema = {"type": "string"}
        if kind == "choice":
            schema["enum"] = option["choices"]
    if option["many"] or option["repeat"]:
        schema = {"type": "array", "items": schema}
        if option["required"]:
            schema["minItems"] = 1
    about = option["help"][:1].upper() + option["help"][1:]
    if others:
        about = f"{about.rstrip('.')}. Not together with {' or '.join(others)}.".lstrip(". ")
    if option["meanings"]:
        about += "\n\n" + "\n".join(f"- `{name}`: {meaning}" for name, meaning in option["meanings"].items())
    if about:
        schema["description"] = about
    if option["default"] is not None and schema["type"] != "array" and kind != "time":
        # A default of 0 often means "nothing", and the help says so.
        schema["default"] = option["default"] if kind != "choice" else str(option["default"])
    return schema


def example_of(script):
    """Return options that the script needs, as an example."""
    folder, file = EXAMPLES.get(script["category"], ("/home/you/Downloads", "letter.txt"))
    values = {"folder": folder, "new_folder": folder, "file": f"{folder}/{file}", "any": f"{folder}/{file}"}
    example = {}
    for option in script["options"]:
        if option["required"] or option["many"]:
            value = values.get(option["kind"], "text")
            if option["kind"] == "number":
                value = max(option.get("min", 1), min(2, option.get("max", 2)))
            if option["kind"] == "choice":
                value = option["choices"][0]
            example[option["name"]] = [value] if option["many"] or option["repeat"] else value
    groups = {option["group"]: option for option in reversed(script["options"]) if option["group_required"]}
    for option in groups.values():
        example[option["name"]] = {"flag": True, "number": 2, "time": "10:00"}.get(option["kind"], "text")
    return example


def start_operation(script):
    """Describe how to start one script."""
    options = [option for option in script["options"] if option["name"] != "apply"]
    previews = len(options) < len(script["options"])
    properties = {}
    for option in options:
        others = [other["name"] for other in options
                  if option["group"] is not None and other["group"] == option["group"] and other is not option]
        properties[option["name"]] = option_schema(option, others)
    schema = {"type": "object", "properties": properties, "additionalProperties": False}
    needed = [option["name"] for option in options if option["required"]]
    if needed:
        schema["required"] = needed
    about = " ".join(filter(None, [script["summary"], script["note"]]))
    if previews:
        about += " Here it always shows a preview first, which you can then apply."
    return {
        "tags": [f"{script['category']} scripts"], "operationId": script["id"], "summary": script["summary"].split(". ")[0].rstrip("."),
        "description": about,
        "requestBody": {"required": True, **content(schema, example=example_of(script))},
        "responses": {"201": {"description": "It is running.", "headers": {"Location": {
            "description": "The address of the run.", "schema": {"type": "string"}}}, **content(ref("Run"))},
            **refusals(400, 401, 403, 413, 415, 429)},
    }


def refusals(*statuses):
    """Return the answers with these statuses."""
    return {str(status): {"description": REFUSALS[status], **content(ref("Problem"), "application/problem+json")}
            for status in statuses}


def operation(name, tag, summary, answer, *statuses, status=200, **more):
    """Describe one thing that the API can do. answer is what it sends, or None for nothing."""
    good = {"description": "Done." if answer is None else "The answer.", **(answer or {})}
    return {"tags": [tag], "operationId": name, "summary": summary, **more,
            "responses": {str(status): good, **refusals(*statuses)}}


def describe_api(scripts):
    """Return the whole description. scripts is the list that describe.py makes."""
    run = {"name": "run", "in": "path", "required": True, "description": "The id of a run.", "schema": {"type": "string"}}
    start = {"name": "from", "in": "query", "description": "Leave out this many characters of the output.",
             "schema": {"type": "integer", "minimum": 0}}
    script = {"name": "script", "in": "path", "required": True, "description": "The name of a script.",
              "schema": {"type": "string", "enum": [item["id"] for item in scripts]}}
    details = content(ref("Run"))
    paths = {
        "/health": {"get": operation("health", "server", "Is it working?", content(
            thing("The answer.", status=text("Always ok."))), security=[],
            description="Needs no password, so that a program can watch the web app.")},
        "/info": {"get": operation("info", "server", "About this web app", content(ref("Info")), 401)},
        "/metrics": {"get": operation("metrics", "server", "Counters for Prometheus", content(
            {"type": "string"}, "text/plain"), 401, description="How many runs and requests there were, and how long "
            "they took. A read-only access token is enough.")},
        "/openapi.json": {"get": operation("description", "server", "This description", content({"type": "object"}), 401)},
        "/session": {
            "post": operation(
                "sign_in", "session", "Sign in with the password", content(thing("The session.", hours={
                    **WHOLE, "description": "How long it lasts."})), 400, 403, 413, 415, 429, security=[],
                description="For browsers: the answer sets a cookie. Programs should use an access token instead.",
                requestBody={"required": True, **content(thing("What to sign in with.", password=text(
                    "The password.", format="password")))}),
            "delete": operation("sign_out", "session", "Sign out", None, 401, status=204)},
        "/scripts": {"get": operation("list_scripts", "scripts", "List every script with its options", content(
            thing("The scripts.", scripts={"type": "array", "items": ref("Script")})), 401)},
        "/scripts/{script}": {"get": operation("show_script", "scripts", "Describe one script", content(ref("Script")),
                                               401, 404, parameters=[script])},
        "/files": {"post": operation(
            "list_files", "files", "List a folder", content(ref("Folder")), 400, 401, 403, 413, 415,
            description="Leave out the path to see which folders can be used. This changes nothing. It is a POST so that "
                        "the names of your folders don't end up in addresses, which are often logged.",
            requestBody={"required": True, **content(thing(
                "What to list.", [], path=text("The folder."), filter=text("Only names that contain this.")),
                example={"path": "/home/you/Videos", "filter": ".mp4"})})},
        "/runs": {"get": operation("list_runs", "runs", "List the last runs", content(
            thing("The runs, the newest first.", runs={"type": "array", "items": ref("RunSummary")})), 401)},
        "/runs/{run}": {
            "get": operation("show_run", "runs", "Show a run and its output", details, 401, 404, parameters=[run, start]),
            "delete": operation("forget_run", "runs", "Remove a finished run from the list", None, 401, 403, 404, 409,
                                status=204, parameters=[run], description="The files that it made stay.")},
        "/runs/{run}/events": {"get": operation(
            "follow_run", "runs", "Follow a run live", content({"type": "string"}, "text/event-stream"), 401, 404, 429,
            parameters=[run, start], description="Server-sent events. `output` has new output, `status` comes every "
            "second, and `end` is the last one. The data of each is JSON with the names of a run. `status` leaves "
            "out `options` and `command`, which stay the same.")},
        "/runs/{run}/results/{number}": {"get": operation(
            "show_result", "runs", "Open or download a result", content({"type": "string", "format": "binary"},
                                                                       "application/octet-stream"),
            401, 403, 404, 416, parameters=[
                run, {"name": "number", "in": "path", "required": True, "schema": {"type": "string"},
                      "description": "The number of the result, from `results` of the run. The first one is 0."},
                {"name": "download", "in": "query", "schema": {"type": "string", "enum": ["1"]},
                 "description": "Asks a browser to save the file instead of showing it."}],
            description="Sends the file with its own media type. A `Range` header gets a part of it, with status 206. "
            "Read-only access tokens can't use this.")},
        "/runs/{run}/apply": {"post": operation(
            "apply_run", "runs", "Make the changes of a preview", details, 401, 403, 404, 409, 429, status=201,
            parameters=[run], description="Runs the script again with the same options, and this time for real. There "
            "is no undo.")},
        "/runs/{run}/stop": {"post": operation(
            "stop_run", "runs", "Stop a run", details, 401, 403, 404, status=202, parameters=[run],
            description="Asks the script to stop and clean up. After a while it is ended by force.")},
    }
    for item in scripts:
        paths[f"/scripts/{item['id']}/runs"] = {"post": start_operation(item)}
    categories = list(dict.fromkeys(item["category"] for item in scripts))
    return {
        "openapi": "3.1.0",
        "info": {"title": "Helpful scripts", "version": VERSION, "description": ABOUT},
        "servers": [{"url": BASE, "description": "The web app that shows this page"},
                    {"url": f"http://localhost:8765{BASE}", "description": "A web app on this computer"}],
        "tags": [{"name": f"{category} scripts", "description": "Start one of these"} for category in categories]
        + [{"name": name, "description": about} for name, about in (
            ("runs", "Follow, apply and stop what was started"), ("scripts", "What there is to run"),
            ("files", "Find the files to use"), ("session", "Signing in with a browser"), ("server", "The web app itself"))],
        "security": [{"token": []}, {"cookie": []}],
        "paths": paths,
        "components": {"schemas": SCHEMAS, "securitySchemes": {
            "token": {"type": "http", "scheme": "bearer", "description": "An access token, made with --new-token."},
            "cookie": {"type": "apiKey", "in": "cookie", "name": "helpful_scripts_8765",
                       "description": "What a browser gets by signing in. The number is the port."}}},
    }


# --- Postman ---

def postman_request(path, method, details):
    """Turn one operation into a Postman request."""
    names = [parameter["name"] for parameter in details.get("parameters", ()) if parameter["in"] == "path"]
    parts = [part.replace("{", "{{").replace("}", "}}") for part in path.strip("/").split("/")]
    request = {"method": method.upper(), "header": [], "description": details.get("description", ""),
               "url": {"raw": "{{address}}" + BASE + "/" + "/".join(parts), "host": ["{{address}}"],
                       "path": [*BASE.strip("/").split("/"), *parts]}}
    if details.get("security") == []:
        request["auth"] = {"type": "noauth"}
    if "requestBody" in details:
        body = details["requestBody"]["content"]["application/json"]
        example = body.get("example", {"password": "{{password}}"})
        request["header"].append({"key": "Content-Type", "value": "application/json"})
        request["body"] = {"mode": "raw", "raw": json.dumps(example, indent=2),
                           "options": {"raw": {"language": "json"}}}
    item = {"name": details["summary"], "request": request, "response": []}
    if "201" in details["responses"]:
        # So that the requests about runs are about the one that was just started.
        item["event"] = [{"listen": "test", "script": {"type": "text/javascript", "exec": [
            "if (pm.response.code === 201) pm.collectionVariables.set(\"run\", pm.response.json().id);"]}}]
    assert set(names) <= {"run", "script", "number"}, "add the new name to the variables below"
    return item


def postman(document):
    """Return the same API as a Postman collection."""
    folders = {tag["name"]: {"name": tag["name"].capitalize(), "description": tag["description"], "item": []}
               for tag in document["tags"]}
    for path, methods in document["paths"].items():
        for method, details in methods.items():
            folders[details["tags"][0]]["item"].append(postman_request(path, method, details))
    for folder in folders.values():  # what removes something comes last, so that a whole folder can be run in order
        folder["item"].sort(key=lambda item: item["request"]["method"] == "DELETE")
    return {
        "info": {"name": document["info"]["title"], "description": document["info"]["description"],
                 "version": document["info"]["version"],
                 "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
        "auth": {"type": "bearer", "bearer": [{"key": "token", "value": "{{token}}", "type": "string"}]},
        "variable": [{"key": "address", "value": "http://localhost:8765"}, {"key": "token", "value": ""},
                     {"key": "password", "value": ""}, {"key": "run", "value": ""},
                     {"key": "script", "value": "video_to_gif"}, {"key": "number", "value": "0"}],
        "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": [
            "pm.test(\"The request is allowed\", () => pm.expect(pm.response.code).to.be.below(400));"]}}],
        "item": list(folders.values()),
    }


def files():
    """Return {name: contents} for docs/api/."""
    result = subprocess.run([sys.executable, str(ROOT / "webapp" / "describe.py")], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, check=True)
    document = describe_api(json.loads(result.stdout.decode()))
    return {name: re.sub(r"[ \t]+$", "", json.dumps(data, indent=1, ensure_ascii=False), flags=re.M) + "\n"
            for name, data in (("openapi.json", document), ("postman.json", postman(document)))}


def main():
    parser = argparse.ArgumentParser(description="Write the description of the API to docs/api/.")
    parser.add_argument("--check", action="store_true", help="only fail if the files there are out of date")
    args = parser.parse_args()
    folder = ROOT / "docs" / "api"
    old = 0
    for name, text_now in files().items():
        path = folder / name
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != text_now:
                old += 1
                print(f"docs/api/{name} is out of date. Run python3 webapp/openapi.py")
        else:
            path.write_bytes(text_now.encode())
            print(f"Saved docs/api/{name}")
    if old:
        sys.exit(1)


if __name__ == "__main__":
    main()
