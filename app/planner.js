// The model scores origination fields only. Instalments enter the portfolio objective.
const batchLimit = 20;
const lossRate = 0.60;
const termCost = 0.10;

function candidate(principal, instalment, probability) {
    const loss = principal * probability * lossRate;
    const surplus = 36 * instalment - principal * (1 + termCost);
    return {
        principal, instalment, probability, loss,
        value: (1 - probability) * surplus - loss
    };
}

function optimise(loans, budget, lossLimit, {include, exclude} = {}) {
    if (loans.length > batchLimit) throw new RangeError('Batch exceeds 20 loans');
    const budgetCents = Math.round(budget * 100);
    const amounts = loans.map(loan => Math.round(loan.principal * 100));
    let best = {mask: 0, capital: 0, loss: 0, value: 0};

    // Enumerate feasible subsets. A nonpositive loan cannot improve the empty option.
    function search(index, mask, cents, loss, value) {
        if (index === loans.length) {
            if (value > best.value) best = {mask, capital: cents / 100, loss, value};
            return;
        }
        const loan = loans[index];
        const nextCents = cents + amounts[index];
        const nextLoss = loss + loan.loss;
        if (index !== exclude && loan.value > 0 && nextCents <= budgetCents && nextLoss <= lossLimit) {
            search(index + 1, mask | (1 << index), nextCents, nextLoss, value + loan.value);
        }
        if (index !== include) search(index + 1, mask, cents, loss, value);
    }
    search(0, 0, 0, 0, 0);
    return best;
}

function setupPlanner(model, example) {
    const money = new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'});
    const scenarios = [
        [8000, 275, 730, 64000, 12, 'car'],
        [4500, 161, 705, 48000, 18, 'credit_card'],
        [6200, 220, 681, 52000, 21, 'home_improvement'],
        [3500, 124, 752, 72000, 10, 'major_purchase'],
        [9200, 337, 664, 41000, 28, 'debt_consolidation'],
        [5000, 156, 660, 37000, 31, 'moving']
    ];
    const demo = scenarios.map(([loan_amnt, payment, fico_midpoint, annual_inc, dti, purpose], i) => {
        const inputs = {...example, loan_amnt, fico_midpoint, annual_inc, dti, purpose};
        return {id: 'Demo ' + (i + 1), inputs, ...candidate(loan_amnt, payment, score(model, inputs))};
    });
    const custom = [];
    let nextId = 1;
    const form = el('loan');
    const limits = el('limits');
    const mode = el('batchMode');
    const headings = el('batchTable').querySelector('thead tr').cells;
    const body = el('batchRows');
    const message = el('planMessage');
    const cards = el('planCards');
    const assistant = setupAssistant();
    const updateReview = setupReview(model);

    function showApplication(loan) {
        form.reset();
        if (loan) {
            for (const [name, value] of Object.entries(loan.inputs)) form.elements[name].value = value;
            el('instalment').value = loan.instalment;
        }
        el('assessmentTab').click();
        form.elements.loan_amnt.focus();
    }

    function renderPlan() {
        const isDemo = mode.value === 'demo';
        const loans = isDemo ? demo : custom;
        const valid = limits.checkValidity();
        const budget = el('budget').valueAsNumber;
        const limit = el('lossCap').valueAsNumber;
        const result = valid ? optimise(loans, budget, limit) : null;
        const context = valid && loans.length ? {loans, budget, limit, plan: result, isDemo} : null;
        assistant.update(context);
        updateReview(context);
        let count = 0;
        body.replaceChildren();
        el('newLoan').disabled = custom.length >= batchLimit;
        el('newLoan').textContent = isDemo ? 'Add to my batch' : 'Add application';
        el('batchTable').hidden = !loans.length;
        loans.forEach((loan, index) => {
            const funded = result && (result.mask & (1 << index));
            if (funded) count++;
            const row = body.insertRow();
            const open = document.createElement('button');
            open.textContent = loan.id;
            open.onclick = () => showApplication(loan);
            row.insertCell().append(open);
            const status = row.insertCell();
            if (!result) status.textContent = 'Pending';
            else if (funded) {
                status.textContent = 'Selected';
                status.className = 'selected';
            } else if (loan.value <= 0) status.textContent = 'No positive value';
            else if (loan.principal > budget) status.textContent = 'Over budget';
            else if (loan.loss > limit) status.textContent = 'Over loss limit';
            else status.textContent = 'Outside best mix';
            for (const text of [money.format(loan.principal), money.format(loan.instalment),
                                format('rate', loan.probability), money.format(loan.loss), money.format(loan.value)]) {
                const cell = row.insertCell();
                cell.dataset.label = headings[cell.cellIndex].textContent;
                cell.textContent = text;
            }
            const actions = row.insertCell();
            const why = document.createElement('button');
            why.textContent = 'Why?';
            why.disabled = !valid;
            why.setAttribute('aria-label', 'Explain ' + loan.id);
            why.onclick = () => assistant.explain(loan);
            actions.append(why);
            if (!isDemo) {
                const remove = document.createElement('button');
                remove.textContent = 'Remove';
                remove.setAttribute('aria-label', 'Remove ' + loan.id);
                remove.onclick = () => {
                    custom.splice(index, 1);
                    renderPlan();
                };
                remove.className = 'removeLoan';
                actions.append(remove);
            }
        });
        cards.replaceChildren();
        if (!valid) {
            message.textContent = 'Enter both limits in dollars, with up to two decimal places and a minimum of zero.';
            return;
        }
        if (!loans.length) {
            message.textContent = 'Add an application with its 36-month repayment terms to start your batch.';
            return;
        }
        const metrics = [
            ['Loans selected', count + ' of ' + loans.length, 'Whole loans only'],
            ['Capital used', money.format(result.capital), money.format(budget - result.capital) + ' available'],
            ['Expected loss', money.format(result.loss), money.format(limit - result.loss) + ' below limit'],
            ['Expected net value', money.format(result.value), 'Over 36 months']
        ];
        for (const [label, amount, note] of metrics) {
            const article = document.createElement('article');
            article.innerHTML = '<p></p><strong></strong><small></small>';
            article.children[0].textContent = label;
            article.children[1].textContent = amount;
            article.children[2].textContent = note;
            cards.append(article);
        }
        message.textContent = count ? 'Selected loans give the highest estimated net value within both limits.'
            : 'No positive-value loan fits both limits. The model leaves the budget unused.';
        if (custom.length === batchLimit && !isDemo) message.textContent += ' Remove a loan to add another.';
    }

    el('plannerTab').hidden = false;
    el('newLoan').onclick = () => showApplication(null);
    mode.onchange = renderPlan;
    limits.oninput = renderPlan;
    limits.onsubmit = event => event.preventDefault();
    renderPlan();

    return function add(inputs, probability) {
        const payment = el('instalment');
        payment.required = true;
        const valid = payment.reportValidity();
        payment.required = false;
        if (!valid) return;
        if (custom.length >= batchLimit) {
            el('estimate').textContent = 'Your batch has 20 loans. Remove a loan before adding another.';
            return;
        }
        custom.push({id: 'Loan ' + nextId++, inputs,
                     ...candidate(inputs.loan_amnt, payment.valueAsNumber, probability)});
        mode.value = 'custom';
        form.reset();
        renderPlan();
        el('plannerTab').click();
        window.scrollTo(0, 0);
    };
}
