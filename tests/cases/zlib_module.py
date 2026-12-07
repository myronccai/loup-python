# lanes: native
# zlib over the system's libz (src/zlibnative.loup, lib/zlib.py): one-shot
# and streaming compression with CPython's exact output, the containers,
# dictionaries, output limits, unused data, copies, _ZlibDecompressor,
# checksums and CPython's errors; then gzip and zipfile on top of it.
import zlib
data = b"hello world " * 1000 + bytes(range(256)) * 50
print(zlib.ZLIB_VERSION, zlib.crc32(data), zlib.adler32(data), zlib.crc32(b"abc", 5))
c = zlib.compress(data)
print(len(c), c[:16].hex(), zlib.crc32(c))
for lvl in (0, 1, 9):
    print(lvl, len(zlib.compress(data, lvl)), zlib.crc32(zlib.compress(data, lvl)))
print(zlib.decompress(c) == data)
g = zlib.compress(data, wbits=31); print(g[:3].hex(), zlib.decompress(g, 31) == data, zlib.decompress(g, 47) == data)
r = zlib.compress(data, wbits=-15); print(zlib.decompress(r, -15) == data)
co = zlib.compressobj(6, zlib.DEFLATED, 15, 9, zlib.Z_FILTERED)
parts = [co.compress(data[i:i+777]) for i in range(0, len(data), 777)]
parts.append(co.flush(zlib.Z_SYNC_FLUSH)); parts.append(co.compress(b"tail")); parts.append(co.flush())
blob = b"".join(parts); print(len(blob), zlib.crc32(blob))
d = zlib.decompressobj()
out = d.decompress(blob + b"EXTRA", 100); print(len(out), len(d.unconsumed_tail), d.eof)
out2 = b""
while d.unconsumed_tail:
    out2 += d.decompress(d.unconsumed_tail, 5000)
out2 += d.flush()
print(out + out2 == data + b"tail", d.eof, d.unused_data, d.unconsumed_tail)
zd = b"hello world "
co = zlib.compressobj(zdict=zd); b2 = co.compress(data) + co.flush()
print(len(b2), zlib.decompressobj(zdict=zd).decompress(b2) == data)
try: zlib.decompressobj().decompress(b2)
except zlib.error as e: print("E", e)
for bad in (b"garbage", c[:-5], b""):
    try: zlib.decompress(bad)
    except zlib.error as e: print("E", e)
try: zlib.compress(data, 42)
except zlib.error as e: print("E", e)
try: zlib.compressobj(method=3)
except ValueError as e: print("V", e)
try: zlib.compress("str")
except TypeError as e: print("T", e)
co = zlib.compressobj(); co.compress(b"x"); cp = co.copy(); print(co.flush() == cp.flush())
try: co.compress(b"y")
except zlib.error as e: print("E", e)
d = zlib.decompressobj(); d.decompress(c[:100]); dc = d.copy(); print(d.decompress(c[100:]) == dc.decompress(c[100:]))
d.flush()
try: d.copy()
except ValueError as e: print("V", e)
zd2 = zlib._ZlibDecompressor()
o = zd2.decompress(c + b"junk", 1000); print(len(o), zd2.needs_input, zd2.eof)
o += zd2.decompress(b"", -1); print(len(o), zd2.needs_input, zd2.eof, zd2.unused_data)
try: zd2.decompress(b"x")
except EOFError as e: print("EOF", e)
print(zlib.crc32_combine(zlib.crc32(b"ab"), zlib.crc32(b"cd"), 2) == zlib.crc32(b"abcd"), zlib.adler32_combine(zlib.adler32(b"ab"), zlib.adler32(b"cd"), 2) == zlib.adler32(b"abcd"))
try: type(zlib.compressobj())()
except TypeError as e: print("T", e)
print(zlib.decompress(zlib.compress(bytearray(b"ba"))), zlib.compress(memoryview(b"mv")).hex())
print(type(zlib.compressobj()).__name__, type(zlib.decompressobj()).__name__, hasattr(zlib, "Compress"))
import gzip, io, zipfile
gz = gzip.compress(data, mtime=0)
print(len(gz), zlib.crc32(gz), gzip.decompress(gz) == data)
buf = io.BytesIO()
with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as f:
    f.write(data)
buf.seek(0)
with gzip.GzipFile(fileobj=buf) as f:
    print(f.read(10), len(f.read()))
zbuf = io.BytesIO()
with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as zf:
    zf.writestr(zipfile.ZipInfo("a.txt", (2020, 1, 1, 0, 0, 0)), data)
zbuf.seek(0)
with zipfile.ZipFile(zbuf) as zf:
    info = zf.getinfo("a.txt")
    print(info.compress_size, info.CRC, zf.read("a.txt") == data)
