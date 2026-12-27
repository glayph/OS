#!/usr/bin/env python3
"""Retarget libm's GLIBC_2.43 version requirement to GLIBC_2.2.5 (same ABI), so the binary loads on glibc 2.39+."""
import struct, sys

def patch(path):
    b = bytearray(open(path, 'rb').read())
    assert b[:6] == b'\x7fELF\x02\x01', 'not a 64-bit little-endian ELF'
    shoff, = struct.unpack_from('<Q', b, 0x28)
    size, count = struct.unpack_from('<HH', b, 0x3a)
    sec = [struct.unpack_from('<IIQQQQIIQQ', b, shoff + i * size) for i in range(count)]
    need = next(s for s in sec if s[1] == 0x6ffffffe)          # SHT_GNU_verneed
    strtab = sec[need[6]][4]
    name = lambda o: bytes(b[strtab + o:b.index(0, strtab + o)]).decode()
    pos = need[4]
    while True:
        _, cnt, file, aux, nxt = struct.unpack_from('<HHIII', b, pos)
        if name(file) == 'libm.so.6':
            entries, a = {}, pos + aux
            for _ in range(cnt):
                h, _f, _o, n, an = struct.unpack_from('<IHHII', b, a)
                entries[name(n)] = (a, h, n)
                a += an
            if 'GLIBC_2.43' not in entries:
                return
            a = entries['GLIBC_2.43'][0]
            _, h, n = entries['GLIBC_2.2.5']
            struct.pack_into('<I', b, a, h)
            struct.pack_into('<I', b, a + 8, n)
            open(path, 'wb').write(b)
            return
        if not nxt:
            return
        pos += nxt

patch(sys.argv[1])
