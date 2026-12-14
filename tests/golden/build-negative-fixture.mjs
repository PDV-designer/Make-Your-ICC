// Builds fixtures/synthetic-multiselect-negative.json.
//
// None of the copied fixtures has a multi-select choice whose minimum is below 0, so this project adds
// some. It reuses the settings of fixture-multi.json and replaces the point types and rows with the
// cases from tests/multiselect-negative.mjs and tests/load-matches-clicks.mjs on the fix branches:
// plain, multiplied, requirement-gated, expression and discounted scores on counters that run from -3
// to 3, and one point type that cannot go under 0.
//
// Run from the repository root: node tests/golden/build-negative-fixture.mjs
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

const out = path.join(fixturesDir, 'synthetic-multiselect-negative.json');
fs.writeFileSync(out, JSON.stringify(project, null, 2) + '\n');
console.log(`Wrote ${path.relative(process.cwd(), out)}`);
