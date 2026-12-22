// The whole page is drawn here. Text from the server is only ever added as text, never as HTML.
"use strict";

const app = document.getElementById("app");
const chooser = document.getElementById("chooser");
const CATEGORIES = {files: "Files", video: "Video", audio: "Audio", images: "Images", data: "Data", system: "System"};
const PATHS = ["file", "folder", "new_folder", "any", "save"];
const NAMES = {
  inputs: "Files", input: "File", paths: "Videos or folders", output: "Save as", overwrite: "Replace an earlier result",
  min_size: "Smallest size in bytes", find: "Find", replace: "Replace with", regex: "Regular expression",
  target_mb: "Fit under this many MB", max_mb: "Fit under this many MB", fps: "Frames per second", by: "Sort by",
  top: "How many to show", low_cut: "Low cut in Hz", max_size: "Longest side in pixels", size: "Size",
  every: "Length of each part", parts: "Number of parts", hum: "Mains hum in Hz", all: "List the good ones too",
  latest: "Newest to keep", daily: "Days", weekly: "Weeks", monthly: "Months", loudness: "Loudness in LUFS",
  pause: "Longest pause in seconds", threshold: "Quiet below, in dB", disk: "Disk limit in percent",
  memory: "Memory limit in percent", load: "Load limit per core", service: "Services that must run",
  first: "First folder", second: "Folder to compare it with", to: "Type of the result", unique: "One row for each",
  colors: "Number of colors", dither: "How to imitate missing colors", try_at: "Only one picture, from this time",
  language: "Language in three letters", opacity: "Opacity in percent", box: "Box behind the letters", turn: "Turn",
  darkness: "How bright the bars may be", volume: "Volume of the new sound in percent", remove: "Parts to leave out",
  tall: "Taller than wide", sound: "New sound", keep: "Keep the old sound too", bounce: "Forward and then backward",
  mirror: "Swap left and right", flip: "Swap top and bottom", auto: "Use the full range from dark to bright",
  columns: "Pictures in each row", gap: "Space between, in pixels", seconds: "Seconds for each picture",
  crossfade: "Blend into the next one, in seconds", together: "All at the same time",
  fade_in: "Fade in, in seconds", fade_out: "Fade out, in seconds",
  sort: "Sort by", column: "Columns to keep", excel: "Mark it for Excel",
};
const CHOICES = {mp3: "MP3", m4a: "M4A", flac: "FLAC", wav: "WAV", jpg: "JPEG", png: "PNG", webp: "WebP",
  csv: "CSV", tsv: "TSV", json: "JSON", jsonl: "JSON Lines", md: "Markdown",
  mp4: "MP4", mkv: "MKV", webm: "WebM", mov: "MOV", avi: "AVI", ts: "TS", "4k": "4K", "8k": "8K",
  h264: "H.264", h265: "H.265", vp9: "VP9", av1: "AV1", prores: "ProRes", dnxhr: "DNxHR", mpeg4: "MPEG-4", ffv1: "FFV1",
  vhs: "VHS", veryfast: "Very fast", veryslow: "Very slow"};
const STATES = {running: "Running", done: "Finished", failed: "Finished with a problem", stopped: "Stopped"};
const OLD_PREVIEW = "You changed the options after this preview. Preview again to apply them.";
const API = "/api/v1";
let state = null; // the scripts, and what the API says about itself
let live = null; // the connection that brings the output of the run that is being shown
let shown = 0; // counts pages, so that a late answer doesn't draw over a newer page

// --- Helpers ---

function el(tag, options = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(options)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && key !== "list") node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter((child) => child !== null && child !== undefined));
  return node;
}

