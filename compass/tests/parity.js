// Prints the JS engine's route and top documents for each question read from stdin (one JSON array of strings).
const fs = require('fs');
const path = require('path');
const { createEngine } = require(path.join(__dirname, '..', 'engine.js'));
const ix = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'index.json'), 'utf8'));
const engine = createEngine(ix);
const questions = JSON.parse(fs.readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(questions.map(q => {
  const a = engine.respond(q);
  return { route: a.route, docs: a.docs.slice(0, 5), chunks: a.chunks.map(c => c.id), confidence: a.confidence };
})));
