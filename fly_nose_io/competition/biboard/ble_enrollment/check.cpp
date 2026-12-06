// Native, offline test endpoint. Test key and challenge are deliberately public fixtures.
#ifdef NDEBUG
#error Tests require assertions
#endif
#include "pair.h"
#include "../../../scanner/src/enrollment.h"
#include <openssl/evp.h>
#include <openssl/hmac.h>
#include <cassert>
#include <algorithm>
#include <cstdio>
#include <iostream>
#include <string>

using scentpair::Result;

static bool decode(const std::string& s, uint8_t* out, size_t size) {
    if (s.size() != 2*size) return false;
    for (size_t i=0; i<size; ++i) {
        unsigned byte;
        if (std::sscanf(s.substr(2*i,2).c_str(), "%02x", &byte) != 1) return false;
        out[i] = byte;
    }
    return true;
}
int main() {
    uint8_t key[32], nonce[16], zero[32]{}, exhausted[3]{};
    for (unsigned i=0; i<32; ++i) key[i] = i;
    for (unsigned i=0; i<16; ++i) nonce[i] = i+5;
    auto mac = [&](const uint8_t *p, size_t n, uint8_t *out) {
        return HMAC(EVP_sha256(), key, sizeof(key), p, n, out, nullptr) != nullptr;
    };
    auto sha = [](const uint8_t *p, size_t n, uint8_t *out) {
        return EVP_Digest(p,n,out,nullptr,EVP_sha256(),nullptr) == 1;
    };
    assert(!scentpair::selectChannels(zero, exhausted));
    scentpair::Pair first;
    assert(!scentpair::makePair(zero, first, sha));
    zero[8]=1;
    assert(!scentpair::makePair(zero, first, sha));
    zero[24]=1;
    assert(!scentpair::makePair(zero, first, sha));

    std::string a,b,c;
    while (std::cin >> a >> b >> c) {
        uint8_t f[3][17];
        assert(decode(a,f[0],17) && decode(b,f[1],17) && decode(c,f[2],17));
        scentpair::Transaction tx;
        scentpair::Pair p;
        auto write = [&](int i) { return tx.write(f[i],17,nonce,p,mac,sha); };
        auto stage = [&]() { assert(write(0)==Result::staged); assert(write(1)==Result::staged); };
        assert(write(1)==Result::invalid);
        stage();
        tx.reset(); // disconnect before commit
        assert(write(2)==Result::invalid);
        stage();
        f[2][1]^=1;
        assert(write(2)==Result::unauthenticated);
        f[2][1]^=1;
        assert(write(2)==Result::invalid);
        stage();
        nonce[0]^=1;
        assert(write(2)==Result::unauthenticated);
        nonce[0]^=1;
        std::swap_ranges(f[0]+1,f[0]+17,f[1]+1);
        stage(); assert(write(2)==Result::unauthenticated);
        std::swap_ranges(f[0]+1,f[0]+17,f[1]+1);
        stage(); assert(write(2)==Result::verified);

        scentpair::Registry slots;
        assert(!slots.active() && slots.install(p));
        slots.freeze();
        assert(!slots.install(first));
        assert(!std::strcmp(slots.active()->uuid[0],p.uuid[0]));
        Selector ids[2]{};
        for (int i=0;i<2;++i) assert(parse_selector(p.uuid[i],ids[i]));
        for (int i=0;i<2;++i) {
            uint8_t ad[18]{17,7};
            for (int j=0;j<16;++j) ad[2+j] = f[i][16-j];
            assert(enrolled_service(ad,18,ids)==i);
            std::cout << p.uuid[i];
            for (auto n : p.channels[i]) std::cout << " " << unsigned(n);
            std::cout << "\n";
        }
    }
}
