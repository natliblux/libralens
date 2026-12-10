let RATINGS = [];
let documentId = 0;
let totalDocuments = 0;
let rating = null;
let dirty = false;
let currentRows = [];
let currentRecords = null;
let expandedRecordsHeight = 0;
let saved = false;
let maxAccessibleDocument = 0;

async function api(url, options = {}) {
    const response = await fetch(url, options);

    if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.detail || `HTTP ${response.status}`);
    }

    return response.json();
}

function element(tag, className = "", text = "") {
    const node = document.createElement(tag);
    node.className = className;
    node.textContent = text;
    return node;
}

function isRatingComplete() {

    if (!rating?.rating) return false;

    for (const row of currentRows) {
        if (!row.selected) continue;

        const fieldRating = rating.fields[row.id];

        if (!fieldRating?.rating) return false;

        for (const subfield of row.subfields) {
            if (!subfield.selected) continue;

            if (!fieldRating.subfields?.[subfield.id]) {
                return false;
            }
        }
    }

    return true;
}

function ratingGroup(name, value, onChange, className = "", options = RATINGS) {
    const group = element("div", `rating-group ${className}`);

    for (const rating of options) {
        const label = document.createElement("label");
        const input = document.createElement("input");

        input.type = "radio";
        input.name = name;
        input.value = rating;
        input.checked = value === rating;

        input.addEventListener("change", () => {
            onChange(rating);
            markDirty();
            updateNavigation();
        });

        const text = rating === "zero" ? "Zero" : rating.charAt(0).toUpperCase() + rating.slice(1);
        label.append(input, document.createTextNode(text));
        group.append(label);
    }

    return group;
}

function markDirty() {
    dirty = true;
    saved = false;
}

function updateImageColumnHeight() {
    const images = document.querySelector(".images-column");
    images.style.maxHeight = `${expandedRecordsHeight}px`;
}

function measureExpandedRecordsHeight() {
    const records = document.getElementById("records");
    const collapsed = [...records.querySelectorAll(".subfield-hidden")];

    for (const cell of collapsed) {
        cell.classList.remove("subfield-hidden");
    }

    expandedRecordsHeight = records.getBoundingClientRect().height;

    for (const cell of collapsed) {
        cell.classList.add("subfield-hidden");
    }

    updateImageColumnHeight();
}

function toggleField(fieldId) {

    const cells = document.querySelectorAll(`[data-field="${fieldId}"]`);
    const toggle = cells[0].querySelector(".field-toggle");
    const collapsed = toggle.textContent === "▼";
    for (const cell of cells) {
        if (cell.classList.contains("subfield-cell")) {
            cell.classList.toggle("subfield-hidden", collapsed);
        }
    }
    toggle.textContent = collapsed ? "▶" : "▼";
    toggle.title = collapsed ? "Expand field" : "Collapse field";
}

function renderMissingField(row, fieldId, collapsible) {

    const container = element("div", "field field-empty field-main");
    container.dataset.field = fieldId;

    const header = element("div", "field-header");

    if (collapsible) {
        const toggle = element("button", "field-toggle", "▼");
        toggle.type = "button";
        toggle.title = "Collapse field";
        toggle.addEventListener("click", () => toggleField(fieldId));
        header.append(toggle);
    } else {
        header.append(element("span", "field-toggle-spacer"));
    }

    header.append(element("span", "tag", row.tag));

    if (row.selected) {
        header.append(renderFieldRating(row));
    }

    container.append(header);
    return container;
}

function renderFieldRating(row) {

    const id = row.id;
    const fieldRating = rating.fields[id] || { rating: null, subfields: {} };

    return ratingGroup(`field-${id}`, fieldRating.rating, value => {

        if (!rating.fields[id]) {
            rating.fields[id] = { rating: null, subfields: {} };
        }

        const fieldRating = rating.fields[id];
        fieldRating.rating = value;

        const subfields = row.subfields.filter(subfield => subfield.selected);

        const anyRated = subfields.some(subfield =>
            fieldRating.subfields?.[subfield.id] != null
        );

        if (!anyRated) {
            fieldRating.subfields ||= {};

            for (const subfield of subfields) {
                fieldRating.subfields[subfield.id] = value;
            }

            for (const subfield of subfields) {
                const name = `subfield-${id}-${subfield.id}`;
                const input = document.querySelector(`input[name="${name}"][value="${value}"]`);

                if (input) input.checked = true;
            }
        }

    }, "field-rating");
}

