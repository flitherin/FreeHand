"use strict";
(() => {
  const pages = { profiles: "Assistant profiles", commands: "Custom commands", knowledge: "Knowledge base" };
  const picked = new Map();
  const open = (page) => openSettings("studio", null, page);
  function profile() {
    const data = view.overview?.profiles;
    const name = picked.get(view.cwd) ?? data?.selected;
    return data?.items.find((item) => item.name === name) || { name: "" };
  }
  function profileChip() {
    const chip = $("assistant-profile");
    chip.hidden = Boolean(view.state);
    const current = profile().name;
    chip.textContent = current || "Profile";
    chip.classList.toggle("raw", Boolean(current));
    chip.title = current || "Assistant profiles";
    chip.onclick = () => {
      const pick = (name) => {
        picked.set(view.cwd, name);
        view.next = null;
        keep("next", null);
        drawModel();
      };
      const choices = (view.overview?.profiles?.items || []).map(({ name }) => {
        const label = el("span", "raw", (name === current ? "✓ " : "") + name);
        return [label, () => pick(name)];
      });
      if (!choices.length) return open("profiles");
      popMenu(chip, [["Global settings", () => pick("")], ...choices, "-",
        ["Assistant profiles", () => open("profiles")]]);
    };
  }
  addEventListener("freehand-session-created", () => picked.delete(view.cwd));

  const templates = {
    Developer: "Implement the requested change, keep the patch focused and verify it with relevant tests.",
    Architect: "Describe design choices, constraints and tradeoffs. Include a migration path when relevant.",
    Reviewer: "Review the proposed changes for correctness and missing tests. Give file references. Do not edit files.",
  };
  async function library(body, state, ui) {
    const { button, field, select, request, post, row, actions, heading, disclosure, text, active } = ui;
    const nav = el("div", "library-nav"), panel = el("div", "library-editor");
    body.replaceChildren(nav, panel);
    const redraw = () => library(body, state, ui);
    for (const [key, title] of Object.entries(pages)) {
      const tab = button(title, () => { state.page = key; return redraw(); }, "quiet-btn");
      tab.setAttribute("aria-pressed", String(state.page === key));
      nav.append(tab);
    }
    if (state.page !== "profiles") return documents(panel, state, ui);
    const data = await request("profiles");
    if (!active(panel)) return;
    const project = view.state ? view.state.project : view.cwd;
    const names = Object.keys(data.items);
    const assigned = data.projects[project] || "";
    const mutate = async (operation, values) => {
      panel.inert = true;
      try {
        await post("profiles", { operation, revision: data.revision, ...values });
        if (operation === "assign") picked.delete(project);
        if (operation === "delete") {
          for (const [folder, name] of picked) if (name === values.name) picked.delete(folder);
        }
        state.selected = operation === "delete" ? "" : values.name;
        delete state.draft;
        await loadOverview();
        if (active(panel)) await redraw();
      } finally { panel.inert = false; }
    };
    const selected = state.selected ?? (assigned || names[0] || "");
    const item = names.includes(selected) ? data.items[selected] : null;
    const record = state.draft || item || {};
    const choices = names.map((name) => [name, name]);
    const picker = select([["", "New profile"], ...choices], selected, (name) => {
      delete state.draft; state.selected = name; guard(redraw)();
    });
    for (const option of picker.options) if (option.value) option.classList.add("raw");
    picker.setAttribute("aria-label", "Assistant profiles");
    const name = field("Profile name", record.name ?? selected);
    const model = field("Model ID", record.model);
    model.input.placeholder = "Default";
    const effort = select([["", "Default"], ...["none", "minimal", "low", "medium", "high", "xhigh", "max"]
      .map((level) => [level, level])], record.reasoning_effort || "");
    const label = el("label", "wb-field");
    label.append(el("span", "", "Reasoning effort"), effort);
    const editor = field("Prompt template", record.template ?? "{default_prompt}", "textarea");
    editor.input.rows = 8;
    const values = () => ({ name: name.input.value.trim(), template: editor.input.value,
      model: model.input.value.trim(), reasoning_effort: effort.value });
    panel.oninput = () => { state.draft = values(); };
    const fill = (entry) => {
      editor.input.value = entry.template;
      model.input.value = entry.model || "";
      effort.value = entry.reasoning_effort || "";
      name.input.value = entry.name || selected;
      state.draft = values();
    };
    const upload = el("input");
    upload.type = "file"; upload.accept = ".md,.txt,.json"; upload.hidden = true;
    upload.onchange = guard(async () => {
      const file = upload.files[0];
      upload.value = "";
      if (!file) return;
      if (file.size > 1024 * 1024) throw new Error("File too large.");
      const source = new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer());
      const entry = /\.json$/i.test(file.name) ? JSON.parse(source)
        : { name: file.name.replace(/\.[^.]+$/, ""), template: source };
      if (typeof entry?.template !== "string") throw new Error("Invalid profile.");
      fill(entry);
    });
    const save = button("Save", async () => {
      const entry = values();
      if (entry.name !== selected && names.includes(entry.name)
          && !await confirmDialog("Replace profile?", entry.name, "Replace")) return;
      await mutate("save", entry);
      toast("Profile saved");
    }, "ink");
    const remove = button("Delete", async () => {
      if (await confirmDialog("Delete profile?", selected, "Delete", { danger: true })) {
        await mutate("delete", { name: selected });
      }
    }, "danger");
    const download = button("Export", () => saveBlob(new Blob([JSON.stringify(values(), null, 2)],
      { type: "application/json" }), "profile.json"));
    panel.append(heading("Assistant profiles", picker), upload,
      row(...Object.entries(templates).map(([name, instruction]) => button(name, () => {
        fill({ name, template: "{default_prompt}\n\n" + instruction });
      }, "quiet-btn"))), name.wrap, row(model.wrap, label), editor.wrap,
      text("Use {default_prompt} once to keep the built-in instructions. Without it, your text replaces them."),
      actions("", ...(item ? [remove] : []), button("Import…", () => upload.click()), download, save));
    if (item?.history?.length) {
      const versions = item.history.map((entry) => {
        const preview = el("pre", "prompt-preview", entry.template);
        return disclosure(new Date(entry.updated * 1000).toLocaleString(), preview,
          button("Load version", () => fill(entry)));
      });
      panel.append(disclosure("Version history", ...versions));
    }
    if (project) {
      const projectProfile = select([["", "Global settings"], ...choices], assigned);
      for (const option of projectProfile.options) if (option.value) option.classList.add("raw");
      projectProfile.setAttribute("aria-label", "Project default");
      panel.append(heading("Project default"), text(project, "raw note"), row(projectProfile,
        button("Apply", () => mutate("assign", { folder: project, name: projectProfile.value }))));
    }
  }
  async function documents(panel, state, ui) {
    const { button, field, request, post, actions, heading, text, active } = ui;
    const kind = state.page, commands = kind === "commands";
    const search = field("Search", "", "search"), results = el("div", "library-results");
    const name = field(commands ? "Command name" : "Document name");
    const editor = field(commands ? "Message template" : "Document", "", "textarea");
    editor.input.rows = 9;
    const upload = el("input");
    upload.type = "file"; upload.accept = ".md,.txt"; upload.hidden = true;
    let version, sequence = 0, opened = 0;
    const load = (title = "", record = {}) => {
      name.input.value = title;
      version = record.version;
      name.input.readOnly = Boolean(version);
      editor.input.value = record.text || "";
      remove.hidden = !version;
      delete state[kind];
    };
    const list = async () => {
      const ticket = ++sequence;
      const data = await request(kind, { q: search.input.value });
      if (!active(panel) || ticket !== sequence) return;
      results.replaceChildren();
      for (const entry of data.items) {
        const item = button("", async () => {
          const ticket = ++opened;
          const record = await request(kind, { name: entry.name });
          if (active(panel) && ticket === opened) load(entry.name, record);
        }, "raw");
        item.append(el("strong", "", (commands ? "/" : "") + entry.name), el("span", "", entry.snippet));
        results.append(item);
      }
      if (!data.items.length) results.append(text("No results"));
    };
    let timer;
    search.input.oninput = () => { clearTimeout(timer); timer = setTimeout(guard(list), 150); };
    const draft = () => ({ name: name.input.value.trim(), text: editor.input.value, version });
    name.input.oninput = editor.input.oninput = () => { state[kind] = draft(); };
    const persist = async (deleting) => {
      const current = draft();
      panel.inert = true;
      try {
        const result = await post(kind, { ...current, delete: deleting });
        if (commands) await loadCommands();
        if (deleting) load(); else load(current.name, result);
        await list();
        toast(deleting ? "Deleted" : "Saved");
      } finally { panel.inert = false; }
    };
    const remove = button("Delete", async () => {
      if (await confirmDialog("Delete document?", name.input.value, "Delete", { danger: true })) await persist(true);
    }, "danger");
    upload.onchange = guard(async () => {
      const file = upload.files[0];
      upload.value = "";
      if (!file) return;
      if (file.size > 524288) throw new Error("File too large.");
      load(file.name.replace(/\.[^.]+$/, ""), { text: new TextDecoder("utf-8", { fatal: true })
        .decode(await file.arrayBuffer()) });
      state[kind] = draft();
    });
    const insert = button("Insert in draft", () => {
      if (!editor.input.value.trim()) return;
      putInInput(editor.input.value);
      keepDraft();
      dialog.close();
    });
    panel.append(heading(pages[kind], button("New", () => { opened++; load(); name.input.focus(); }),
      button("Import…", () => upload.click())), upload, search.wrap, results, name.wrap, editor.wrap,
      text(commands ? "Use $ARGUMENTS for the text after the command. Use lowercase names without the slash."
        : "Search stays local. Insert a document in your draft to share it."),
      actions("", remove, ...(commands ? [] : [insert]), button("Save", () => persist(false), "ink")));
    load(state[kind]?.name, state[kind]);
    await list();
  }

  const editFile = guard(async (sid, path) => {
    const query = new URLSearchParams({ session: sid, path });
    const record = await api("/api/workbench/edit-file?" + query);
    if (sid !== view.session) return;
    const box = el("dialog", "source-editor"), surface = el("div", "source-surface");
    const markup = el("pre"), editor = el("textarea"), status = el("span", "note");
    const close = el("button", "btn", "Close"), save = el("button", "btn ink", "Save");
    const heading = el("header"), title = el("strong", "raw", baseName(path));
    markup.setAttribute("aria-hidden", "true");
    editor.value = record.text;
    editor.spellcheck = false;
    editor.wrap = "off";
    editor.setAttribute("aria-label", "File contents");
    const sync = () => { markup.scrollTop = editor.scrollTop; markup.scrollLeft = editor.scrollLeft; };
    const paint = () => {
      markup.innerHTML = highlight(editor.value + "\n", langOf(path));
      save.disabled = editor.value === record.text;
      status.textContent = save.disabled ? "" : "Unsaved";
      sync();
    };
    const leave = () => {
      if (!editor.readOnly && (editor.value === record.text || confirm(freehandText("Discard unsaved edits?")))) {
        box.close();
      }
    };
    close.onclick = leave;
    box.oncancel = (event) => { event.preventDefault(); leave(); };
    box.onclose = () => box.remove();
    editor.oninput = paint;
    editor.onscroll = sync;
    editor.onkeydown = (event) => {
      if ((event.ctrlKey || event.metaKey) && event.code === "KeyS") { event.preventDefault(); save.click(); }
    };
    save.onclick = async () => {
      editor.readOnly = save.disabled = true;
      try {
        Object.assign(record, await api("/api/workbench/edit-file", { session: sid, path,
          text: editor.value, version: record.version }));
        status.textContent = "Saved";
        const tab = fileTabs.find((item) => item.sid === sid && item.path === path);
        if (tab && tab === activeFile && view.drawer === "files") refreshFile(tab);
        else if (tab) { delete tab.data; tab.requested = false; tab.loading = true; }
      } catch (error) { status.textContent = error.message; save.disabled = false; }
      finally { editor.readOnly = false; }
    };
    heading.append(title, status, close, save);
    surface.append(markup, editor);
    box.append(heading, surface);
    document.body.append(box);
    paint(); box.showModal(); editor.focus();
  });
  const organize = (id, flags) => openDialog((box, done) => {
    const form = el("form", "library-editor"), folder = el("input"), tags = el("input");
    const field = (label, control) => {
      const node = el("label", "wb-field");
      node.append(el("span", "", label), control);
      return node;
    };
    folder.maxLength = 60;
    folder.value = flags.folder || "";
    tags.value = (flags.tags || []).join(", ");
    form.append(el("h2", "", "Folder and tags"), field("Folder", folder), field("Tags separated by commas", tags),
      el("button", "btn ink", "Save"));
    form.onsubmit = (event) => {
      event.preventDefault();
      guard(async () => {
        const data = await api("/api/sessions/" + id + "/organize", { folder: folder.value,
          tags: tags.value.split(",").map((value) => value.trim().replace(/^#/, "")).filter(Boolean) });
        if (id === view.session) setState(data.state);
        await loadOverview();
        done(null);
      })();
    };
    box.append(form);
  });

  const warned = new Set();
  function meter() {
    const chip = $("context-meter"), current = view.state;
    const limit = Number(recall("freehand.alertUSD", 0));
    const exceeded = limit > 0 && current?.cost_usd >= limit;
    chip.hidden = !current || (!current.context_window && !exceeded);
    if (chip.hidden) return;
    const share = Math.min(100, Math.round(100 * (current.context_share || 0)));
    chip.replaceChildren(el("span", "", exceeded ? "$!" : share + "%"));
    chip.style.setProperty("--used", share + "%");
    chip.classList.toggle("warning", exceeded || share >= 85);
    chip.title = [current.context_window ? current.context_tokens + " / " + current.context_window : "",
      current.cost].filter(Boolean).join(" · ");
    chip.setAttribute("aria-label", "Context window");
    chip.onclick = () => openSettings(exceeded ? "usage" : "context");
    const key = view.session + "/" + limit;
    if (exceeded && !warned.has(key)) {
      warned.add(key);
      toast("Conversation budget reached", ["Usage", () => openSettings("usage")]);
    }
  }
  addEventListener("freehand-state", meter);

  const compare = () => openDialog((box, done) => {
    const scope = view.overview?.models_scope;
    const models = [el("input"), el("input")], list = el("datalist"), question = el("textarea");
    const connection = view.overview?.connection || "current";
    const available = new Set([...modelList("favorites", connection),
      ...(pickerConnection() === connection ? view.models || [] : [])]);
    list.id = "compare-list";
    for (const model of available) list.append(new Option(model, model));
    const first = view.overview?.model || "";
    models[0].value = first;
    models[1].value = [...available].find((name) => name !== first) || "";
    for (const [index, model] of models.entries()) {
      model.setAttribute("list", list.id);
      model.setAttribute("aria-label", "Model " + (index + 1));
      model.required = true;
    }
    const form = el("form", "library-editor"), fields = el("div", "comparison-grid");
    const output = el("div", "comparison-grid"), buttons = el("div", "row");
    fields.append(...models);
    question.required = true;
    question.placeholder = "Ask both models";
    question.maxLength = 32000;
    const send = el("button", "btn ink", "Compare"), close = el("button", "btn", "Close");
    close.type = "button";
    close.onclick = () => done(null);
    buttons.append(close, send);
    const service = view.overview?.connection_names?.[connection] || view.overview?.service || connection;
    form.append(el("h2", "", "Compare models"), el("strong", "raw", service),
      el("p", "lede", "Two separate requests on the default connection may incur charges. Only your question is sent."),
      list, fields, question, buttons, output);
    form.onsubmit = async (event) => {
      event.preventDefault();
      if (send.disabled) return;
      send.disabled = true;
      output.replaceChildren(el("p", "lede", "Asking…"));
      const names = models.map((model) => model.value.trim());
      try {
        const result = await api("/api/workbench/compare", { scope, models: names, question: question.value });
        output.replaceChildren();
        for (const [index, item] of result.answers.entries()) {
          const column = el("article");
          const cost = item.cost == null ? "—" : "$" + item.cost.toFixed(5);
          column.append(el("strong", "raw", names[index]),
            el("div", "note", item.tokens == null ? "" : item.tokens + " · " + cost),
            item.text ? el("pre", "raw", item.text) : el("p", "wb-error", "No answer received"));
          output.append(column);
        }
      } catch (error) { output.replaceChildren(el("p", "wb-error", error.message)); }
      finally { send.disabled = false; }
    };
    box.append(form);
  }, "comparison");
  const actions = () => [{ label: "Compare models", detail: "Models", run: compare },
    ...Object.entries(pages).map(([page, label]) => ({ label, detail: "Library", run: () => open(page) }))];
  window.freehandStudio = { library, actions, profile, profileChip, editFile, organize, meter, compare };
})();
