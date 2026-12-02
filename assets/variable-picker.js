function searchableText(text) {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}

for (const picker of document.querySelectorAll(".docs-field-picker")) {
  const edition = picker.querySelector("[data-edition]");
  const search = picker.querySelector("[data-search]");
  const status = picker.querySelector("[data-status]");
  const selection = picker.querySelector("[data-selection]");
  const code = selection.querySelector("textarea");
  const copy = selection.querySelector("[data-copy]");
  const clear = selection.querySelector("[data-clear]");
  const copyStatus = selection.querySelector("[data-copy-status]");
  const originals = document.getElementById(`${picker.dataset.table}-original`);
  const tables = [originals];
  const harmonizedTable = document.getElementById(`${picker.dataset.table}-harmonized`);
  if (harmonizedTable) tables.push(harmonizedTable);
  const selected = { original: new Set(), harmonized: new Set() };
  const checks = tables.flatMap((table) => [...table.querySelectorAll(".docs-field-check")]);
  const fields = checks.map((check) => {
    const row = check.closest("tr");
    return {
      check,
      row,
      kind: check.dataset.kind,
      name: check.value,
      editions: check.dataset.editions.split(" ").filter(Boolean),
      text: searchableText(row.textContent),
    };
  });
  const available = (field) =>
    !edition.value || !field.editions.length || field.editions.includes(edition.value);

  function render() {
    const query = searchableText(search.value.trim());
    let matches = 0;
    let matchingOriginal = false;
    for (const field of fields) {
      const visible = available(field) && field.text.includes(query);
      field.row.hidden = !visible;
      field.check.hidden = !edition.value;
      field.check.checked = selected[field.kind].has(field.name);
      if (visible) {
        matches++;
        matchingOriginal ||= field.kind === "original";
      }
    }
    if (query && matchingOriginal) originals.open = true;

    const original = Array.from(selected.original);
    const harmonized = Array.from(selected.harmonized);
    const total = original.length + harmonized.length;
    const hasHarmonized = harmonized.length > 0;
    status.textContent = [
      matches ? `${matches} matching rows.` : "No matching fields.",
      edition.value ? `${total} selected.` : "Choose an edition to select fields.",
    ].join(" ");
    copyStatus.textContent = "";
    selection.hidden = total === 0;
    if (!total) return;

    const method = hasHarmonized ? "harmonized" : "raw";
    const survey = JSON.stringify(picker.dataset.survey);
    const table = JSON.stringify(picker.dataset.table);
    const lines = [
      "from mxmicrodata import Client",
      "",
      `data = Client().${method}(`,
      `    ${survey}, name=${table}, release=${JSON.stringify(edition.value)},`,
    ];
    if (hasHarmonized) lines.push(`    variables=${JSON.stringify(harmonized)},`);
    if (original.length) {
      const argument = hasHarmonized ? "source_columns" : "columns";
      lines.push(`    ${argument}=${JSON.stringify(original)},`);
    }
    code.value = [...lines, ")"].join("\n");
  }

  search.addEventListener("input", render);
  edition.addEventListener("change", () => {
    const compatible = { original: new Set(), harmonized: new Set() };
    for (const field of fields) {
      if (edition.value && available(field)) compatible[field.kind].add(field.name);
    }
    for (const [kind, names] of Object.entries(selected)) {
      for (const name of names) {
        if (!compatible[kind].has(name)) names.delete(name);
      }
    }
    render();
  });
  for (const table of tables) {
    table.addEventListener("change", (event) => {
      const check = event.target;
      if (!check.matches(".docs-field-check")) return;
      const names = selected[check.dataset.kind];
      if (check.checked) names.add(check.value);
      else names.delete(check.value);
      render();
    });
  }
  clear.addEventListener("click", () => {
    selected.original.clear();
    selected.harmonized.clear();
    search.focus();
    render();
  });
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(code.value);
      copyStatus.textContent = "Copied.";
    } catch {
      code.focus();
      code.select();
      copyStatus.textContent = "Python selected. Copy it with your keyboard.";
    }
  });

  render();
  picker.hidden = false;
}
