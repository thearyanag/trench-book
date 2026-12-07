import { test } from 'node:test';
import assert from 'node:assert/strict';
import { allowedFile, authenticated } from '../src/policy.mjs';

test('private files are scoped to application state, excluding traversal and arbitrary code', () => {
  for (const path of ['.cache/credentials/fomo-session.json', '.cache/wraps/wrap-test.json',
    'web/assets/profiles/photo.png', '.cache/video-exports/id/film.mp4']) assert.equal(allowedFile(path), true);
  for (const path of ['.env.local', '../.env.local', '/.env.local', '.cache/../.env.local', '.git/config', 'web/app.js',
    '.cache//wraps/a.json', '.cache/video-exports/id/render.log', '.cache/credentials/other.json']) {
    assert.equal(allowedFile(path), false, path);
  }
});

test('preview authorization rejects missing, malformed, wrong and oversized credentials', async () => {
  const header = 'Basic ' + btoa('baglore:test-password');
  assert.equal(await authenticated(header, 'test-password'), true);
  for (const bad of [null, '', 'Bearer test-password', 'Basic invalid', header + 'x', 'x'.repeat(513)]) {
    assert.equal(await authenticated(bad, 'test-password'), false);
  }
  assert.equal(await authenticated(header, ''), false);
  assert.equal(await authenticated(header, 'different-password'), false);
});
