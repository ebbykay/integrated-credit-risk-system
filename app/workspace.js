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

    function resetSave() {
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
            message.textContent = 'Application #' + result.id + ' saved. Open Records to retrieve it.';
        } catch (error) {
            if (requestId !== key) return;
            save.disabled = false;
            message.textContent = error.message;
        }
    };

    async function openRecord(id, version) {
        try {
            const record = await api('/applications/' + id);
            if (listing !== version || !dialog.open) return;
            form.reset();
            for (const [name, value] of Object.entries(record.inputs)) form.elements[name].value = value;
            payment.value = record.instalment;
            dialog.close();
            el('assessmentTab').click();
            form.requestSubmit(form.querySelector('[type=submit]'));
            save.textContent = 'Saved #' + id;
            save.disabled = true;
            message.insertAdjacentText('afterbegin', 'Opened application #' + id + '. Changes create a new record.');
            window.scrollTo(0, 0);
        } catch (error) {
            notice.textContent = error.message;
        }
    }

    async function showRecords(audit, before = 0) {
        const version = ++listing;
        if (!before) {
            list.replaceChildren();
            el('recordsTitle').textContent = audit ? 'Audit history' : 'Saved applications';
            if (!dialog.open) dialog.showModal();
        }
        more.hidden = true;
        notice.textContent = 'Loading…';
        try {
            const rows = await api((audit ? '/audit' : '/applications') + '?before=' + before);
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
                item.append(title, detail);
                list.append(item);
            }
            more.hidden = rows.length <= 20;
            more.onclick = () => showRecords(audit, rows[19].id);
        } catch (error) {
            notice.textContent = error.message;
            more.hidden = !before;
        }
    }

    dialog.onclose = () => {
        listing++;
        list.replaceChildren();
    };
    el('records').onclick = () => showRecords(false);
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
