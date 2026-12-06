# SPDX-License-Identifier: GPL-2.0-or-later
"""Independent format fixtures; actual C++ and AEAD behavior run in QtTest."""
import base64
import itertools
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
MARKER = b'fA=='


def decode(value):
    decoded = base64.b64decode(value + b'=' * (-len(value) % 4), validate=True)
    encoded = base64.b64encode(decoded)
    if value not in (encoded, encoded.rstrip(b'=')):
        raise ValueError('Noncanonical Base64')
    return decoded


def parse(record, private):
    def valid(parts, legacy):
        try:
            return (len(parts) == 2 or (private and len(parts) == 3)) and len(decode(parts[0])) >= 16 and len(decode(parts[1])) > 0 and (not legacy or len(decode(parts[1])) in (12, 16)) and all(decode(p) is not None for p in parts)
        except ValueError:
            return False
    if b'|' in record:
        parts = record.split(b'|')
        return parts if valid(parts, False) else []
    first = record.find(MARKER)
    if first < 0:
        return []
    candidates = []
    for start, width in itertools.product((first, first + 4), (16, 22, 24)):
        if record[start:start + 4] != MARKER:
            continue
        end = start + 4 + width
        if end > len(record):
            continue
        parts = [record[:start], record[start + 4:end]]
        if end != len(record):
            if not private or record[end:end + 4] != MARKER:
                continue
            parts.append(record[end + 4:])
        if valid(parts, True):
            candidates.append(parts)
    return candidates[0] if len(candidates) == 1 else []


class LegacyFormatTests(unittest.TestCase):
    def test_all_deterministic_historical_layouts_recover_exact_bytes(self):
        rows = json.loads((ROOT / 'tests/fixtures/legacy-historical-vectors.json').read_text())
        patch = (ROOT / 'patches/nextcloud/0005-legacy-cipher-boundaries.patch').read_text()
        self.assertEqual(len(rows), 8)
        for row in rows:
            for value in (row['cipher'], row['iv'], row['salt']):
                self.assertIn(value, patch)
            for legacy, padded, salted in itertools.product((False, True), repeat=3):
                raw = [base64.b64decode(row['cipher']), bytes.fromhex(row['iv'])]
                if salted:
                    raw.append(bytes.fromhex(row['salt']))
                fields = [base64.b64encode(v) for v in raw]
                if not padded:
                    fields = [v.rstrip(b'=') for v in fields]
                record = (MARKER if legacy else b'|').join(fields)
                with self.subTest(row=row['iv'], legacy=legacy, padded=padded, salted=salted):
                    self.assertEqual([decode(p) for p in parse(record, True)], raw)

    def test_16_byte_private_record_reproduces_prior_restriction(self):
        row = json.loads((ROOT / 'tests/fixtures/legacy-historical-vectors.json').read_text())[-1]
        record = MARKER.join([row['cipher'].encode(), base64.b64encode(bytes.fromhex(row['iv'])), base64.b64encode(bytes.fromhex(row['salt']))])
        original_parts = record.split(MARKER)
        self.assertEqual(len(original_parts), 3)  # Unambiguous in original upstream.
        self.assertEqual(len(decode(original_parts[1])), 16)
        self.assertNotEqual(len(decode(original_parts[1])), 12)  # Prior patch rejects it.
        self.assertEqual(parse(record, True), original_parts)

    def test_wrong_iv_lengths_corrupt_base64_and_mixed_delimiters_fail(self):
        cipher = b'sxd89tCx6vV1zkStTSwAx+kD2hk='
        for private in (False, True):
            for size in (0, 1, 11, 13, 15, 17, 32):
                self.assertEqual(parse(cipher + MARKER + base64.b64encode(b'x' * size), private), [])
            for record in (b'', MARKER * 4096, b'!' + cipher + MARKER + b'AAECAwQFBgcICQoL', cipher + b'|AAECAwQFBgcICQoL' + MARKER + b'!'):
                self.assertEqual(parse(record, private), [])

    def test_authentication_and_derivation_assertions_remain_in_native_tests(self):
        patch = (ROOT / 'patches/nextcloud/0005-legacy-cipher-boundaries.patch').read_text()
        for name in ('wrongPassphraseKey', 'wrongSaltKey', 'encrypted.size()', 'iv.size()', 'PKCS5_PBKDF2_HMAC', 'EVP_sha256()', 'EVP_sha1()',
                     'kdf == 2 ? 1024 : 600000', 'QCOMPARE(key.size(), 32)',
                     'QCOMPARE(wrongPassphraseKey.size(), 32)', 'QCOMPARE(wrongSaltKey.size(), 32)'):
            self.assertIn(name, patch)
        test_changes = patch.split('--- a/test/', 1)[1]
        self.assertIn('+#include <openssl/evp.h>', test_changes)
        self.assertNotRegex(test_changes, r'EncryptionHelper::(?:deprecatedSha1GeneratePassword|deprecatedGeneratePassword|generatePassword)\(')
        self.assertNotRegex(patch, r'(?m)^--- a/.*clientsideencryption\.h$')
        implementation = patch.split('--- a/test/', 1)[0]
        # Crypto remains in upstream; no changed OpenSSL/KDF/tag operation.
        self.assertNotRegex(implementation, r'(?m)^[+-][^+-].*(?:EVP_|PKCS5_|generateRandom\()')


if __name__ == '__main__':
    unittest.main()
