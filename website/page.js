// Everything here is an extra. Without it, all pages can still be read and reached.
{
  const base = document.body.dataset.base;

  // The menu is always open beside the text on wide screens, and behind a button on narrow ones.
  const menu = document.querySelector(".menu");
  const wide = matchMedia("(min-width: 1000px)");
  const fit = () => { menu.open = wide.matches; };
  wide.addEventListener("change", fit);
  fit();
  const here = menu.querySelector("[aria-current]");
  if (wide.matches && here) menu.scrollTop = here.offsetTop - menu.offsetTop - 200;

  // Copy buttons go only on commands and code. Blocks that show output have no highlighted parts.
  for (const block of document.querySelectorAll(".codehilite")) {
    if (!block.querySelector("pre span[class]") || !navigator.clipboard) continue;
    const button = document.createElement("button");
    button.className = "copy";
    button.textContent = "Copy";
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(block.querySelector("code").textContent.trimEnd());
        button.textContent = "Copied";
      } catch {
        button.textContent = "Press Ctrl+C";
        getSelection().selectAllChildren(block.querySelector("code"));
      }
      setTimeout(() => { button.textContent = "Copy"; }, 2000);
    });
    block.classList.add("has-copy");
    block.append(button);
  }

  // On phones, tables turn into lists, which need the column names.
  for (const table of document.querySelectorAll("table")) {
    const names = [...table.querySelectorAll("th")].map((cell) => cell.textContent);
    table.classList.add("stack");
    for (const row of table.tBodies[0].rows) {
      [...row.cells].forEach((cell, column) => {
        if (column > 1 && names[column]) cell.dataset.label = names[column];
      });
    }
  }

  // Search: every word has to be there. Matches in titles and headings count more than those in the text.
  const input = document.getElementById("search");
  const results = document.getElementById("results");
  const simple = (text) => text.toLowerCase().replace(/[_-]/g, " ");
  // Where a word that starts with these letters is, so that "loud" doesn't find "cloud".
  const place = (text, word) => {
    for (let at = text.indexOf(word); at >= 0; at = text.indexOf(word, at + 1)) {
      if (!at || !/[\p{L}\p{N}]/u.test(text[at - 1])) return at;
    }
    return -1;
  };

  const find = (query) => {
    const words = simple(query).split(/\s+/).filter(Boolean);
    const found = [];
    for (const [url, title, heading, text] of PAGES) {
      const [inTitle, inHeading, inText] = [title, heading, text].map(simple);
      let score = 0;
      for (const word of words) {
        const has = (part) => place(part, word) >= 0;
        // The part before the first heading says what the page is about.
        const points = (has(inTitle) ? (heading ? 3 : 9) : 0) + (has(inHeading) ? 6 : 0)
          + (has(inText) ? (heading ? 1 : 4) : 0);
        if (!points) { score = 0; break; }
        score += points;
      }
      if (score && url.startsWith("code/")) score /= 4; // the manual comes first
      if (score) found.push({ score, url, title, heading, text });
    }
    return { words, found: found.sort((a, b) => b.score - a.score).slice(0, 12) };
  };

  // Text goes in as text, never as HTML.
  const excerpt = (text, words) => {
    const line = document.createElement("span");
    const places = words.map((word) => place(simple(text), word)).filter((at) => at >= 0);
    const start = Math.max(0, (places.length ? Math.min(...places) : 0) - 40);
    const part = (start ? "…" : "") + text.slice(start, start + 130) + (text.length > start + 130 ? "…" : "");
    const pattern = words.map((word) => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|");
    part.split(new RegExp(`(${pattern})`, "i")).forEach((piece, index) => {
      if (index % 2) {
        const mark = document.createElement("mark");
        mark.textContent = piece;
        line.append(mark);
      } else line.append(piece);
    });
    return line;
  };

  const show = () => {
    results.replaceChildren();
    results.hidden = !input.value.trim();
    if (results.hidden) return;
    const { words, found } = find(input.value);
    if (!found.length) {
      const none = document.createElement("p");
      none.textContent = "Nothing found. Try a shorter or different word.";
      results.append(none);
    }
    for (const { url, title, heading, text } of found) {
      const link = document.createElement("a");
      link.href = base + url;
      const name = document.createElement("b");
      name.textContent = heading ? `${title}: ${heading}` : title;
      link.append(name, excerpt(text, words));
      link.addEventListener("click", () => { results.hidden = true; });
      results.append(link);
    }
  };

  input.addEventListener("input", show);
  input.addEventListener("focus", show);
  addEventListener("click", (event) => { if (!event.target.closest(".search")) results.hidden = true; });
  addEventListener("keydown", (event) => {
    const links = [...results.querySelectorAll("a")];
    if (event.key === "/" && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) {
      event.preventDefault();
      input.focus();
    } else if (event.key === "Escape") {
      results.hidden = true;
    } else if (!results.hidden && links.length && document.activeElement.closest(".search")) {
      const at = links.indexOf(document.activeElement);
      if (event.key === "Enter" && at < 0) links[0].click();
      if (event.key === "ArrowDown") { event.preventDefault(); links[Math.min(at + 1, links.length - 1)].focus(); }
      if (event.key === "ArrowUp") { event.preventDefault(); (at > 0 ? links[at - 1] : input).focus(); }
    }
  });
}
