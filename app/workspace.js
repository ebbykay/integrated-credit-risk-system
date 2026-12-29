// Loaded by the authenticated server only. Saved records contain the submitted inputs.
function setupWorkspace(user) {
    const form = el('loan');
    const message = el('estimate');
    const payment = el('instalment');
    const dialog = el('recordsDialog');
    const list = el('recordList');
    const more = el('moreRecords');
    const notice = el('recordsStatus');
    const save = el('saveRecord');
    const officer = user.role === 'officer';
    let requestId;
    let listing = 0;

    el('workspaceBar').hidden = false;
    el('identity').textContent = user.name + ' · ' + user.role;
    el('auditLog').hidden = officer;
    save.hidden = !officer;

    async function api(url, options = {}) {
        const response = await fetch(url, {
            ...options, headers: {'X-Workspace':user.nonce, ...options.headers}
        });
        if (response.status === 401) {
            location.replace('/');
            throw new Error('Session ended.');
        }
        if (!response.ok) {
            const body = await response.json();
            throw new Error(typeof body.detail === 'string' ? body.detail : 'Request failed.');
        }
        return response.json();
    }

    el('records').insertAdjacentHTML('afterend', '<button id="pendingReviews">Pending reviews</button>');
    notice.insertAdjacentHTML('beforebegin', `
        <div id="recordFilters">
        <form id="findCase" autocomplete="off">
            <label>Application number
                <input id="caseNumber" type="search" inputmode="numeric" pattern="[1-9][0-9]{0,14}"
                    title="Enter a whole number, for example 12">
            </label>
            <button type="submit">Find</button>
        </form>
        <label id="filterLabel">Review status
            <select id="statusFilter">
                <option value="">All statuses</option>
                <option>Draft</option><option>Pending</option>
                <option>Clarification requested</option>
                <option>Approved</option><option>Declined</option><option>Superseded</option>
            </select>
        </label>
        <label id="versionsLabel"><input id="everyVersion" type="checkbox"> Show every version separately</label>
        </div>`);
    save.parentElement.insertAdjacentHTML('beforebegin', `
        <section id="revisionEditor" hidden>
            <h2 id="editTitle"></h2>
            <p>Saving replaces the earlier version with a new draft. Its review history stays available.
               Use Clear form to start an unrelated application.</p>
            <div id="changePreview"></div>
            <label>Reason for correction
                <textarea id="revisionReason" rows="2" maxlength="1000"></textarea>
            </label>
            <button type="button" id="cancelRevision">Discard changes</button>
        </section>`);
    message.insertAdjacentHTML('afterend', `
        <section class="panel" id="recordReview" hidden>
            <div class="row"><h2 id="reviewHeading"></h2><b id="recordStatus"></b></div>
            <p>Research simulation only. Decisions record a human review of this saved application.</p>
            <div id="versionLinks"></div>
            <div id="savedChanges" hidden>
                <h3>Changes from the previous version</h3>
                <p id="correctionNote"></p>
                <div id="fieldChanges"></div>
            </div>
            <ol id="decisionHistory"></ol>
            <form id="decisionForm" autocomplete="off">
                <label id="decisionLabel">Review action
                    <select id="decision" required></select>
                </label>
                <label><span id="noteLabel"></span>
                    <textarea id="feedback" rows="3" maxlength="1000"></textarea>
                </label>
                <button type="submit" id="postDecision"></button>
            </form>
            <p id="decisionMessage" role="status"></p>
        </section>`);
    const style = document.createElement('style');
    style.textContent = `
        #recordFilters label, #decisionForm label {margin:14px 0}
        #findCase {display:flex;align-items:flex-end;gap:12px}
        #findCase[hidden] {display:none}
        #findCase label {flex:1}
        #findCase button {margin-bottom:18px}
        #caseNumber {display:block;width:100%;margin-top:5px;border:1px solid #c6d3da;border-radius:7px;padding:11px;font:15px Arial;color:#163647}
        #recordFilters #versionsLabel {display:flex;align-items:center;gap:8px}
        #everyVersion {width:auto;margin:0}
        #decisionHistory {list-style:none;padding:0}
        #decisionHistory li {border-top:1px solid #dae4ea;padding:12px 0}
        #decisionHistory small {display:block;overflow-wrap:anywhere}
        #decisionHistory p {white-space:pre-wrap;overflow-wrap:anywhere;color:#183445;margin-top:6px}
        #revisionReason, #feedback {display:block;width:100%;margin-top:6px;padding:10px;border:1px solid #c6d3da;border-radius:7px;font:15px Arial}
        #revisionEditor {margin:16px 0;border-top:1px solid #c6d3da;padding-top:14px}
        #revisionEditor button, #versionLinks button {margin:10px 8px 0 0}
        #correctionNote {overflow-wrap:anywhere;white-space:pre-wrap;color:#183445}
        .changedFields {table-layout:fixed;white-space:normal;margin:12px 0;font-variant-numeric:tabular-nums}
        .changedFields :is(th,td) {overflow-wrap:anywhere;padding:10px 6px}
        .changedFields td:last-child {background:#edf7f4;color:#006753;font-weight:bold}
        @media(max-width:540px) {
            .changedFields :is(th,td) {font-size:12px;padding:8px 3px}
            #recordReview .row, #loan .actions {flex-wrap:wrap;gap:10px}
        }
        #recordStatus {color:#006753;background:#edf7f4;padding:4px 10px;border-radius:6px}
        #decisionMessage {margin-top:10px;color:#006753}
        #decisionMessage.error {color:#9d342f}
        #recordList b {font-size:13px}
        #recordList small {width:100%}
        #recordList li {gap:3px 8px}
        #caseTimeline {width:min(94%,670px);max-height:88vh;padding:0;border:1px solid #c9dadd;
            border-radius:14px;background:#f4f7f8;color:#142e41;overscroll-behavior:contain}
        #caseTimeline::backdrop {background:#102c3c88}
        #caseTimeline .row {flex-wrap:wrap;gap:6px 12px}
        #caseTimeline :is(h2,h3) {margin:0 auto 0 0}
        #caseTimeline h3 {font-size:16px}
        #caseTimeline button {border:0;background:transparent;font-size:14px;font-weight:600;
            color:#006753;padding:8px 2px}
        #caseTimeline button:hover {text-decoration:underline}
        .caseHeader {position:sticky;top:0;z-index:1;padding:12px 20px;background:white;
            border-bottom:1px solid #d4e1e6}
        #caseSummary {margin:4px 0 0}
        #caseTimeline #jumpLatest {font-size:inherit;padding:0;text-decoration:underline}
        #caseVersions {list-style:none;padding:0 16px;margin:14px 0}
        .caseVersion {border:1px solid #dbe3e7;border-radius:10px;background:white;
            margin:12px 0;padding:15px 18px 6px;overflow-wrap:anywhere}
        .caseVersion[aria-current] {border-color:#147869}
        .versionStatus {color:#23586a;background:#edf4f6;font-size:13px;font-weight:bold;
            border-radius:5px;padding:3px 8px}
        .caseVersion:last-child .versionStatus {color:#006753;background:#e4f6ef}
        .caseEvents {list-style:none;padding:0 0 0 5px;margin:16px 0 0}
        .caseEvents li {position:relative;padding:0 0 16px 18px;border-left:2px solid #d8e7e6}
        .caseEvents li:last-child {border-color:transparent;padding-bottom:6px}
        .caseEvents li::before {content:"";position:absolute;left:-6px;top:6px;width:10px;
            height:10px;border-radius:50%;background:#147869}
        .caseEvents small {display:block}
        .caseEvents p {margin:5px 0 0}
        .caseNote {white-space:pre-wrap;color:#183445}
        .caseChanges {font-size:13px}
        @media(max-width:540px) {
            #caseVersions {padding:0 9px}
            .caseVersion {padding:12px 12px 4px}
            .caseHeader {padding:10px 12px}
            #caseTimeline h2 {font-size:17px}
        }
    `;
    document.head.append(style);

    const filter = el('statusFilter');
    const everyVersion = el('everyVersion');
    const caseNumber = el('caseNumber');
    let search = '';
    const reviewPanel = el('recordReview');
    const decisionForm = el('decisionForm');
    const decision = el('decision');
    const feedback = el('feedback');
    const submit = el('postDecision');
    const outcome = el('decisionMessage');
    const editor = el('revisionEditor');
    const reason = el('revisionReason');
    let activeRecord;
    let source;

    function fieldLabel(key) {
        return key === 'instalment' ? 'Monthly instalment ($)'
            : form.elements[key]?.labels[0]?.firstChild.textContent ?? key;
    }

    const showTimeline = setupCaseTimeline(api, openRecord, fieldLabel);

    function applicationValues() {
        const inputs = Object.fromEntries(new FormData(form));
        for (const field of data.scoring.fields) {
            inputs[field] = inputs[field] === '' ? null : Number(inputs[field]);
        }
        return {inputs, instalment: payment.value === '' ? null : payment.valueAsNumber};
    }

    function compare(container, original, current, before, after) {
        const table = document.createElement('table');
        table.className = 'changedFields';
        const header = table.createTHead().insertRow();
        for (const title of ['Changed field', '#' + before, after]) {
            const th = document.createElement('th');
            th.scope = 'col';
            th.textContent = title;
            header.append(th);
        }
        const body = table.createTBody();
        const fields = record => ({...record.inputs, instalment:record.instalment});
        const saved = fields(original);
        for (const [key, value] of Object.entries(fields(current))) {
            if (value === saved[key]) continue;
            const row = body.insertRow();
            const label = fieldLabel(key);
            row.insertCell().textContent = label;
            for (const item of [saved[key], value]) {
                const formatted = typeof item === 'number' && label.includes('($)')
                    ? item.toLocaleString('en-US', {style:'currency', currency:'USD'})
                    : String(item ?? '').replaceAll('_', ' ');
                row.insertCell().textContent = formatted || '—';
            }
        }
        container.replaceChildren(body.rows.length ? table : 'No values changed.');
        return body.rows.length;
    }

    function displayReview(id, history, snapshot) {
        const revision = snapshot.revision || {};
        const status = revision.child ? 'Superseded' : (history.at(-1)?.status ?? 'Draft');
        activeRecord = {id, version: history.length, snapshot};
        source = officer && ['Draft', 'Clarification requested'].includes(status) ? activeRecord : null;
        const links = el('versionLinks');
        const caseButton = document.createElement('button');
        caseButton.textContent = 'Case timeline';
        caseButton.setAttribute('aria-haspopup', 'dialog');
        caseButton.onclick = () => showTimeline(id);
        links.replaceChildren(caseButton);
        for (const [label, target] of [['Previous', revision.parent], ['Replaced by', revision.child]]) {
            if (!target) continue;
            const button = document.createElement('button');
            button.textContent = label + ' #' + target;
            button.onclick = () => openRecord(target);
            links.append(button);
        }
        el('savedChanges').hidden = !revision.parent;
        if (revision.parent) {
            el('correctionNote').textContent = revision.reason;
            compare(el('fieldChanges'), revision.original, snapshot, revision.parent, '#' + id);
        }
        if (source) {
            const edit = document.createElement('button');
            edit.textContent = 'Revise application';
            edit.onclick = () => form.elements.loan_amnt.focus();
            links.append(edit);
        }
        reviewPanel.hidden = false;
        el('reviewHeading').textContent = 'Application #' + id;
        el('recordStatus').textContent = status;
        const timeline = el('decisionHistory');
        timeline.replaceChildren();
        for (const entry of history) {
            const item = document.createElement('li');
            const title = document.createElement('b');
            title.textContent = entry.status;
            const detail = document.createElement('small');
            detail.textContent = entry.actor + ' · ' + entry.created + ' UTC';
            item.append(title, detail);
            if (entry.note) {
                const text = document.createElement('p');
                text.textContent = entry.note;
                item.append(text);
            }
            timeline.append(item);
        }
        outcome.className = '';
        outcome.textContent = '';
        feedback.value = '';
        decision.replaceChildren();
        if (officer && status === 'Draft') {
            decision.add(new Option('Submit for review', 'submit'));
        } else if (officer && status === 'Clarification requested') {
            decision.add(new Option('Respond and resubmit', 'respond'));
        } else if (!officer && status === 'Pending') {
            decision.add(new Option('Choose a decision', ''));
            decision.add(new Option('Request clarification', 'clarify'));
            decision.add(new Option('Approve', 'approve'));
            decision.add(new Option('Decline', 'decline'));
        }
        decisionForm.hidden = !decision.options.length;
        el('decisionLabel').hidden = officer;
        feedback.required = decision.value !== 'submit';
        el('noteLabel').textContent = officer
            ? (status === 'Draft' ? 'Submission note (optional)' : 'Response to the reviewer')
            : 'Feedback for the officer (required)';
        submit.textContent = officer && decision.options.length ? decision.options[0].text : 'Record decision';
        submit.disabled = false;
    }

    decisionForm.onsubmit = async event => {
        event.preventDefault();
        const record = activeRecord;
        if (!record || submit.disabled || decisionForm.hidden) return;
        const action = decision.value;
        if (feedback.required && !feedback.value.trim()) {
            outcome.className = 'error';
            outcome.textContent = 'Enter a note before continuing.';
            return;
        }
        if (['approve', 'decline'].includes(action) &&
            !confirm('Record a final decision of “' + decision.selectedOptions[0].text +
                '” on application #' + record.id + '? This ends the review.')) return;
        submit.disabled = true;
        try {
            const history = await api('/applications/' + record.id + '/review', {
                method: 'POST', headers: {'Content-Type':'application/json'},
                body: JSON.stringify({version:record.version, action, note:feedback.value})
            });
            if (record !== activeRecord) return;
            displayReview(record.id, history, record.snapshot);
            outcome.textContent = 'Review history updated.';
            reviewPanel.scrollIntoView({block:'nearest'});
        } catch (error) {
            if (record !== activeRecord) return;
            submit.disabled = false;
            outcome.className = 'error';
            outcome.textContent = error.message;
        }
    };

    function resetSave() {
        source = null;
        editor.hidden = true;
        reason.value = '';
        clearReview();
    }

    function clearReview() {
        activeRecord = null;
        reviewPanel.hidden = true;
        el('decisionHistory').replaceChildren();
        feedback.value = '';
        requestId = null;
        save.textContent = 'Save application';
        save.disabled = false;
    }
    form.addEventListener('input', () => {
        clearReview();
        if (!source) return;
        editor.hidden = false;
        el('editTitle').textContent = 'Revision of #' + source.id;
        save.textContent = 'Save revision';
        save.disabled = !compare(el('changePreview'), source.snapshot, applicationValues(), source.id, 'Draft');
    });
    el('cancelRevision').onclick = () => openRecord(source.id);
    form.addEventListener('reset', resetSave);
    el('example').addEventListener('click', resetSave);

    save.onclick = async () => {
        payment.required = true;
        const valid = form.reportValidity();
        payment.required = false;
        if (!valid) return;
        const payload = applicationValues();
        if (source) {
            if (!reason.value.trim()) {
                message.textContent = 'Enter a reason for this correction.';
                reason.focus();
                return;
            }
            if (!confirm('Supersede #' + source.id + ' and save a new draft for separate submission?')) return;
            payload.revision = {parent:source.id, version:source.version, reason:reason.value.trim()};
        }
        requestId ??= crypto.randomUUID().replaceAll('-', '');
        const key = requestId;
        save.disabled = true;
        try {
            const result = await api('/applications', {
                method: 'POST',
                headers: {'Content-Type':'application/json', 'Idempotency-Key':key},
                body: JSON.stringify(payload)
            });
            if (requestId !== key) return;
            save.textContent = 'Saved';
            message.textContent = 'Application #' + result.id + ' saved.';
            if (payload.revision) {
                payload.revision.original = {inputs:source.snapshot.inputs, instalment:source.snapshot.instalment};
            }
            editor.hidden = true;
            reason.value = '';
            displayReview(result.id, [], payload);
            reviewPanel.scrollIntoView({block:'nearest'});
        } catch (error) {
            if (requestId !== key) return;
            save.disabled = false;
            message.textContent = error.message;
        }
    };

    async function openRecord(id, version) {
        const fromList = version !== undefined;
        const previous = activeRecord;
        const editing = source;
        try {
            const record = await api('/applications/' + id + '?with_review=true');
            if (fromList ? (listing !== version || !dialog.open)
                : (previous !== activeRecord || editing !== source || dialog.open)) return;
            form.reset();
            for (const [name, value] of Object.entries(record.inputs)) form.elements[name].value = value;
            payment.value = record.instalment;
            if (fromList) dialog.close();
            el('assessmentTab').click();
            form.requestSubmit(form.querySelector('[type=submit]'));
            save.textContent = 'Saved #' + id;
            save.disabled = true;
            displayReview(id, record.history, record);
            message.insertAdjacentText('afterbegin', 'Saved application #' + id + '. ' + (source
                ? 'Edit a field to prepare a linked revision.' : 'Editing the inputs starts a separate simulation.'));
            (fromList ? message : reviewPanel).scrollIntoView({block:'start'});
        } catch (error) {
            (fromList ? notice : message).textContent = error.message;
        }
    }

    async function showRecords(audit, before = 0) {
        const version = ++listing;
        const byVersion = everyVersion.checked;
        if (!before) {
            list.replaceChildren();
            el('recordFilters').hidden = audit;
            el('findCase').hidden = byVersion;
            el('recordsTitle').textContent = audit ? 'Audit history' : byVersion ? 'Saved applications' : 'Cases';
            if (!dialog.open) dialog.showModal();
        }
        more.hidden = true;
        notice.textContent = 'Loading…';
        try {
            const params = new URLSearchParams({before});
            if (!audit && filter.value) params.set('status', filter.value);
            if (!audit && !byVersion && search) params.set('application', search);
            const rows = await api((audit ? '/audit' : byVersion ? '/applications' : '/cases') + '?' + params);
            if (version !== listing || !dialog.open) return;
            notice.textContent = rows.length ? 'Newest first · Times in UTC'
                : [...params.keys()].length > 1 ? 'Nothing matches this search.' : 'No records yet.';
            for (const row of rows.slice(0, 20)) {
                const item = document.createElement('li');
                const title = document.createElement(audit ? 'span' : 'button');
                if (audit) {
                    title.textContent = row.action + (row.application ? ' #' + row.application : '');
                } else {
                    title.textContent = 'Open #' + row.id;
                    title.onclick = () => openRecord(row.id, listing);
                }
                const detail = document.createElement('small');
                detail.textContent = (row.owner ?? row.actor) + ' · ' + row.created;
                item.append(title);
                if (!audit) {
                    const state = document.createElement('b');
                    state.textContent = row.status + (row.versions > 1
                        ? ' · Case #' + row.first + ' · ' + row.versions + ' versions' : '') + (row.parent ? ' · Revises #' + row.parent : '')
                        + (row.child ? ' · Replaced by #' + row.child : '');
                    item.append(state);
                }
                item.append(detail);
                list.append(item);
            }
            more.hidden = rows.length <= 20;
            more.onclick = () => showRecords(audit, rows[19].id);
        } catch (error) {
            if (version !== listing) return;
            notice.textContent = error.message;
            more.hidden = !before;
        }
    }

    dialog.onclose = () => {
        listing++;
        list.replaceChildren();
    };
    // Replaced versions belong to a newer row, so that status exists only in the version list.
    function matchFilters() {
        const superseded = [...filter.options].at(-1);
        superseded.hidden = superseded.disabled = !everyVersion.checked;
        if (superseded.disabled && filter.value === superseded.value) filter.value = '';
    }
    function showCases(status) {
        everyVersion.checked = false;
        caseNumber.value = search = '';
        filter.value = status;
        matchFilters();
        showRecords(false);
    }
    filter.onchange = () => showRecords(false);
    everyVersion.onchange = () => {
        matchFilters();
        showRecords(false);
    };
    el('findCase').onsubmit = event => {
        event.preventDefault();
        search = caseNumber.value;
        showRecords(false);
    };
    caseNumber.oninput = () => {
        if (caseNumber.value || !search) return;
        search = '';
        showRecords(false);
    };
    el('records').onclick = () => showCases('');
    el('pendingReviews').onclick = () => showCases('Pending');
    el('auditLog').onclick = () => showRecords(true);
    el('closeRecords').onclick = () => dialog.close();
    el('signOut').onclick = async () => {
        try {
            await api('/logout', {method:'POST'});
            channel.postMessage('signed-out');
            location.replace('/');
        } catch {
            el('identity').textContent = 'Sign-out failed. Please retry.';
        }
    };
    // Prevent stale forms from surviving a session change in another tab.
    const channel = new BroadcastChannel('credit-risk-session');
    channel.onmessage = () => location.replace('/');
    window.addEventListener('pageshow', event => { if (event.persisted) location.reload(); });
    setTimeout(() => location.replace('/'), Math.max(0, user.expires * 1000 - Date.now()));
}