function renderField(field, row, editable, fieldId, collapsible) {

    const container = element("div", "field field-main");
    container.dataset.field = fieldId;

    const header = element("div", "field-header");

    if (editable && collapsible) {
        const toggle = element("button", "field-toggle", "▼");
        toggle.type = "button";
        toggle.title = "Collapse field";
        toggle.addEventListener("click", () => toggleField(fieldId));
        header.append(toggle);
    } else {
        header.append(element("span", "field-toggle-spacer"));
    }

    header.append(element("span", "tag", field.tag));

    if (field.ind1 !== undefined) {
        const ind1 = field.ind1?.trim() || "#";
        const ind2 = field.ind2?.trim() || "#";
        header.append(element("span", "indicators", `${ind1}${ind2}`));
    }

    if (editable && row.selected) {
        header.append(renderFieldRating(row));
    }

    container.append(header);
    return container;
}

function renderSubfield(subfield, row, subfieldRow, editable, fieldId) {

    const container = element("div", "field subfield-cell");
    container.dataset.field = fieldId;

    if (!subfield) {
        container.classList.add("subfield-empty");

        if (!editable || !subfieldRow.selected) {
            return container;
        }
    }

    const content = element("div", "subfield");
    content.append(element("span", "code", `$${subfieldRow.code}`));

    if (subfield) {
        content.append(document.createTextNode(subfield.value));
    }

    container.append(content);

    if (editable && subfieldRow.selected) {

        const id = row.id;
        const subfieldId = subfieldRow.id;
        const value = rating.fields[id]?.subfields?.[subfieldId] || null;

        container.append(ratingGroup(`subfield-${id}-${subfieldId}`, value, value => {

            if (!rating.fields[id]) {
                rating.fields[id] = { rating: null, subfields: {} };
            }

            rating.fields[id].subfields ||= {};
            rating.fields[id].subfields[subfieldId] = value;

        }, "subfield-rating"));
    }

    return container;
}

function renderRecords(records, rows) {

    const container = document.getElementById("records");
    container.replaceChildren();

    const names = ["eval", "gold", "platinum"].filter(name => records[name]);
    container.style.setProperty("--columns", names.length);

    document.querySelector(".document-content").style.setProperty("--record-columns", names.length);

    const lookup = {};

    for (const name of names) {
        lookup[name] = new Map(records[name].map(field => [field.id, field]));
    }

    for (const name of names) {
        container.append(element("h2", "record-title", name.toUpperCase()));
    }

    for (let i = 0; i < rows.length; i++) {

        const row = rows[i];

        const fields = names.map(name =>
            row[name] !== null ? lookup[name].get(row[name]) : null
        );

        const fieldId = String(i);
        const collapsible = row.subfields.length > 0;

        // Field header row
        for (let j = 0; j < names.length; j++) {

            const field = fields[j];

            if (field) {
                container.append(renderField(field, row, names[j] === "eval", fieldId, collapsible));
            } else if (names[j] === "eval") {
                container.append(renderMissingField(row, fieldId, collapsible));
            } else {
                const empty = element("div", "field field-empty field-main");
                empty.dataset.field = fieldId;
                container.append(empty);
            }
        }

        // Aligned subfield rows
        for (const subfieldRow of row.subfields) {

            for (let j = 0; j < names.length; j++) {

                const subfield = subfieldRow[names[j]] !== null
                    ? fields[j]?.subfields?.find(s => s.id === subfieldRow[names[j]])
                    : null;

                container.append(renderSubfield(
                    subfield,
                    row,
                    subfieldRow,
                    names[j] === "eval",
                    fieldId
                ));
            }
        }
    }
}

