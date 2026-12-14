// Builds the synthetic fixtures in fixtures/. Both reuse the settings of fixture-multi.json and replace
// its point types and rows.
//
// synthetic-multiselect-negative.json: none of the copied fixtures has a multi-select choice whose
// minimum is below 0, so this project adds some. Its cases come from tests/multiselect-negative.mjs and
// tests/load-matches-clicks.mjs on the fix branches: plain, multiplied, requirement-gated, expression
// and discounted scores on counters that run from -3 to 3, and one point type that cannot go under 0.
//
// synthetic-modify-points-zero-limit.json and synthetic-modify-points-mixed.json: none of the copied
// fixtures uses the functions that multiply, divide or set a point type. The first project does each of
// them to a point type that cannot go under 0 (pz), with choices that cost pz, so that deselecting a
// multiply, divide or set can leave pz at exactly 0 or below it. The second does them to an ordinary
// point type (po), and to pz and po together, including a multiply by another point type (pf).
//
// Run from the repository root: node tests/golden/build-synthetic-fixtures.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fixturesDir } from './lib.mjs';

const base = JSON.parse(fs.readFileSync(path.join(fixturesDir, 'fixture-multi.json'), 'utf8'));

const point = (id, start, extra = {}) => ({ id, name: id, startingSum: start, initValue: start, activatedId: '', beforeText: `${id}:`, afterText: '', category: -1, plussOrMinusAdded: true, ...extra });
let scoreCount = 0;
const score = (pointId, value, extra = {}) => ({ idx: `s-${++scoreCount}`, id: pointId, value, type: '', requireds: [], beforeText: 'Cost:', afterText: 'points', showScore: true, ...extra });
const req = (fields) => ({ required: true, requireds: [], orRequired: [], id: '', reqId: '', reqId1: '', reqId2: '', reqId3: '', reqPoints: 0, showRequired: false, beforeText: '', afterText: '', ...fields });
const needsChoice = (id) => ({ requireds: [req({ type: 'id', reqId: id })] });
// operator '2' is "greater than or equal", '4' is "less than or equal".
const needsPoints = (pointId, operator, n) => ({ requireds: [req({ type: 'points', reqId: pointId, cmpType: 0, operator, reqPoints: n })] });
const choice = (id, title, scores, extra = {}) => ({
    id, title, text: '', debugTitle: '', image: '', template: 1, objectWidth: '', isActive: false,
    multipleUseVariable: 0, selectedThisManyTimesProp: 0, requireds: [], addons: [], scores, groups: [], objectDesignGroups: [],
    ...extra,
});
const multi = (id, title, scores, extra = {}) => choice(id, title, scores, {
    isSelectableMultiple: true, isMultipleUseVariable: true, numMultipleTimesMinus: -3, numMultipleTimesPluss: 3, initMultipleTimesMinus: -3, ...extra,
});
const row = (id, title, objects) => ({ ...base.rows[0], id, title, objects: objects.map((o, i) => ({ ...o, index: i })), requireds: [], allowedChoices: 0, currentChoices: 0 });

const project = {
    ...base,
    pointTypes: [point('pt', 100), point('pt2', 0), point('pt3', 20, { belowZeroNotAllowed: true }), point('pt4', 25)],
    rows: [
        row('row-neg', 'Multi-select choices from -3 to 3', [
            multi('A1', 'Plain score', [score('pt', 10)]),
            multi('A2', 'Multiplied score', [score('pt', 10, { multiplyByTimes: true })]),
            multi('A3', 'Score that requires B', [score('pt', 10, needsChoice('B'))]),
            multi('A4', 'Score that requires pt to be 105 or less', [score('pt', 10, needsPoints('pt', '4', 105))]),
            multi('A5', 'Score with the expression {pt2} + 10', [score('pt', 10, { useExpression: true, expValue: '{pt2} + 10' })]),
            multi('A6', 'Multiplied score in pt4 that requires pt4 to be 10 or more', [score('pt4', 10, { ...needsPoints('pt4', '2', 10), multiplyByTimes: true })]),
            multi('A7', 'Score in pt3, which cannot go under 0, that requires B', [score('pt3', 10, needsChoice('B'))]),
        ]),
        row('row-plain', 'Ordinary choices', [
            choice('B', 'Adds 5 to pt2', [score('pt2', -5)]),
            choice('C', 'Discounts A1 by 5', [], { discountOther: true, isDisChoices: true, discountChoices: ['A1'], discountOperator: '1', discountValue: 5 }),
            choice('D', 'Costs 25 pt3 and 10 pt4', [score('pt3', 25), score('pt4', 10)]),
        ]),
    ],
};

const write = (name, data) => {
    const out = path.join(fixturesDir, name);
    fs.writeFileSync(out, JSON.stringify(data, null, 2) + '\n');
    console.log(`Wrote ${path.relative(process.cwd(), out)}`);
};
write('synthetic-multiselect-negative.json', project);

// Each modify choice changes both listed point types, or only one, as its title says.
const multiply = (types, by, extra = {}) => ({ multiplyPointtypeIsOn: true, pointTypeToMultiply: types, multiplyWithThis: by, ...extra });
const divide = (types, by) => ({ dividePointtypeIsOn: true, pointTypeToDivide: types, divideWithThis: by });
const set = (types, expression) => ({ setPointtypeIsOn: true, pointTypeToSet: types, setWithThis: expression });

// Only the point type that cannot go under 0, with few choices, so that the random sequences often
// deselect a multiply, divide or set when the result would be exactly 0 or below it.
const modifyZero = {
    ...base,
    pointTypes: [point('pz', 10, { belowZeroNotAllowed: true })],
    rows: [
        row('row-modify', 'Choices that multiply, divide or set pz, which cannot go under 0', [
            choice('MZ', 'Multiplies pz by 2', [], multiply(['pz'], 2)),
            choice('DZ', 'Divides pz by 2', [], divide(['pz'], 2)),
            choice('SZ', 'Sets pz to {pz} + 5', [], set(['pz'], '{pz} + 5')),
        ]),
        row('row-costs', 'Choices that cost pz', [
            choice('KZ10', 'Costs 10 pz', [score('pz', 10)]),
            choice('KZ5', 'Costs 5 pz', [score('pz', 5)]),
        ]),
    ],
};
write('synthetic-modify-points-zero-limit.json', modifyZero);

// An ordinary point type, choices that change it and the limited one together, and a point type used
// as the multiplier.
const modifyMixed = {
    ...base,
    pointTypes: [point('pz', 10, { belowZeroNotAllowed: true }), point('po', 10), point('pf', 3)],
    rows: [
        row('row-modify', 'Choices that multiply, divide or set a point type', [
            choice('MZ', 'Multiplies pz by 2', [], multiply(['pz'], 2)),
            choice('MO', 'Multiplies po by 2', [], multiply(['po'], 2)),
            choice('MF', 'Multiplies pz and po by pf', [], multiply(['pz', 'po'], 'pf', { multiplyPointtypeIsId: true })),
            choice('DO', 'Divides po by 2', [], divide(['po'], 2)),
            choice('SO', 'Sets po to 4', [], set(['po'], '4')),
            choice('SB', 'Sets pz and po to {pf} * 2', [], set(['pz', 'po'], '{pf} * 2')),
        ]),
        row('row-costs', 'Choices that cost or give points', [
            choice('KZ10', 'Costs 10 pz', [score('pz', 10)]),
            choice('KO10', 'Costs 10 po', [score('po', 10)]),
            choice('GF', 'Gives 1 pf', [score('pf', -1)]),
        ]),
    ],
};
write('synthetic-modify-points-mixed.json', modifyMixed);
