#!/usr/bin/env node
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const zlib = require('node:zlib');

const ROOT = path.resolve(__dirname, '..');
const DIR = path.join(ROOT, 'conversion-tests', '20261213-standalone');
const manifest = JSON.parse(fs.readFileSync(path.join(DIR, 'index.json'), 'utf8'));
const release = JSON.parse(fs.readFileSync(path.join(DIR, 'release-manifest.json'), 'utf8'));
const parts = manifest.races[0].fileParts;
assert.ok(Array.isArray(parts) && parts.length > 0, 'fileParts must exist');
assert.equal(parts.length, release.archive.parts.length);

const buffers = parts.map((name, i) => {
  const bytes = fs.readFileSync(path.join(DIR, 'parts', name));
  const record = release.archive.parts[i];
  assert.equal(record.fileName, name);
  assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'), record.sha256);
  const gitHeader = Buffer.from(`blob ${bytes.length}\0`, 'utf8');
  const gitSha = crypto.createHash('sha1').update(Buffer.concat([gitHeader, bytes])).digest('hex');
  assert.equal(gitSha, record.gitBlobSha1);
  return bytes;
});
const joined = Buffer.concat(buffers);
const joinedText = joined.toString('utf8');
assert.ok(/^[A-Za-z0-9+/=]+$/.test(joinedText), 'joined payload must be Base64 text');
const gzipBytes = Buffer.from(joinedText, 'base64');
assert.equal(crypto.createHash('sha256').update(gzipBytes).digest('hex'), release.archive.gzipSha256);
const jsonBytes = zlib.gunzipSync(gzipBytes);
assert.equal(crypto.createHash('sha256').update(jsonBytes).digest('hex'), release.archive.jsonSha256);
const batch = JSON.parse(jsonBytes.toString('utf8'));

assert.equal(batch.races.length, manifest.races.length);
assert.equal(batch.races.length, release.raceCount);
assert.equal(batch.races.reduce((n, r) => n + r.horses.length, 0), release.horseCount);

for (const entry of manifest.races) {
  const raceData = batch.races.find(x => x.race.id === entry.id);
  assert.ok(raceData, `missing race ${entry.id}`);
  assert.equal(raceData.horses.length, entry.horseCount);
  assert.equal(raceData.race.fieldSize, entry.horseCount);
  assert.equal(raceData.race.date, entry.date);
  assert.equal(raceData.race.venue, entry.venue);
  assert.equal(raceData.race.raceNumber, entry.raceNo);
  const nums = raceData.horses.map(h => h.horseNumber);
  assert.deepEqual(nums, Array.from({length: entry.horseCount}, (_, i) => i + 1));
  for (const horse of raceData.horses) {
    assert.ok(horse.horseName);
    assert.equal(horse.recentRuns.length, 3);
    assert.ok(horse.dataTabs.detail.overall.length >= 3);
    assert.ok(Array.isArray(horse.sourceRaw.dataBlock.rows));
    assert.ok(horse.comments.current);
  }
}

// Exercise the unchanged renderer from the repository.
global.window = global;
require(path.join(ROOT, 'structured-renderer.js'));
assert.ok(global.KidoStructuredRenderer?.renderRace);
for (const raceData of batch.races) {
  const html = global.KidoStructuredRenderer.renderRace(raceData, {applyTargetColors: true});
  assert.ok(html.includes('data-kido-structured-renderer="true"'));
  assert.equal((html.match(/class="horse-card"/g) || []).length, raceData.horses.length);
  assert.ok(html.includes('条件別'));
  assert.ok(html.includes('距離・コース'));
  const colorValues = [];
  const collectColors = value => {
    if (Array.isArray(value)) return value.forEach(collectColors);
    if (!value || typeof value !== 'object') return;
    if (typeof value.backgroundColor === 'string') colorValues.push(value.backgroundColor);
    if (typeof value.textColor === 'string') colorValues.push(value.textColor);
    Object.values(value).forEach(collectColors);
  };
  raceData.horses.forEach(h => {
    collectColors(h.sourceStyles);
    collectColors(h.pedigree?.sourceStyles);
  });
  assert.ok(colorValues.length > 0, 'Excel source styles must be retained');
  assert.ok(colorValues.some(c => html.toUpperCase().includes(c.toUpperCase())), 'renderer must emit Excel source colors');
}
console.log(`PASS: ${batch.races.length} races / ${release.horseCount} horses; part hashes, Git blob SHA, Base64, gzip, JSON, manifest, identities and renderer output.`);
