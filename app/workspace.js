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
        <label id="filterLabel">Review status
            <select id="statusFilter">
                <option value="">All statuses</option>
                <option>Draft</option><option>Pending</option>
                <option>Clarification requested</option>
                <option>Approved</option><option>Declined</option>
            </select>
        </label>`);
    message.insertAdjacentHTML('afterend', `
        <section class="panel" id="recordReview" hidden>
            <div class="row"><h2 id="reviewHeading"></h2><b id="recordStatus"></b></div>
            <p>Research simulation only. Decisions record a human review of this saved application.</p>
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
        #filterLabel, #decisionForm label {margin:14px 0}
        #decisionHistory {list-style:none;padding:0}
        #decisionHistory li {border-top:1px solid #dae4ea;padding:12px 0}
        #decisionHistory small {display:block;overflow-wrap:anywhere}
        #decisionHistory p {white-space:pre-wrap;overflow-wrap:anywhere;color:#183445;margin-top:6px}
        #feedback {display:block;width:100%;margin-top:6px;padding:10px;border:1px solid #c6d3da;border-radius:7px;font:15px Arial}
        #recordStatus {color:#006753;background:#edf7f4;padding:4px 10px;border-radius:6px}
        #decisionMessage {margin-top:10px;color:#006753}
        #decisionMessage.error {color:#9d342f}
        #recordList b {font-size:13px}
        #recordList small {width:100%}
        #recordList li {gap:3px 8px}
    `;
    document.head.append(style);

    const filter = el('statusFilter');
    const reviewPanel = el('recordReview');
    const decisionForm = el('decisionForm');
    const decision = el('decision');
    const feedback = el('feedback');
    const submit = el('postDecision');
    const outcome = el('decisionMessage');
    let activeRecord;

    function displayReview(id, history) {
        const status = history.length ? history[history.length - 1].status : 'Draft';
        activeRecord = {id, version: history.length};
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
            displayReview(record.id, history);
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
        activeRecord = null;
        reviewPanel.hidden = true;
        el('decisionHistory').replaceChildren();
        feedback.value = '';
        requestId = null;
        save.textContent = 'Save application';
        save.disabled = false;
    }
    form.addEventListener('input', resetSave);
    form.addEventListener('reset', resetSave);
    el('example').addEventListener('click', resetSave);

    save.onclick = async () => {
        payment.required = true;
        const valid = form.reportValidity();
        payment.required = false;
        if (!valid) return;
        const inputs = Object.fromEntries(new FormData(form));
        for (const field of data.scoring.fields) inputs[field] = Number(inputs[field]);
        requestId ??= crypto.randomUUID().replaceAll('-', '');
        const key = requestId;
        save.disabled = true;
        try {
            const result = await api('/applications', {
                method: 'POST',
                headers: {'Content-Type':'application/json', 'Idempotency-Key':key},
                body: JSON.stringify({inputs, instalment:payment.valueAsNumber})
            });
            if (requestId !== key) return;
            save.textContent = 'Saved';
            message.textContent = 'Application #' + result.id + ' saved.';
            displayReview(result.id, []);
            reviewPanel.scrollIntoView({block:'nearest'});
        } catch (error) {
            if (requestId !== key) return;
            save.disabled = false;
            message.textContent = error.message;
        }
    };

    async function openRecord(id, version) {
        try {
            const record = await api('/applications/' + id + '?with_review=true');
            if (listing !== version || !dialog.open) return;
            form.reset();
            for (const [name, value] of Object.entries(record.inputs)) form.elements[name].value = value;
            payment.value = record.instalment;
            dialog.close();
            el('assessmentTab').click();
            form.requestSubmit(form.querySelector('[type=submit]'));
            save.textContent = 'Saved #' + id;
            save.disabled = true;
            displayReview(id, record.history);
            message.insertAdjacentText('afterbegin', 'Saved application #' + id + '. Editing the inputs starts a separate simulation.');
            message.scrollIntoView({block:'start'});
        } catch (error) {
            notice.textContent = error.message;
        }
    }

    async function showRecords(audit, before = 0) {
        const version = ++listing;
        if (!before) {
            list.replaceChildren();
            el("filterLabel").hidden = audit;
            el('recordsTitle').textContent = audit ? 'Audit history' : 'Saved applications';
            if (!dialog.open) dialog.showModal();
        }
        more.hidden = true;
        notice.textContent = 'Loading…';
        try {
            const params = new URLSearchParams({before});
            if (!audit && filter.value) params.set('status', filter.value);
            const rows = await api((audit ? '/audit' : '/applications') + '?' + params);
            if (version !== listing || !dialog.open) return;
            notice.textContent = rows.length ? 'Newest first · Times in UTC' : 'No records yet.';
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
                    state.textContent = row.status;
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
    filter.onchange = () => showRecords(false);
    el('records').onclick = () => {
        filter.value = '';
        showRecords(false);
    };
    el('pendingReviews').onclick = () => {
        filter.value = 'Pending';
        showRecords(false);
    };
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
setupWorkspace(account);
