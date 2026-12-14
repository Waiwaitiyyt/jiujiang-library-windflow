"""Minimal ESRI shapefile (.shp polygon) + dBase (.dbf) reader, standard library only."""
import struct


def read_dbf(data, encoding="utf-8"):
    n = struct.unpack("<I", data[4:8])[0]
    hlen, rlen = struct.unpack("<HH", data[8:12])
    fields, pos = [], 32
    while data[pos] != 0x0D:
        name = data[pos:pos + 11].split(b"\0")[0].decode("ascii")
        ftype, flen, fdec = chr(data[pos + 11]), data[pos + 16], data[pos + 17]
        fields.append((name, ftype, flen, fdec))
        pos += 32
    out = []
    for r in range(n):
        off = hlen + r * rlen + 1          # skip deletion flag
        rec = {}
        for name, ftype, flen, fdec in fields:
            raw = data[off:off + flen]
            off += flen
            s = raw.decode(encoding, "replace").strip()
            if ftype in "NF":
                try:
                    rec[name] = float(s) if s else None
                except ValueError:
                    rec[name] = None
            else:
                rec[name] = s
        out.append(rec)
    return out


def iter_polygons(data):
    """Yield (record_index, bbox, rings) for polygon shapes (type 5/15/25)."""
    pos, idx = 100, 0
    while pos < len(data):
        clen = struct.unpack(">i", data[pos + 4:pos + 8])[0] * 2
        c = pos + 8
        st = struct.unpack("<i", data[c:c + 4])[0]
        if st in (5, 15, 25):
            bbox = struct.unpack("<4d", data[c + 4:c + 36])
            nparts, npts = struct.unpack("<ii", data[c + 36:c + 44])
            parts = list(struct.unpack("<%di" % nparts, data[c + 44:c + 44 + 4 * nparts]))
            p0 = c + 44 + 4 * nparts
            pts = struct.unpack("<%dd" % (2 * npts), data[p0:p0 + 16 * npts])
            xy = list(zip(pts[0::2], pts[1::2]))
            parts.append(npts)
            rings = [xy[parts[k]:parts[k + 1]] for k in range(nparts)]
            yield idx, bbox, rings
        pos = c + clen
        idx += 1
