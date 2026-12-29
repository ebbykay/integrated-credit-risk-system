// Search in whole cents. The optimal value cannot decrease as the loss cap rises.
function seekLimit(loans, budget, limit, retain) {
    if (!Number.isInteger(retain) || retain < 1 || retain > 100) {
        throw new RangeError('Choose a whole percentage from 1 to 100.');
    }
    const current = optimise(loans, budget, limit);
    const target = current.value * (retain / 100);
    if (!current.mask) return {current, proposed: current, cap: limit, target, trials: 0};

    let lower = 0;
    let upper = Math.min(Math.round(limit * 100), Math.ceil(current.loss * 100));
    let trials = 0;
    while (lower < upper) {
        const middle = Math.floor((lower + upper) / 2);
        const trial = optimise(loans, budget, middle / 100);
        trials++;
        if (trial.value >= target) upper = middle;
        else lower = middle + 1;
    }
    const cap = upper / 100;
    const proposed = optimise(loans, budget, cap);
    if (cap > limit || proposed.loss > cap || proposed.capital > budget || proposed.value < target) {
        throw new Error('The proposed plan failed its constraint checks.');
    }
    const below = upper > 0 ? optimise(loans, budget, (upper - 1) / 100) : null;
    if (below && below.value >= target) {
        throw new Error('The proposed limit failed its minimum check.');
    }
    return {current, proposed, cap, target, below, trials: trials + (below ? 2 : 1)};
}

function runReview(model, context, retain) {
    const {loans, budget, limit, plan, isDemo} = context;
    const scored = loans.map(loan => {
        const probability = score(model, loan.inputs);
        return {id: loan.id, ...candidate(loan.inputs.loan_amnt, loan.instalment, probability)};
    });
    const result = seekLimit(scored, budget, limit, retain);
    if (result.current.mask !== plan.mask || result.current.value !== plan.value ||
        result.current.loss !== plan.loss || result.current.capital !== plan.capital) {
        throw new Error('The recalculated batch differs from the planner. Check the applications.');
    }
    return {...result, loans: scored, budget, limit, retain, isDemo, time: new Date().toISOString()};
}

function reviewSummary(review) {
    const {current, proposed, cap, limit} = review;
    if (!current.mask) return 'No positive-value loan fits the current limits. There is no funded plan to compare.';
    if (proposed.mask === current.mask) {
        return cap === limit ? 'The current limit is already the lowest that meets the goal.'
            : 'The limit can fall to ' + dollars.format(cap) +
              ' with the same loans. Estimated loss stays the same.';
    }
    return 'The proposed mix reduces expected loss by ' + dollars.format(current.loss - proposed.loss) +
        ' and retains ' + (100 * proposed.value / current.value).toFixed(2) +
        '% of estimated net value. ' + valueComparison(proposed.value, current.value);
}

function reviewTable(review) {
    const {current, proposed, loans, limit, cap} = review;
    const rows = [
        ['Loss limit', dollars.format(limit), dollars.format(cap)],
        ['Loans', selection(loans, current.mask), selection(loans, proposed.mask)],
        ['Capital used', dollars.format(current.capital), dollars.format(proposed.capital)],
        ['Expected loss', dollars.format(current.loss), dollars.format(proposed.loss)],
        ['Estimated net value', dollars.format(current.value), dollars.format(proposed.value)]
    ];
    const table = document.createElement('table');
    const header = table.createTHead().insertRow();
    for (const title of ['Measure', 'Original', 'Proposed']) {
        const th = document.createElement('th');
        th.textContent = title;
        header.append(th);
    }
    const body = table.createTBody();
    for (const values of rows) {
        const row = body.insertRow();
        for (const value of values) row.insertCell().textContent = value;
    }
    return table;
}