const title = (id) => id[0].toUpperCase() + id.slice(1).replaceAll("_", " ").replace(/\bgif\b/, "GIF");
const label = (option) => NAMES[option.name] || title(option.name);
const sentence = (text) => text && text[0].toUpperCase() + text.slice(1) + (/[.!?)]$/.test(text) ? "" : ".");
// The scripts describe themselves for the command line. These parts mean nothing here.
const plain = (text) => text.replace(/Shows a preview unless --apply is given\./, "Shows a preview first.")
  .replace(/\b([a-z_]+)\.py\b/g, (_, id) => title(id)).replace(/; can be repeated$/, "")
  .replace(/--([a-z][a-z-]*)/g, (_, name) => `“${label({name: name.replaceAll("-", "_")})}”`).replace("h265", "H.265")
  .replace(/^default: \S+$/, "").replace(/ \(default: [^()\s]+\)$/, "").replace(/\(default: [^()\s,]+, /, "(");
const scriptById = (id) => state.scripts.find((script) => script.id === id);

function duration(seconds) {
  const whole = Math.floor(seconds);
  if (whole < 60) return `${whole} s`;
  if (whole < 3600) return `${Math.floor(whole / 60)} min ${whole % 60} s`;
  return `${Math.floor(whole / 3600)} h ${Math.floor(whole / 60) % 60} min`;
}

function bytes(size) {
  for (const unit of ["bytes", "KB", "MB", "GB"]) {
    if (size < 1000) return `${unit === "bytes" ? size : size.toFixed(1)} ${unit}`;
    size /= 1000;
  }
  return `${size.toFixed(1)} TB`;
}

// Asks the API for something. With data it is a POST, unless method says otherwise.
async function call(path, data, method = data ? "POST" : "GET") {
  const options = data ? {method, headers: {"Content-Type": "application/json"}, body: JSON.stringify(data)} : {method};
  let response, answer;
  try {
    response = await fetch(API + path, options);
    answer = response.status === 204 ? null : await response.json();
  } catch {
    throw new Error("The web app doesn't answer. Is it still running?");
  }
  if (response.status === 401) {
    live?.close();
    chooser.close();
    showDoor();
  }
  if (!response.ok) throw new Error(answer.detail);
  return answer;
}

// --- Signing in ---

function showDoor() {
  state = null;
  shown++;
  const password = el("input", {type: "password", autocomplete: "current-password", required: true});
  const problem = el("p", {className: "error", role: "alert"});
  const button = el("button", {className: "main"}, "Sign in");
  const form = el("form", {onsubmit: async (event) => {
    event.preventDefault();
    button.disabled = true;
    problem.textContent = "";
    try {
      await call("/session", {password: password.value});
      await start();
    } catch (error) {
      problem.textContent = error.message;
      password.select();
    }
    button.disabled = false;
  }}, el("h1", {}, "Helpful scripts"), el("label", {}, "Password", password), problem, button);
  app.replaceChildren(el("div", {className: "door"}, form));
  document.title = "Helpful scripts";
  password.focus();
}

// --- The frame around every page ---

function frame(...content) {
  const here = location.hash || "#/";
  const items = [];
  const link = (href, text) => {
    const item = el("a", {className: "item", href}, text);
    if (here === href) item.setAttribute("aria-current", "page");
    return item;
  };
  const groups = grouped().map(([name, scripts]) => {
    const links = scripts.map((script) => {
      const item = link(`#/${script.id}`, title(script.id));
      items.push([item, `${script.id.replaceAll("_", " ")} ${script.summary}`.toLowerCase()]);
      return item;
    });
    return el("section", {}, el("h2", {}, name), links);
  });
  const find = el("input", {type: "search", placeholder: "Find a script", "aria-label": "Find a script", oninput: () => {
    const words = find.value.toLowerCase().split(/\s+/);
    for (const [item, text] of items) item.hidden = !words.every((word) => text.includes(word));
    for (const group of groups) group.hidden = !group.querySelector("a:not([hidden])");
  }});
  const menu = el("button", {className: "menu", "aria-expanded": "false", onclick: () => {
    menu.setAttribute("aria-expanded", String(side.classList.toggle("open")));
  }}, "Menu");
  const side = el("nav", {className: "side", "aria-label": "Scripts"},
    el("div", {className: "top"}, el("a", {className: "name", href: "#/"}, "Helpful scripts"), menu),
    el("div", {className: "rest"}, el("div", {className: "find"}, find), groups,
      el("div", {className: "foot"}, link("#/runs", "Recent runs"),
        el("button", {className: "plain", onclick: async () => {
          await call("/session", null, "DELETE").catch(() => {});
          showDoor();
        }}, "Sign out"),
        el("p", {className: "soft"}, `Version ${state.version}. `, el("a", {href: "/api/docs"}, "API")))));
  const place = app.querySelector(".side")?.scrollTop || 0;
  app.replaceChildren(el("div", {className: "shell"}, side, el("main", {}, ...content)));
  side.scrollTop = place;
}

function grouped() {
  const known = Object.keys(CATEGORIES);
  const names = [...new Set([...known, ...state.scripts.map((script) => script.category)])];
  return names.map((name) => [CATEGORIES[name] || title(name), state.scripts.filter((s) => s.category === name)])
    .filter(([, scripts]) => scripts.length);
}

function showStart() {
  document.title = "Helpful scripts";
  frame(el("header", {}, el("h1", {}, "Choose a script"),
    el("p", {className: "soft"}, `They run on ${state.computer} and use the files there.`)),
  grouped().map(([name, scripts]) => el("section", {className: "group"}, el("h2", {}, name),
    el("ul", {}, scripts.map((script) => el("li", {}, el("a", {href: `#/${script.id}`},
      el("strong", {}, title(script.id)), el("span", {}, plain(script.summary)))))))));
}

// --- The form of a script ---

// Each field returns {node, get, set, clear}. get gives what the server expects, or undefined if it is empty.
function makeField(option) {
  const id = `field-${option.name}`;
  const words = plain(option.help);
  const help = words && el("span", {className: "help", id: `${id}-help`}, sentence(words));
  const wrap = (...inner) => el("div", {className: "field"}, el("label", {htmlFor: id}, label(option)), ...inner, help || null);
  const about = help ? {"aria-describedby": `${id}-help`} : {};

  if (option.kind === "flag") {
    const box = el("input", {type: "checkbox", id, ...about});
    return {node: el("label", {className: "check"}, box, el("span", {}, label(option)), help || null), box,
      get: () => box.checked || undefined, set: (value) => { box.checked = Boolean(value); },
      clear: () => { box.checked = false; }};
  }
  if (option.kind === "choice") {
    // A choice that has to be made starts with the first one, and is always sent.
    const normal = option.default !== null ? String(option.default) : option.required ? option.choices[0] : "";
    const box = el("select", {id, ...about}, normal ? null : el("option", {value: ""}, "No change"),
      option.choices.map((choice) => el("option", {value: choice},
        (CHOICES[choice] || title(choice)) + (option.meanings[choice] ? `: ${option.meanings[choice]}` : ""))));
    if (option.name === "hum" && !normal) box.options[0].textContent = "Leave it";
    box.value = normal;
    return {node: wrap(box), box, get: () => (box.value === normal && !option.required ? undefined : box.value),
      set: (value) => { box.value = value; }, clear: () => { box.value = normal; }};
  }
  if (option.many) return fileList(option, id, help);

  const box = el("input", {id, type: "text", autocomplete: "off", spellcheck: false, ...about});
  if (option.kind === "number") box.inputMode = "decimal";
  if (option.default !== null && option.default !== 0) box.placeholder = String(option.default);
  else if (option.kind === "time") box.placeholder = "0:00";
  if (option.name === "speed") box.placeholder = "2";
  // Only an empty "replace" means something. Every other required field has to be filled in.
  box.required = option.required && option.name !== "replace";
  const field = {box, set: (value) => { box.value = [value].flat().join(", "); }, clear: () => { box.value = ""; }};
  if (PATHS.includes(option.kind)) {
    box.placeholder = option.kind === "save" ? "Beside the original" : "";
    field.node = wrap(el("div", {className: "row"}, box, el("button", {type: "button", onclick: async () => {
      const chosen = await choose(option, box.value);
      if (!chosen) return; // cancelled, so nothing has changed
      box.value = chosen[0];
      box.dispatchEvent(new Event("input", {bubbles: true}));
    }}, option.kind === "file" ? "Choose file" : "Choose folder")));
  } else {
    field.node = wrap(box);
  }
  field.get = () => {
    // Anything that isn't a number goes to the script as it is, because its own message explains the mistake.
    if (option.kind === "number" && /^\s*-?\d+(\.\d+)?\s*$/.test(box.value)) return Number(box.value);
    if (option.repeat) { // only at commas, because names of columns have spaces
      const parts = box.value.split(",").map((part) => part.trim()).filter(Boolean);
      return parts.length ? parts : undefined;
    }
    return box.value || (option.kind === "text" && !option.flag ? "" : undefined);
  };
  if (option.repeat) box.placeholder = "With a comma between them";
  return field;
}

function fileList(option, id, help) {
  let files = [];
  const list = el("ul", {className: "files"});
  const button = el("button", {type: "button", id, onclick: async () => {
    const chosen = await choose(option, files.at(-1));
    if (chosen) files = [...new Set([...files, ...chosen])];
    draw();
  }});
  const draw = () => {
    list.replaceChildren(...files.map((path, index) => el("li", {},
      el("span", {title: path}, path.split(/[\\/]/).at(-1) || path),
      index ? el("button", {type: "button", className: "plain", "aria-label": `Move ${path} up`, onclick: () => {
        [files[index - 1], files[index]] = [files[index], files[index - 1]];
        draw();
      }}, "Up") : null,
      el("button", {type: "button", className: "plain", "aria-label": `Remove ${path}`, onclick: () => {
        files.splice(index, 1);
        draw();
      }}, "Remove"))));
    button.textContent = files.length ? "Add more" : option.kind === "any" ? "Choose files or folders" : "Choose files";
  };
  draw();
  return {
    node: el("div", {className: "field"}, el("span", {className: "label"}, label(option)), list, el("div", {}, button), help || null),
    box: button, get: () => (files.length ? [...files] : undefined),
    set: (value) => { files = [...value]; draw(); }, clear: () => { files = []; draw(); },
  };
}

function showScript(script, values = {}, job = null) {
  document.title = `${title(script.id)} · Helpful scripts`;
  const previews = script.options.some((option) => option.name === "apply");
  const fields = new Map();
  for (const option of script.options) {
    if (option.name !== "apply") fields.set(option.name, makeField(option));
  }
  for (const [name, value] of Object.entries(values)) fields.get(name)?.set(value);

  const parts = [];
  const small = [];
  const checks = [];
  const groups = new Map();
  for (const option of script.options) {
    if (option.name === "apply") continue;
    const field = fields.get(option.name);
    if (option.group !== null) {
      if (!groups.has(option.group)) groups.set(option.group, []);
      groups.get(option.group).push([option, field]);
    } else if (option.kind === "flag") checks.push(field.node);
    else if (option.many || PATHS.includes(option.kind) || option.required) parts.push(field.node);
    else small.push(field.node);
  }
  for (const members of groups.values()) {
    // The script accepts only one of these, so filling in one empties the others.
    for (const [, field] of members) {
      field.node.addEventListener("input", () => {
        if (field.get() === undefined) return;
        for (const [, other] of members) if (other !== field) other.clear();
      });
    }
    parts.push(el("fieldset", {className: "either"},
      el("legend", {}, members[0][0].group_required ? "Choose one of these" : "Use one of these"),
      members.map(([, field]) => field.node)));
  }
  if (small.length) parts.push(el("div", {className: "pair"}, small));
  parts.push(...checks);

  const problem = el("p", {className: "error", role: "alert"});
  const button = el("button", {className: "main"}, previews ? "Preview" : "Run");
  const output = el("section", {className: "run", "aria-label": "Output"});
  const work = el("div", {className: "work"});
  const watch = (run) => {
    work.classList.add("two");
    if (!output.isConnected) work.append(output);
    showRun(output, run, watch);
  };
  // A preview shows what the old values do, so it must not be applied after they are changed. That can also happen
  // while it is still running, so showRun looks at this too.
  const changed = () => {
    output.dataset.old = "yes";
    output.querySelector(".apply")?.replaceWith(el("p", {className: "soft"}, OLD_PREVIEW));
  };
  const form = el("form", {className: "options", onsubmit: async (event) => {
    event.preventDefault();
    problem.textContent = "";
    const page = shown;
    const filled = {};
    for (const [name, field] of fields) {
      const value = field.get();
      if (value !== undefined) filled[name] = value;
    }
    button.disabled = true;
    const old = output.dataset.old;
    delete output.dataset.old;
    try {
      const run = await call(`/scripts/${script.id}/runs`, filled);
      if (page === shown) {
        watch(run);
        output.scrollIntoView({block: "nearest"});
      }
    } catch (error) {
      if (old) output.dataset.old = old; // the output is still that of the earlier run
      problem.textContent = error.message;
    }
    button.disabled = false;
  }}, parts, problem, el("div", {className: "go"}, button,
    previews ? el("span", {className: "soft"}, "Nothing changes until you apply the preview.") : null));
  form.addEventListener("input", changed);
  form.addEventListener("click", (event) => {
    if (event.target.closest(".files")) changed();
  });
  work.append(form);
  frame(el("header", {}, el("h1", {}, title(script.id)), el("p", {className: "soft"}, plain(script.summary)),
    script.note ? el("p", {className: "soft"}, plain(script.note)) : null), work);
  if (job) watch(job);
}

// --- The output of a run ---

const MOST_SHOWN = 12; // results of one run that are shown right away, and not only listed

// What a run has made: pictures, videos and sound right here, and a link to save each file.
function showResults(run) {
  const items = run.results.map((file, index) => {
    const address = `${API}/runs/${run.id}/results/${file.number}`;
    const kind = index < MOST_SHOWN ? (file.type || "").split("/")[0] : "";
    // If this browser can't show it after all, such as a video in H.265 or ProRes, the link is still there.
    const failed = (event) => event.target.replaceWith(el("p", {className: "soft"}, "This browser can't show this file, or it is no longer there."));
    const view = kind === "image" ? el("a", {href: address, target: "_blank", rel: "noopener"},
      el("img", {src: address, alt: file.name, loading: "lazy", onerror: failed}))
      : kind === "video" ? el("video", {src: address, controls: true, preload: "metadata", "aria-label": file.name, onerror: failed})
      : kind === "audio" ? el("audio", {src: address, controls: true, preload: "metadata", "aria-label": file.name, onerror: failed})
      : null;
    return el("li", {}, view, el("div", {className: "about"}, el("span", {className: "title", title: file.path}, file.name),
      el("span", {className: "soft"}, bytes(file.size)),
      el("a", {href: `${address}?download=1`, download: file.name, "aria-label": `Save ${file.name}`}, "Save")));
  });
  return items.length ? el("section", {className: "results", "aria-label": "Results"},
    el("h2", {}, items.length === 1 ? "Result" : `${items.length} results`), el("ul", {}, items)) : null;
}

function showRun(box, job, watch) {
  live?.close();
  const page = shown;
  const text = el("pre", {className: "output", tabIndex: 0}, job.output);
  const dot = el("span", {className: "dot"});
  const words = el("strong", {role: "status"});
  const time = el("span", {className: "soft"});
  const problem = el("p", {className: "error", role: "alert"});
  const stop = el("button", {onclick: async () => {
    stop.disabled = true;
    stop.textContent = "Stopping";
    await call(`/runs/${job.id}/stop`, {}).catch((error) => {
      problem.textContent = error.message;
      stop.disabled = false;
      stop.textContent = "Stop";
    });
  }}, "Stop");
  const next = el("div");
  const made = el("div");
  let over = false;

  const draw = (now) => {
    dot.className = `dot ${now.status}`;
    if (words.textContent !== STATES[now.status]) words.textContent = STATES[now.status];
    time.textContent = duration(now.seconds);
    stop.hidden = now.status !== "running";
    if (now.status !== "running" && !text.textContent) text.textContent = "The script printed nothing.";
    if (now.status !== "running" && !made.hasChildNodes()) made.append(showResults({...now, id: job.id}) || "");
    if (now.can_apply && box.dataset.old) next.replaceChildren(el("p", {className: "soft"}, OLD_PREVIEW));
    else if (now.can_apply) {
      const button = el("button", {className: "main", onclick: async () => {
        button.disabled = true;
        try {
          const run = await call(`/runs/${job.id}/apply`, {});
          if (page === shown) watch(run);
        } catch (error) {
          problem.textContent = error.message;
          button.disabled = false; // such as when too many scripts are running just now
        }
      }}, "Apply these changes");
      next.replaceChildren(el("div", {className: "apply"},
        el("p", {}, "This was a preview. Applying it changes the real files, and there is no undo."), el("div", {}, button)));
    }
  };
  const follow = () => {
    live?.close();
    if (page !== shown || !text.isConnected || document.hidden || over) return;
    const events = new EventSource(`${API}/runs/${job.id}/events?from=${job.length}`);
    live = events;
    const listen = (kind, action) => events.addEventListener(kind, (event) => {
      if (page !== shown || !text.isConnected) {
        events.close();
        return;
      }
      problem.textContent = "";
      action(JSON.parse(event.data));
    });
    listen("output", (now) => {
      const atEnd = text.scrollHeight - text.scrollTop - text.clientHeight < 40;
      text.append(now.output);
      job.length = now.length;
      if (atEnd) text.scrollTop = text.scrollHeight;
    });
    listen("status", draw);
    listen("end", (now) => {
      over = true;
      events.close();
      draw(now);
    });
    // The browser connects again by itself, and goes on where it was. It gives up only if the server refuses.
    const current = () => page === shown && text.isConnected && live === events;
    events.onerror = async () => {
      if (!current()) {
        events.close();
        return;
      }
      if (events.readyState !== EventSource.CLOSED) {
        problem.textContent = "The connection was lost. Trying again.";
        return;
      }
      try {
        const now = await call(`/runs/${job.id}`); // which says why, or shows the way in
        if (!current()) return;
        text.textContent = now.output;
        Object.assign(job, now);
        over = now.status !== "running";
        draw(now);
        if (!over) setTimeout(() => current() && follow(), 4000);
      } catch (error) {
        if (!current()) return;
        problem.textContent = error.message;
        setTimeout(() => current() && events.onerror(), 4000);
      }
    };
  };
  box.replaceChildren(el("div", {className: "state"}, dot, words, time, stop), problem, text, made, next,
    el("details", {}, el("summary", {}, "The same as a command"), el("pre", {}, job.command)),
    // Unlike el, this would write out a null.
    ...job.applies ? [] : [el("details", {}, el("summary", {}, "The same with the API"), el("pre", {}, asRequest(job)))]);
  draw(job);
  if (job.status !== "running") return;
  follow();
  // A browser opens only 6 connections to one address, for all tabs together. Tabs that nobody sees must not keep them.
  const look = () => {
    if (page !== shown || !text.isConnected) document.removeEventListener("visibilitychange", look);
    else follow(); // which only closes the connection if the tab is hidden now
  };
  document.addEventListener("visibilitychange", look);
}

// How to start this from a terminal, for people who want to write a program that does it.
function asRequest(job) {
  const body = JSON.stringify(job.options).replaceAll("'", "'\\''");
  return `curl ${location.origin}${API}/scripts/${job.script}/runs \\\n  -H "Authorization: Bearer $TOKEN" \\\n`
    + `  -H "Content-Type: application/json" \\\n  -d '${body}'`;
}

async function showRuns() {
  document.title = "Recent runs · Helpful scripts";
  const page = shown;
  const {runs: jobs} = await call("/runs");
  if (page !== shown) return;
  const rows = jobs.map((job) => el("tr", {},
    el("td", {}, el("a", {href: `#/runs/${job.id}`}, title(job.script)),
      scriptById(job.script).options.some((option) => option.name === "apply") ? job.applies ? ", applied" : ", preview" : null),
    el("td", {}, el("span", {className: "state"}, el("span", {className: `dot ${job.status}`}), STATES[job.status])),
    el("td", {className: "soft"}, new Date(job.started).toLocaleTimeString([], {hour: "numeric", minute: "2-digit"})),
    el("td", {className: "soft"}, duration(job.seconds))));
  frame(el("header", {}, el("h1", {}, "Recent runs"),
    el("p", {className: "soft"}, jobs.length ? "They are forgotten when the web app restarts." : "Nothing has run yet. Choose a script to start.")),
  jobs.length ? el("table", {}, el("thead", {}, el("tr", {}, ["Script", "Result", "Started", "Took"].map((name) => el("th", {}, name)))),
    el("tbody", {}, rows)) : null);
}

// --- Choosing files and folders ---

// Resolves to a list of paths, or to null if it is cancelled.
function choose(option, near) {
  const files = option.kind === "file" || option.kind === "any";
  const picked = new Set();
  let place = null;
  let entries = [];
  let cut = false; // the folder has more than the server lists, so the server has to filter
  let wait = 0;
  return new Promise((resolve) => {
    const name = el("h2", {id: "chooser-title"}, !files ? "Choose a folder" : option.many ? "Choose files" : "Choose a file");
    const where = el("p", {className: "where"});
    const problem = el("p", {className: "error", role: "alert"});
    const filter = el("input", {type: "search", placeholder: "Filter, such as .mp4", "aria-label": "Filter", oninput: () => {
      draw();
      clearTimeout(wait);
      if (cut) wait = setTimeout(search, 250);
    }});
    const list = el("ul", {className: "list"});
    const all = el("button", {type: "button", onclick: () => {
      const paths = visible().filter((entry) => !entry.folder).map((entry) => entry.path);
      const every = paths.every((path) => picked.has(path));
      for (const path of paths) every ? picked.delete(path) : picked.add(path);
      draw();
    }});
    const done = el("button", {type: "button", className: "main", onclick: () => finish(files && picked.size ? [...picked] : [place])});
    const finish = (result) => {
      chooser.onclose = null;
      chooser.close();
      resolve(result);
    };
    chooser.onclose = () => resolve(null); // also for the Esc key

    const visible = () => entries.filter((entry) => entry.name.toLowerCase().includes(filter.value.trim().toLowerCase()));
    const draw = () => {
      const some = visible();
      list.replaceChildren(...some.map((entry) => {
        const text = el("span", {className: "title"}, entry.name);
        if (entry.folder) return el("li", {}, el("button", {type: "button", className: "folder", onclick: () => open(entry.path)}, text));
        const size = el("span", {className: "size"}, bytes(entry.size));
        if (!files) return el("li", {}, el("div", {className: "soft"}, text, size));
        if (!option.many) return el("li", {}, el("button", {type: "button", onclick: () => finish([entry.path])}, text, size));
        const box = el("input", {type: "checkbox", checked: picked.has(entry.path), onchange: () => {
          box.checked ? picked.add(entry.path) : picked.delete(entry.path);
          buttons();
        }});
        return el("li", {}, el("label", {}, box, text, size));
      }));
      if (!some.length) list.append(el("li", {}, el("div", {className: "soft"}, entries.length ? "Nothing matches the filter." : "This folder is empty.")));
      buttons();
    };
    const buttons = () => {
      const paths = visible().filter((entry) => !entry.folder).map((entry) => entry.path);
      all.hidden = !files || !option.many || !paths.length;
      all.textContent = paths.every((path) => picked.has(path)) ? "Select none" : `Select all ${paths.length}`;
      const usePlace = !files || (option.kind === "any" && !picked.size);
      done.hidden = files && !option.many;
      done.disabled = usePlace ? !place : !picked.size;
      done.textContent = usePlace ? "Use this folder" : !picked.size ? "Add files" : picked.size === 1 ? "Add 1 file" : `Add ${picked.size} files`;
    };
    const count = (answer) => {
      problem.textContent = answer.cut ? `Only the first ${answer.entries.length} are shown. Use the filter to find others.` : "";
    };
    const search = async () => {
      const [path, words] = [place, filter.value];
      try {
        const answer = await call("/files", {path, filter: words});
        if (path !== place || words !== filter.value) return; // a newer search or folder is on its way
        entries = answer.entries;
        count(answer);
        draw();
      } catch (error) {
        problem.textContent = error.message;
      }
    };
    const open = async (path) => {
      try {
        const answer = await call("/files", {path});
        clearTimeout(wait);
        place = answer.path;
        entries = answer.entries;
        cut = answer.cut;
        filter.value = "";
        where.textContent = place || "Folders that the scripts may use";
        count(answer);
        up.disabled = answer.parent === null;
        up.onclick = () => open(answer.parent);
        draw();
        list.scrollTop = 0;
        return true;
      } catch (error) {
        problem.textContent = error.message;
        return false;
      }
    };
    const up = el("button", {type: "button"}, "Up");
    chooser.replaceChildren(
      el("div", {className: "head"}, name, where, el("div", {className: "row"}, up, filter), problem),
      list,
      el("div", {className: "tail"}, el("div", {className: "go"}, done, all,
        el("button", {type: "button", className: "plain", onclick: () => finish(null)}, "Cancel"))));
    chooser.showModal();
    // Begin where the last choice was: that folder itself, or the one that a file is in.
    const start = near || remembered;
    const parent = start && start.replace(/[\\/][^\\/]*$/, "");
    (async () => {
      if (!(start && !(files && near) && await open(start)) && !(parent && await open(parent))) await open("");
    })();
  }).then((result) => {
    if (result) remembered = files && picked.size ? place : result[0];
    return result;
  });
}
let remembered = "";

// --- Which page to show ---

async function show() {
  if (!state) return;
  live?.close();
  shown++;
  const page = shown;
  if (chooser.open) chooser.close();
  const [name, id] = location.hash.replace(/^#\/?/, "").split("/");
  try {
    if (name === "runs" && id) {
      const job = await call(`/runs/${id}`);
      if (page === shown) showScript(scriptById(job.script), job.options, job);
    } else if (name === "runs") await showRuns();
    else if (scriptById(name)) showScript(scriptById(name));
    else showStart();
  } catch (error) {
    if (page === shown && state) frame(el("header", {}, el("h1", {}, "That didn't work"), el("p", {}, error.message)));
  }
  window.scrollTo(0, 0);
}

async function start() {
  const [info, {scripts}] = await Promise.all([call("/info"), call("/scripts")]);
  state = {...info, scripts};
  await show();
}

addEventListener("hashchange", show);
start().catch((error) => {
  if (!app.childElementCount) app.append(el("div", {className: "door"}, el("p", {className: "error"}, error.message)));
});
