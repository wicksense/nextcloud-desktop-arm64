// SPDX-License-Identifier: GPL-2.0-or-later
#include <openssl/crypto.h>
#include <openssl/evp.h>
#include <openssl/opensslv.h>
#include <sqlite3.h>
#include <zlib.h>
#include <array>
#include <cstring>
#include <iostream>

int main()
{
    if (OpenSSL_version_num() != OPENSSL_VERSION_NUMBER
        || sqlite3_libversion_number() != SQLITE_VERSION_NUMBER
        || std::strcmp(zlibVersion(), ZLIB_VERSION) != 0)
        return 1;
    const std::array<unsigned char, 32> expected = {
        0xba,0x78,0x16,0xbf,0x8f,0x01,0xcf,0xea,0x41,0x41,0x40,0xde,0x5d,0xae,0x22,0x23,
        0xb0,0x03,0x61,0xa3,0x96,0x17,0x7a,0x9c,0xb4,0x10,0xff,0x61,0xf2,0x00,0x15,0xad};
    std::array<unsigned char, EVP_MAX_MD_SIZE> hash{};
    unsigned int length = 0;
    if (EVP_Digest("abc", 3, hash.data(), &length, EVP_sha256(), nullptr) != 1
        || length != expected.size() || std::memcmp(hash.data(), expected.data(), length) != 0)
        return 2;
    sqlite3 *db = nullptr;
    if (sqlite3_open(":memory:", &db) != SQLITE_OK)
        return 3;
    const int result = sqlite3_exec(db, "CREATE TABLE probe(value TEXT); INSERT INTO probe VALUES('ARM64');", nullptr, nullptr, nullptr);
    sqlite3_close(db);
    if (result != SQLITE_OK)
        return 4;
    std::array<unsigned char, 100> compressed{}, plain{};
    uLongf size = compressed.size(), output = plain.size();
    if (compress(compressed.data(), &size, reinterpret_cast<const Bytef *>("abc"), 3) != Z_OK
        || uncompress(plain.data(), &output, compressed.data(), size) != Z_OK
        || output != 3 || std::memcmp(plain.data(), "abc", 3) != 0)
        return 5;
    std::cout << OpenSSL_version(OPENSSL_VERSION) << '\n'
              << "SQLite " << sqlite3_libversion() << "\nzlib " << zlibVersion()
              << "\nSHA-256, SQL and compression probes passed\n";
}
