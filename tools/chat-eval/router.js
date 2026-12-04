// Route the questions of ask-router-v1 through the three arms of lab/prereg/router-r1.md.
// Usage: node tools/chat-eval/router.js <chat.js> <pack.json> <golden.jsonl> <split>  -> JSON on stdout
'use strict';
const fs = require('fs');
const path = require('path');
const [chatPath, packPath, goldenPath, split] = process.argv.slice(2);
const chat = require(path.resolve(chatPath));
const pack = JSON.parse(fs.readFileSync(packPath, 'utf8'));
const rows = fs.readFileSync(goldenPath, 'utf8').split('\n').filter(Boolean).map(JSON.parse)
  .filter((r) => r.split === split);
const out = [];
for (const r of rows) {
  const t0 = process.hrtime.bigint();
  const hybrid = chat.routeHybrid(r.q, pack);
  const ms = Number(process.hrtime.bigint() - t0) / 1e6;
  const rules = chat.routeRules(r.q, pack);
  const model = pack.router && pack.router.model;
  const alone = model ? chat.classify(r.q, model).intent : rules;
  out.push({ id: r.id, family: r.family, truth: r.intent, rules, hybrid: hybrid.intent, classifier: alone, ms });
}
console.log(JSON.stringify(out));
