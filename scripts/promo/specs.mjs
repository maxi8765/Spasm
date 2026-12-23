// Build scripts/promo/specs.json: the content of every SPASM promo video, in English, with
// type labels translated for zh and hi. Long texts (write-ups) are translated in trans_<lang>.json.
import fs from 'fs';
import { createEngine, ENNEA, SEXTYPE } from '../../public/js/engine.js';
import { tr } from '../../public/js/i18n.js';
const R = (p) => JSON.parse(fs.readFileSync(new URL(p, import.meta.url)));
const names = R('../../public/data/names.json'), tables = R('../../public/data/tables.json');
const E = createEngine(names, tables);
const desc = (n, g) => { const d = R(`../../public/data/desc/${g}-${n[0].toUpperCase()}.json`)[n]; return Array.isArray(d) ? d[0] : d; };
const lab = (s) => ({ en: s, zh: tr(s, 'zh'), hi: tr(s, 'hi') });
const person = (n, g) => { const p = E.find(n, g); if (!p) throw new Error('missing ' + n + ' ' + g);
  return { name: p.n, gender: g, type: lab(ENNEA[p.e][0]), adv: lab(SEXTYPE[p.s][0]), advLine: lab(SEXTYPE[p.s][1]), typeLine: lab(ENNEA[p.e][1]) }; };
const specs = [];
for (const it of R('../../public/promo/queue.json').items)
  specs.push({ id: 'spasm-' + it.name.toLowerCase(), kind: 'name', ...person(it.name, it.gender), desc: desc(it.name, it.gender) });
for (const c of R('./couples_v2.json'))
  specs.push({ id: c.file, kind: 'couple', a: person(c.a, 'F'), b: person(c.b, 'M'), couple: c.couple, bedroom: c.bedroom, text: c.text.replace('copule', 'couple') });
const cup = [
  [['Amy', 'Lily', 'Cherry', 'Bianca', 'Carmen', 'Anna', 'Leo', 'Aaron', 'Austin', 'Christopher', 'Calvin', 'Carlos'], ['Grace', 'Abigail', 'Belinda', 'Betty', 'April', 'Agnes', 'Bob', 'Barry', 'Bruce', 'Bill', 'Benjamin', 'Brett']],
  [['Daisy', 'Gemma', 'Heidi', 'Imogen', 'Ivy', 'Felicity', 'Danny', 'Dominic', 'Hugo', 'Julian', 'Dexter', 'Enzo'], ['Eleanor', 'Helen', 'Janet', 'Megan', 'Mabel', 'Matilda', 'Dean', 'Doug', 'Graham', 'Isaac', 'Jacob', 'Josh']],
  [['Erica', 'Esther', 'Gwen', 'Iris', 'Isla', 'Ivy', 'Dexter', 'Hudson', 'Kent', 'Laurence', 'Gina', 'Daphne'], ['India', 'Isabel', 'Joy', 'Margaret', 'Judith', 'Mavis', 'Dennis', 'Gabriel', 'Glenn', 'Jackson', 'Lincoln', 'Grant']],
];
cup.forEach(([x, h], i) => specs.push({ id: 'spasm-play-cupboard' + (i ? '-' + (i + 1) : ''), kind: 'cupboard', explorer: x, homebody: h,
  labels: { explorer: lab('The Explorer'), homebody: lab('The Homebody'), explorerLine: lab(SEXTYPE[5][1]), homebodyLine: lab(SEXTYPE[1][1]) } }));
const trios = {
  zh: [[['Grace', 'F'], ['Kevin', 'M'], ['Coco', 'F']], [['Lily', 'F'], ['Jason', 'M'], ['Vivian', 'F']], [['Cherry', 'F'], ['Eric', 'M'], ['Tiffany', 'F']], [['Amy', 'F'], ['Leo', 'M'], ['Jack', 'M']]],
  hi: [[['Meera', 'F'], ['Rohan', 'M'], ['Maya', 'F']], [['Asha', 'F'], ['Dev', 'M'], ['Tara', 'F']], [['Anika', 'F'], ['Nikhil', 'M'], ['Kiran', 'F']], [['Sita', 'F'], ['Ravi', 'M'], ['Raj', 'M']]],
};
for (const lang of ['zh', 'hi']) trios[lang].forEach((t, i) => specs.push({ id: `spasm-${lang === 'zh' ? 'english-name' : 'baby-name'}-${lang}${i ? '-' + (i + 1) : ''}`, kind: 'picker', only: lang,
  people: t.map(([n, g]) => ({ ...person(n, g), desc: desc(n, g) })) }));
fs.writeFileSync(new URL('./specs.json', import.meta.url), JSON.stringify(specs, null, 1));
console.log(specs.length, 'specs');