// Each opening reads a fresh snapshot. A closed dialog must ignore later responses.
function setupCaseTimeline(api, navigate, fieldLabel) {
    document.body.insertAdjacentHTML('beforeend', `
        <dialog id="caseTimeline" aria-labelledby="caseTitle">
            <div class="caseHeader">
                <div class="row">
                    <h2 id="caseTitle">Case timeline</h2>
                    <button id="refreshCase">Refresh</button>
                    <button id="closeCase" autofocus>Close</button>
                </div>
                <p id="caseSummary" role="status"></p>
            </div>
            <ol id="caseVersions"></ol>
        </dialog>`);
    const dialog = el('caseTimeline');
    const entries = el('caseVersions');
    const summary = el('caseSummary');
    let selected;
    let request = 0;

    function append(parent, tag, text, className) {
        const node = document.createElement(tag);
        node.textContent = text;
        if (className) node.className = className;
        parent.append(node);
        return node;
    }

    function addEvent(list, action, actor, created, note) {
        const item = append(list, 'li', '');
        append(item, 'b', action);
        append(item, 'small', actor + ' · ' + created + ' UTC');
        if (note) append(item, 'p', note, 'caseNote');
        return item;
    }

    function addVersion(record, index) {
        const card = append(entries, 'li', '', 'caseVersion');
        const heading = append(card, 'div', '', 'row');
        append(heading, 'h3', 'Version ' + (index + 1) + ' · #' + record.id);
        append(heading, 'span', record.status, 'versionStatus');
        if (selected === record.id) {
            card.setAttribute('aria-current', 'true');
            append(card, 'small', 'Currently open');
        }
        const events = append(card, 'ol', '', 'caseEvents');
        const title = record.parent ? 'Revision saved · replaces #' + record.parent : 'Draft saved';
        const first = addEvent(events, title, record.owner, record.created, record.reason);
        if (record.changes.length) {
            append(first, 'p', 'Changed fields · ' + record.changes.map(fieldLabel).join(', '), 'caseChanges');
        }
        for (const event of record.events) {
            addEvent(events, event.action, event.actor, event.created, event.note);
        }
        const button = append(card, 'button', 'Open application #' + record.id);
        button.onclick = () => {
            if (el('feedback').value.trim() && !confirm('Discard the unsaved feedback and open this version?')) return;
            dialog.close();
            navigate(record.id);
        };
    }

    async function load() {
        const current = ++request;
        entries.replaceChildren();
        summary.textContent = 'Loading case history…';
        dialog.scrollTop = 0;
        try {
            const versions = await api('/applications/' + selected + '/timeline');
            if (current !== request || !dialog.open) return;
            const last = versions.at(-1);
            summary.textContent = 'Case #' + versions[0].id + ' · ' + versions.length +
                (versions.length === 1 ? ' version' : ' versions') + ' · ';
            versions.forEach(addVersion);
            const latest = append(summary, 'button', 'Latest #' + last.id);
            latest.id = 'jumpLatest';
            latest.onclick = () => {
                const card = entries.lastElementChild;
                card.tabIndex = -1;
                card.focus({preventScroll:true});
                dialog.scrollTop = card.offsetTop - dialog.querySelector('.caseHeader').offsetHeight - 8;
            };
            summary.append(' · ' + last.status);
        } catch (error) {
            if (current === request && dialog.open) summary.textContent = error.message;
        }
    }

    el('closeCase').onclick = () => dialog.close();
    el('refreshCase').onclick = load;
    dialog.onclose = () => {
        if (dialog.open) return;
        request++;
        entries.replaceChildren();
        summary.textContent = '';
    };
    return id => {
        selected = id;
        dialog.showModal();
        load();
    };
}

setupWorkspace(account);
