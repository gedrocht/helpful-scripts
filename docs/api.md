# The API

[The web app](web-app.md) is made of two parts: a page, and an API that does the work. The page has no other way in, so everything that it can do, your own programs can do too: start a script, follow its output, and apply a preview.

## Try it

1. Start the web app and sign in.
2. Open `http://localhost:8765/api/docs`, or press "API" at the bottom of the menu.
3. Pick a script, change the example, and press "Execute".

That page is Swagger UI. [The website has a copy of it](https://gedrocht.github.io/helpful-scripts/api-reference.html) for reading only.

## Get an access token

Programs don't sign in with the password. They send an access token:

```sh
python3 webapp/server.py --new-token laptop
```

The token is shown only this once. The web app doesn't have to be running, or to be restarted.

| Option | What it does |
| --- | --- |
| `--new-token NAME` | Makes a token and shows it |
| `--read-only` | With `--new-token`: the token can look at runs, folders and counters, but not start, stop or apply anything, or open results |
| `--list-tokens` | Shows the names of the tokens |
| `--remove-token NAME` | Makes a token useless, right away |

Treat a token like the password: someone who has it can run every script. It doesn't end by itself, so remove it when you no longer need it. If you start the web app with `--password-file`, add that here too, because the tokens are kept beside that file.

## Run a script

```sh
export TOKEN=hs_...
curl http://localhost:8765/api/v1/scripts/video_to_gif/runs \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"inputs": ["/home/you/Videos/talk.mp4"], "start": "1:30", "end": "1:35", "width": 320}'
```

The answer comes at once, while the script is still working. Its `id` is what you need to ask how it is going:

```sh
curl -H "Authorization: Bearer $TOKEN" http://localhost:8765/api/v1/runs/ID           # until status isn't "running"
curl -N -H "Authorization: Bearer $TOKEN" http://localhost:8765/api/v1/runs/ID/events  # or follow it live
```

When it is over, `results` lists the files that it made. This saves the first one:

```sh
curl -OJ -H "Authorization: Bearer $TOKEN" http://localhost:8765/api/v1/runs/ID/results/0
```

The options have the same names as on the command line, with `_` instead of `-`. After a run in the web app, "The same with the API" shows the request for it.

A script that moves, renames or deletes files only shows a preview. If the finished run has `can_apply`, then `POST /api/v1/runs/ID/apply` makes the changes.

## What there is

| Address, after `/api/v1` | What it does |
| --- | --- |
| `GET /scripts`, `GET /scripts/NAME` | The scripts with their options |
| `POST /scripts/NAME/runs` | Starts a script |
| `GET /runs`, `GET /runs/ID` | The last runs, or one with its output. `?from=100` leaves out the first 100 characters. |
| `GET /runs/ID/events` | The output of a run while it is printed, as server-sent events |
| `GET /runs/ID/results/NUMBER` | Sends a file that the run made. `?download=1` makes a browser save it instead of showing it. |
| `POST /runs/ID/apply` | Makes the changes of a preview |
| `POST /runs/ID/stop` | Stops a script |
| `DELETE /runs/ID` | Removes a finished run from the list. Its results stay. |
| `POST /files` | Lists a folder |
| `GET /info`, `GET /health`, `GET /metrics` | About the web app itself |
| `POST /session`, `DELETE /session` | Signs a browser in and out |
| `GET /openapi.json` | The description of all this |

A request that is refused gets a status from 400 up and a JSON object. `detail` in it says what is wrong, and `request_id` is also in the log.

`v1` in the address changes only if programs that use it would stop working. New things can appear without that, so ignore what you don't know.

## Use it with Postman and others

- **Postman:** import `docs/api/postman.json`. Then fill in the variables `address` and `token` of the collection. Each script has a request with an example. Starting one also fills in `run`, so that the requests about runs are about that one.
- **Anything that reads OpenAPI**, such as Insomnia, Bruno or a code generator: use `docs/api/openapi.json`.

## Watch it

`GET /health` answers `{"status": "ok"}` without a token. Use it to check that the web app is up.

`GET /metrics` has counters for Prometheus: runs by script and result, how long they took, and refused passwords. A read-only token is enough:

```yaml
scrape_configs:
  - job_name: helpful-scripts
    metrics_path: /api/v1/metrics
    authorization: {credentials: hs_...}
    static_configs: [{targets: ["localhost:8765"]}]
```

## When you change it

The options of the scripts are described by themselves. For anything else:

1. Add the address to `ROUTES` in `webapp/server.py`, and the function that it names to `Handler`.
2. Describe it in `describe_api` in `webapp/openapi.py`. A test compares the two.
3. Run `python3 webapp/openapi.py`, which writes the files in `docs/api/`. Do that after changing a script's options too. A test fails if they are out of date.

Swagger UI is a copy in `webapp/static/swagger/`, so nothing comes from the internet. It is version 5.36.0 of `swagger-ui-dist`. To replace it with a newer one, copy the same files from that package, without the lines about source maps.
