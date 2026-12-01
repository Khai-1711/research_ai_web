import assert from 'node:assert/strict';
import test from 'node:test';
import { citationAuditText, nextSourceIds, uniqueHandle } from '../src/utils/roomState.ts';

test('nextSourceIds continues after the largest S<number> suffix', () => {
  assert.deepEqual(nextSourceIds([], 3), ['S1', 'S2', 'S3']);
  assert.deepEqual(nextSourceIds([{ id: 'S2' }, { id: 'S10' }, { id: 's7' }], 2), ['S11', 'S12']);
});

test('nextSourceIds ignores ids that do not match ^S\\d+$', () => {
  assert.deepEqual(
    nextSourceIds([{ id: 'S1' }, { id: 'user_excerpt' }, { id: 'SX9' }, { id: 'S12a' }], 1),
    ['S2']
  );
});

test('nextSourceIds never reuses the id of a deleted source', () => {
  const kept = [{ id: 'S1' }, { id: 'S3' }];
  assert.deepEqual(nextSourceIds(kept, 2), ['S4', 'S5']);
});

test('nextSourceIds returns [] for a count of 0 or less', () => {
  assert.deepEqual(nextSourceIds([{ id: 'S4' }], 0), []);
  assert.deepEqual(nextSourceIds([{ id: 'S4' }], -2), []);
});

test('uniqueHandle returns the handle unchanged when it is free', () => {
  assert.equal(uniqueHandle('Rủi_ro', []), 'Rủi_ro');
  assert.equal(uniqueHandle('Rủi_ro', ['Kỹ_thuật', 'rủi ro']), 'Rủi_ro');
});

test('uniqueHandle ignores case, surrounding spaces and a leading @ when comparing', () => {
  assert.equal(uniqueHandle('Kỹ_thuật', ['kỹ_thuật']), 'Kỹ_thuật_2');
  assert.equal(uniqueHandle('Kỹ_thuật', ['  @KỸ_THUẬT  ']), 'Kỹ_thuật_2');
});

test('uniqueHandle walks _2, _3 ... until it finds a free handle', () => {
  assert.equal(uniqueHandle('Risk', ['risk', 'Risk_2']), 'Risk_3');
  assert.equal(uniqueHandle('Risk', ['risk', 'risk_2', 'risk_3']), 'Risk_4');
});

test('citationAuditText counts the summary once and only AI messages', () => {
  const messages = [
    { senderType: 'system', content: 'Hồ sơ tài liệu [S1]' },
    { senderType: 'user', content: 'Câu hỏi nhắc [S9]' },
    { senderType: 'ai', content: 'Theo [S1] và [S2].' },
    { senderType: 'judge', content: 'Trọng tài trích [S7]' },
    { senderType: 'ai', content: 'Bổ sung [S3].' },
  ];
  assert.equal(
    citationAuditText(messages, 'Tóm tắt điều hành [S1].'),
    'Tóm tắt điều hành [S1].\nTheo [S1] và [S2].\nBổ sung [S3].'
  );
  assert.equal(citationAuditText(messages), 'Theo [S1] và [S2].\nBổ sung [S3].');
  assert.equal(citationAuditText([], ''), '');
});
