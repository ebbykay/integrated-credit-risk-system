// Answers use the active batch and the same optimiser as the funding table.
const dollars = new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'});

function selection(loans, mask) {
    const names = loans.filter((loan, i) => mask & (1 << i)).map(loan => loan.id);
    return names.length ? new Intl.ListFormat('en-US').format(names) : 'no loans';
}

function valueComparison(value, reference) {
    const delta = value - reference;
    const amount = dollars.format(value);
    if (Math.abs(delta) < 0.005) return 'Estimated net value is effectively unchanged at ' + amount + '.';
    const direction = delta > 0 ? ' above' : ' below';
    return 'Estimated net value is ' + amount + ', ' + dollars.format(Math.abs(delta)) +
        direction + ' the current plan.';
}

function describePlan(loans, plan) {
    return 'The plan selects ' + selection(loans, plan.mask) + '. It uses ' +
        dollars.format(plan.capital) + ' in capital, with ' + dollars.format(plan.loss) +
        ' in expected loss and ' + dollars.format(plan.value) + ' in estimated net value over 36 months.';
}

function explainLoan(context, index) {
    const {loans, budget, limit, plan} = context;
    const loan = loans[index];
    if (!loan) return 'Choose an application ID from the current funding table.';
    const over = [];
    if (loan.principal > budget) over.push('the capital budget by ' + dollars.format(loan.principal - budget));
    if (loan.loss > limit) over.push('the expected-loss limit by ' + dollars.format(loan.loss - limit));
    const reasons = [];
    if (over.length) reasons.push('On its own, ' + loan.id + ' exceeds ' + over.join(' and ') + '.');
    if (loan.value <= 0) {
        reasons.push(loan.id + ' has an estimated net value of ' + dollars.format(loan.value) +
            '. Only loans with positive estimated value can improve the plan.');
    }
    if (reasons.length) return reasons.join(' ');

    const selected = Boolean(plan.mask & (1 << index));
    const alternative = optimise(loans, budget, limit, selected ? {exclude: index} : {include: index});
    const verdict = selected ? ' is selected. ' : ' fits both limits on its own. ';
    const change = selected ? 'Without ' : 'With ';
    const alternativeText = alternative.mask
        ? 'the best mix is ' + selection(loans, alternative.mask) + '. '
        : 'no remaining loan adds value within both limits. ';
    return loan.id + verdict + change + loan.id + ', ' + alternativeText +
        valueComparison(alternative.value, plan.value);
}

function previewLimits(context, budget, limit) {
    const {loans, plan} = context;
    const preview = optimise(loans, budget, limit);
    const terms = 'With a budget of ' + dollars.format(budget) + ' and a loss limit of ' +
        dollars.format(limit) + ', the preview selects ' + selection(loans, preview.mask) + '. ';
    return terms + 'It uses ' + dollars.format(preview.capital) + ' in capital with ' +
        dollars.format(preview.loss) + ' in expected loss. ' + valueComparison(preview.value, plan.value);
}

function answerQuestion(context, question) {
    const {loans, plan} = context;
    const text = question.trim().toLowerCase().replace(/[?!.]$/, '').replace(/\s+/g, ' ');
    if (/^(?:summari[sz]e|explain|show)(?: the| my| this)? (?:plan|batch|portfolio)$/.test(text) ||
        /^(?:which|what) loans (?:are|were) (?:selected|funded)$/.test(text)) {
        return describePlan(loans, plan);
    }
    if (/^(?:which loan has the highest risk|highest risk|riskiest loan)$/.test(text)) {
        const highest = Math.max(...loans.map(loan => loan.probability));
        const ids = loans.filter(loan => loan.probability === highest).map(loan => loan.id);
        return 'The highest estimated charge-off probability is ' + (100 * highest).toFixed(2) +
            '% for ' + ids.join(', ') + '. Expected dollar loss also depends on the loan amount.';
    }
    const why = text.match(/^(?:explain|why(?: was| is| wasn't| isn't| not| exclude| include)?)? ?(loan|demo) #?(\d+)(?: (?:not )?(?:selected|included|excluded|funded|left out|rejected))?$/);
    if (why) {
        const id = why[1] + ' ' + why[2];
        return explainLoan(context, loans.findIndex(loan => loan.id.toLowerCase() === id));
    }

    // Only explicit dollar amounts are previews. Never infer an amount from a percentage or delta.
    const changes = text.replace(/^what if (?:the |my )?/, '').split(' and ');
    const proposed = {};
    for (const clause of changes) {
        const match = clause.match(/^(?:the |my )?(?:capital |expected )?(budget|loss limit|loss cap)(?: is| was| were| of| =| drops to| rises to)? \$?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?$/);
        if (!match) return 'Try “Explain the plan”, “Why Demo 1?” or “What if the loss limit is $600?” Use amounts in USD.';
        const key = match[1] === 'budget' ? 'budget' : 'limit';
        const amount = Number(match[2].replaceAll(',', '') + '.' + (match[3] || '00'));
        if (key in proposed || amount > 1e9) return 'Give each limit once, between $0 and $1,000,000,000.';
        proposed[key] = amount;
    }
    return previewLimits(context, proposed.budget ?? context.budget, proposed.limit ?? context.limit);
}

function setupAssistant() {
    const panel = el('assistant');
    const input = el('question');
    const output = el('reply');
    const prompts = el('prompts');
    let context;

    function ask(question) {
        if (!context) return;
        input.value = question;
        output.textContent = answerQuestion(context, question);
        output.hidden = false;
    }
    el('askPlan').onsubmit = event => {
        event.preventDefault();
        ask(input.value);
    };
    input.oninput = () => output.hidden = true;

    function update(next) {
        context = next;
        panel.hidden = !context;
        input.value = '';
        output.textContent = '';
        output.hidden = true;
        prompts.replaceChildren();
        if (!context) return;
        const otherLimit = dollars.format(context.limit > 0 ? Math.floor(context.limit * 50) / 100 : context.budget * 0.1);
        const questions = ['Explain the plan', 'Why ' + context.loans[0].id + '?',
            'Which loan has the highest risk?', 'What if the loss limit is ' + otherLimit + '?'];
        for (const question of questions) {
            const button = document.createElement('button');
            button.type = 'button';
            button.textContent = question;
            button.onclick = () => ask(question);
            prompts.append(button);
        }
    }
    function explain(loan) {
        ask('Why ' + loan.id + '?');
        output.focus({preventScroll:true});
        panel.scrollIntoView({block:'nearest'});
    }
    return {update, explain};
}