function renderImages(images) {
    const container = document.getElementById("images");
    container.replaceChildren();

    for (const url of images) {
        const link = document.createElement("a");
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";

        const image = document.createElement("img");
        image.src = url;
        image.alt = "Document image";
        image.loading = "lazy";

        link.append(image);
        container.append(link);
    }
}

function renderDocument(data) {
    
    rating = structuredClone(data.rating);
    rating.fields ||= {};
    currentRows = data.rows;

    const ratingContainer = document.getElementById("document-rating");
    ratingContainer.replaceChildren();

    ratingContainer.append(ratingGroup("document-rating", rating.rating, value => {
        rating.rating = value;
        updateNavigation();
    }, "", [...RATINGS, "zero"]));

    currentRecords = data.records;

    renderImages(data.images);
    renderRecords(currentRecords, currentRows);

    requestAnimationFrame(() => {
        measureExpandedRecordsHeight();
    });

    dirty = false;
    saved = false;
}

async function loadDocument(id) {
    const data = await api(`/api/documents/${id}`);

    documentId = id;
    renderDocument(data);
    updateNavigation();
    window.scrollTo(0, 0);
}

function updateNavigation() {
    document.getElementById("document-number").value = documentId;
    document.getElementById("document-total").textContent = `/ ${totalDocuments - 1}`;
    document.getElementById("previous").disabled = documentId === 0;

    const button = document.getElementById("save-next");
    const last = documentId === totalDocuments - 1;

    button.textContent = last ? (saved ? "Saved ✓" : "Save") : "Save →";
    button.disabled = !isRatingComplete() || saved;
}

async function saveDocument() {
    if (!isRatingComplete()) return false;

    await api(`/api/documents/${documentId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            rating: rating.rating,
            fields: rating.fields
        })
    });

    dirty = false;
    saved = documentId === totalDocuments - 1;
    maxAccessibleDocument = Math.max(maxAccessibleDocument, Math.min(documentId + 1, totalDocuments - 1));
    updateNavigation();
    return true;
}

async function navigate(direction) {
    await navigateTo(documentId + direction);
}

document.getElementById("previous").addEventListener("click", () => navigate(-1));
document.getElementById("save-next").addEventListener("click", async () => {
    try {
        const saved = await saveDocument();

        if (saved && documentId < totalDocuments - 1) {
            await loadDocument(documentId + 1);
        }
    } catch (error) {
        alert(error.message);
    }
});
document.getElementById("document-number").addEventListener("change", async event => {
    const input = event.target;
    const number = Number(input.value);

    if (!Number.isFinite(number)) {
        input.value = documentId;
        return;
    }

    const target = Math.max(0, Math.min(Math.trunc(number), maxAccessibleDocument));

    if (target !== documentId) {
        try {
            await navigateTo(target);
        } catch (error) {
            alert(error.message);
        }
    }

    input.value = documentId;
});

window.addEventListener("beforeunload", event => {
    if (dirty) {
        event.preventDefault();
        event.returnValue = "";
    }
});

async function navigateTo(id) {
    if (dirty && !confirm("You have unsaved changes. Continue without saving?")) {
        return;
    }

    await loadDocument(id);
}

async function init() {
    try {
        const session = await api("/api/session");
        totalDocuments = session.total;
        RATINGS = session.ratings;
        maxAccessibleDocument = session.initial_document;
        await loadDocument(session.initial_document);
    } catch (error) {
        alert(error.message);
    }
}

document.addEventListener("keydown", event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;

    const target = event.target;
    if (target instanceof HTMLElement && target.closest("input, textarea, select, [contenteditable]")) return;

    if (event.key === "ArrowLeft") {
        const button = document.getElementById("previous");
        if (!button.disabled) {
            event.preventDefault();
            button.click();
        }
    }

    if (event.key === "ArrowRight") {
        const button = document.getElementById("save-next");
        if (!button.disabled) {
            event.preventDefault();
            button.click();
        }
    }
});

window.addEventListener("resize", () => {
    requestAnimationFrame(measureExpandedRecordsHeight);
});

init();