function reviewDocument(review) {
    const doc = document.implementation.createHTMLDocument('Portfolio risk review');
    const style = doc.createElement('style');
    style.textContent = `
        body{font:16px/1.5 system-ui;color:#153246;max-width:920px;margin:4% auto;padding:0 4%}
        h1,h2{line-height:1.2}h2{font-size:19px;margin-top:28px}
        table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums}
        th,td{padding:8px;border-bottom:1px solid #d4dfe5;text-align:right;vertical-align:top}
        th:first-child,td:first-child{text-align:left}th{background:#eef6f4;color:#006753}
        tr{break-inside:avoid}small{color:#526875}
        @media screen and (max-width:600px){table{font-size:12px}td,th{padding:5px 2px;overflow-wrap:anywhere}table{table-layout:fixed}}
        @media print{body{font-size:12px;margin:0;padding:0}td,th{padding:5px;font-size:11px}}
    `;
    doc.head.append(style);
    const charset = doc.createElement('meta');
    charset.setAttribute('charset', 'utf-8');
    doc.head.prepend(charset);
    const viewport = doc.createElement('meta');
    viewport.name = 'viewport';
    viewport.content = 'width=device-width, initial-scale=1';
    doc.head.append(viewport);
    function add(tag, text) {
        const node = doc.createElement(tag);
        node.textContent = text;
        doc.body.append(node);
    }
    const timestamp = new Date(review.time).toUTCString();
    add('small', (review.isDemo ? 'Synthetic example' : 'Custom batch') + ' · USD · ' + timestamp);
    add('h1', 'Portfolio risk review');
    add('p', 'Find the lowest expected-loss limit that retains at least ' + review.retain +
        '% of the original estimated net value (' + dollars.format(review.target) +
        ') within a capital budget of ' + dollars.format(review.budget) + '.');
    add('p', reviewSummary(review));
    if (review.below) {
        add('p', 'At a limit one cent lower, the best available mix retains ' +
            (100 * review.below.value / review.current.value).toFixed(2) +
            '% of the original estimated net value. The comparison uses unrounded figures.');
    }
    doc.body.append(reviewTable(review));
    add('h2', 'Application review');
    const table = doc.createElement('table');
    const header = table.createTHead().insertRow();
    for (const label of ['Loan', 'Principal', 'Charge-off risk', 'Expected loss', 'Proposed mix']) {
        const th = doc.createElement('th');
        th.textContent = label;
        header.append(th);
    }
    const body = table.createTBody();
    review.loans.forEach((loan, i) => {
        const row = body.insertRow();
        const status = review.proposed.mask & (1 << i) ? 'Selected' : 'Excluded';
        for (const text of [loan.id, dollars.format(loan.principal), format('rate', loan.probability),
                            dollars.format(loan.loss), status]) row.insertCell().textContent = text;
    });
    doc.body.append(table);
    add('h2', 'How to interpret the results');
    add('p', 'Research simulation for human review. The calibrated XGBoost model used historical US LendingClub data and underestimated charge-offs in the 2015 test cohort. ' + selectionNote() + ' Ghanaian use requires local validation.');
    add('p', 'Each whole loan assumes 36 equal payments, a 10% term cost and 60% loss of principal on charge-off. The optimiser uses unrounded estimates and tests limits in cents. Net value is an estimate over the full term.');
    return '<!doctype html>\n' + doc.documentElement.outerHTML;
}

function setupReview(model) {
    const panel = el('reviewPanel');
    const form = el('reviewForm');
    const output = el('reviewOutput');
    const apply = el('applyLimit');
    const notice = el('reviewNotice');
    let context;
    let review;

    function reset() {
        review = null;
        output.hidden = true;
        notice.textContent = '';
        el('comparisonTable').replaceChildren();
    }

    form.oninput = reset;
    form.onsubmit = event => {
        event.preventDefault();
        reset();
        if (!context) return;
        try {
            review = runReview(model, context, el('retain').valueAsNumber);
        } catch (error) {
            notice.textContent = error.message;
            return;
        }
        notice.textContent = reviewSummary(review);
        el('comparisonTable').append(reviewTable(review));
        if (review.below) {
            const check = document.createElement('p');
            check.textContent = 'A limit of ' + dollars.format(review.cap - 0.01) +
                ' would retain only ' + (100 * review.below.value / review.current.value).toFixed(2) +
                '% of the original estimated net value.';
            el('comparisonTable').append(check);
        }
        el('reviewTrace').textContent = review.loans.length + (review.loans.length === 1 ? ' loan scored · ' : ' loans scored · ') +
            review.trials + ' limit checks · ' + dollars.format(review.budget) + ' budget';
        apply.hidden = review.cap >= review.limit;
        apply.textContent = 'Use ' + dollars.format(review.cap) + ' limit';
        output.hidden = false;
    };

    function setCap(cap) {
        el('lossCap').value = cap.toFixed(2);
        el('lossCap').dispatchEvent(new Event('input', {bubbles: true}));
    }
    apply.onclick = () => {
        if (!review || review.cap >= review.limit) return;
        const {cap, limit} = review;
        setCap(cap);
        notice.textContent = 'Planner updated to ' + dollars.format(cap) + '.';
        const undo = document.createElement('button');
        undo.type = 'button';
        undo.textContent = 'Restore ' + dollars.format(limit);
        undo.onclick = () => setCap(limit);
        notice.append(' ', undo);
    };
    el('saveReview').onclick = () => {
        if (!review) return;
        const blob = new Blob([reviewDocument(review)], {type: 'text/html;charset=utf-8'});
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = 'portfolio-review-' + review.time.slice(0, 19).replaceAll(':', '-') + '.html';
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    };
    return next => {
        context = next;
        reset();
        panel.hidden = !next;
    };
}
