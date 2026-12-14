"use strict";
(() => {
  const pages = { profiles: "Assistant profiles" };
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
      projectProfile.setAttribute("aria-label", "Project default");
      panel.append(heading("Project default"), text(project, "raw note"), row(projectProfile,
        button("Apply", () => mutate("assign", { folder: project, name: projectProfile.value }))));
    }
  }
  const actions = () => Object.entries(pages).map(([page, label]) => ({ label, detail: "Library",
    run: () => open(page) }));
  window.freehandStudio = { library, actions, profile, profileChip };
})();
