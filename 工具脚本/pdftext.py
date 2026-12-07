# -*- coding: utf-8 -*-
"""Minimal stdlib-only PDF text extractor (FlateDecode + ToUnicode CMaps).

Emits per-page text with approximate layout (tab-separated cells, newline per
text line) and a '===== PAGE n =====' marker so quotes can be page-cited.
"""
import re
import sys
import zlib
import os

WS = b" \t\r\n\x00\x0c"

TOKEN_NUM = re.compile(rb"[+-]?(?:\d+\.\d*|\.\d+|\d+)")


class Lexer:
    def __init__(self, data, pos=0):
        self.d = data
        self.i = pos

    def skip_ws(self):
        d = self.d
        n = len(d)
        while self.i < n:
            c = d[self.i]
            if c in WS:
                self.i += 1
            elif c == 0x25:  # '%'
                while self.i < n and d[self.i] not in b"\r\n":
                    self.i += 1
            else:
                break

    def token(self):
        """Return (kind, value). kind: num,name,str,hex,arr,op,dict,other,eof"""
        self.skip_ws()
        d = self.d
        if self.i >= len(d):
            return ("eof", None)
        c = d[self.i]
        if c == 0x2F:  # '/'
            j = self.i + 1
            while j < len(d) and d[j] not in WS and d[j] not in b"/[]<>(){}%":
                j += 1
            name = d[self.i + 1:j]
            self.i = j
            return ("name", name)
        if c == 0x28:  # '('
            return ("str", self._literal())
        if c == 0x3C:  # '<'
            if d[self.i:self.i + 2] == b"<<":
                self.i += 2
                return ("dict", b"<<")
            j = d.find(b">", self.i)
            if j < 0:
                j = len(d)
            hexs = re.sub(rb"[^0-9A-Fa-f]", b"", d[self.i + 1:j])
            self.i = j + 1
            return ("hex", hexs)
        if c == 0x3E and d[self.i:self.i + 2] == b">>":
            self.i += 2
            return ("dict", b">>")
        if c == 0x5B:  # '['
            self.i += 1
            items = []
            while True:
                self.skip_ws()
                if self.i >= len(d):
                    break
                if d[self.i] == 0x5D:
                    self.i += 1
                    break
                t = self.token()
                if t[0] == "eof":
                    break
                if t[0] == "dict" and t[1] == b">>":
                    continue
                items.append(t)
            return ("arr", items)
        if c in b"+-.0123456789":
            m = TOKEN_NUM.match(d, self.i)
            if m:
                raw = m.group(0)
                self.i = m.end()
                try:
                    return ("num", float(raw))
                except ValueError:
                    return ("num", 0.0)
            self.i += 1
            return ("other", d[self.i - 1:self.i])
        # operator / bare keyword
        j = self.i
        while j < len(d) and d[j] not in WS and d[j] not in b"/[]<>(){}%":
            j += 1
        if j == self.i:
            j += 1
        op = d[self.i:j]
        self.i = j
        return ("op", op)

    def _literal(self):
        d = self.d
        i = self.i + 1
        depth = 1
        out = bytearray()
        n = len(d)
        while i < n:
            c = d[i]
            if c == 0x5C:  # backslash
                i += 1
                if i >= n:
                    break
                e = d[i]
                mp = {0x6E: 10, 0x72: 13, 0x74: 9, 0x62: 8, 0x66: 12}
                if e in mp:
                    out.append(mp[e])
                    i += 1
                elif 0x30 <= e <= 0x37:
                    oct_digits = bytearray()
                    k = 0
                    while k < 3 and i < n and 0x30 <= d[i] <= 0x37:
                        oct_digits.append(d[i])
                        i += 1
                        k += 1
                    out.append(int(oct_digits or b"0", 8) & 0xFF)
                elif e in (0x0A, 0x0D):
                    i += 1
                    if e == 0x0D and i < n and d[i] == 0x0A:
                        i += 1
                else:
                    out.append(e)
                    i += 1
                continue
            if c == 0x28:
                depth += 1
                out.append(c)
                i += 1
                continue
            if c == 0x29:
                depth -= 1
                if depth == 0:
                    i += 1
                    break
                out.append(c)
                i += 1
                continue
            out.append(c)
            i += 1
        self.i = i
        return bytes(out)


# ---------------------------------------------------------------- file model
class PDF:
    def __init__(self, path):
        with open(path, "rb") as fh:
            self.data = fh.read()
        self.objs = {}
        self._scan_objects()

    def _scan_objects(self):
        d = self.data
        for m in re.finditer(rb"(?<![0-9])(\d+)\s+(\d+)\s+obj\b", d):
            num = int(m.group(1))
            start = m.end()
            # find endobj but stop after endstream if a stream is present
            sm = re.compile(rb"\bstream\r?\n").search(d, start, start + 20000)
            endobj = d.find(b"endobj", start)
            if sm:
                es = d.find(b"endstream", sm.end())
                if es >= 0 and (endobj < 0 or es < endobj):
                    endobj = d.find(b"endobj", es)
            if endobj < 0:
                endobj = len(d)
            self.objs[num] = d[start:endobj]

    def raw(self, num):
        return self.objs.get(num)

    def stream(self, num):
        raw = self.objs.get(num)
        if raw is None:
            return None
        m = re.search(rb"\bstream\r?\n", raw)
        if not m:
            return None
        body = raw[m.end():]
        es = body.rfind(b"endstream")
        if es >= 0:
            body = body[:es]
        if b"FlateDecode" in raw[:m.start()]:
            try:
                return zlib.decompress(body)
            except Exception:
                try:
                    return zlib.decompressobj().decompress(body)
                except Exception:
                    return None
        return body

    def ref_of(self, blob, key):
        m = re.search(rb"/" + key + rb"\s+(\d+)\s+(\d+)\s+R", blob)
        if m:
            return int(m.group(1))
        return None


def parse_cmap(data, codelen_default=2):
    """Return (dict code->str, codelen)."""
    mapping = {}
    codelen = codelen_default
    if not data:
        return mapping, codelen
    txt = data
    m = re.search(rb"begincodespacerange(.*?)endcodespacerange", txt, re.S)
    if m:
        first = re.search(rb"<([0-9A-Fa-f]+)>", m.group(1))
        if first:
            codelen = max(1, len(first.group(1)) // 2)
    for blk in re.findall(rb"beginbfchar(.*?)endbfchar", txt, re.S):
        for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]*)>", blk):
            code = int(src, 16)
            mapping[code] = _hex_to_str(dst)
    for blk in re.findall(rb"beginbfrange(.*?)endbfrange", txt, re.S):
        for lo, hi, rest in re.findall(
            rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*(<[0-9A-Fa-f]*>|\[[^\]]*\])", blk
        ):
            l, h = int(lo, 16), int(hi, 16)
            if h - l > 65535:
                continue
            if rest.startswith(b"["):
                items = re.findall(rb"<([0-9A-Fa-f]*)>", rest)
                for k, item in enumerate(items):
                    if l + k > h:
                        break
                    mapping[l + k] = _hex_to_str(item)
            else:
                base = _hex_to_str(rest[1:-1])
                if not base:
                    continue
                base_code = ord(base[0])
                for k in range(h - l + 1):
                    mapping[l + k] = chr(base_code + k)
    return mapping, codelen


def _hex_to_str(h):
    if not h:
        return ""
    if len(h) % 4 == 0:
        try:
            raw = bytes.fromhex(h.decode("ascii"))
            return raw.decode("utf-16-be", "ignore")
        except Exception:
            return ""
    try:
        raw = bytes.fromhex(h.decode("ascii"))
        return raw.decode("utf-8", "ignore")
    except Exception:
        return ""


def bold_text(s):
    return s


# ------------------------------------------------------------ page tree
def page_objects(pdf):
    root = None
    m = re.search(rb"/Root\s+(\d+)\s+(\d+)\s+R", pdf.data)
    if m:
        root = int(m.group(1))
    order = []

    def walk(num, depth=0, inherited=None):
        if depth > 40 or num is None:
            return
        raw = pdf.raw(num)
        if raw is None:
            return
        if re.search(rb"/Type\s*/Pages", raw) or (b"/Kids" in raw):
            kids = re.search(rb"/Kids\s*\[(.*?)\]", raw, re.S)
            if kids:
                for kn in re.findall(rb"(\d+)\s+\d+\s+R", kids.group(1)):
                    walk(int(kn), depth + 1)
        elif re.search(rb"/Type\s*/Page[^s]", raw) or b"/Contents" in raw:
            order.append(num)

    if root is not None:
        cat = pdf.raw(root) or b""
        pages = pdf.ref_of(cat, b"Pages")
        walk(pages if pages is not None else root)
        if not order and pages is not None:
            walk(pages)
    if not order:
        for num in sorted(pdf.objs):
            raw = pdf.objs[num]
            if re.search(rb"/Type\s*/Page[^s]", raw):
                order.append(num)
    # de-dup preserving order
    seen = set()
    out = []
    for n in order:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def page_fonts(pdf, page_raw):
    """Map resource name -> (cmap, codelen)."""
    fonts = {}
    fm = re.search(rb"/Font\s*<<(.*?)>>", page_raw, re.S)
    blob = None
    if fm:
        blob = fm.group(1)
    else:
        fr = pdf.ref_of(page_raw, b"Font")
        if fr is not None:
            blob = pdf.raw(fr)
    if not blob:
        return fonts
    for name, num in re.findall(rb"/([A-Za-z0-9_.+-]+)\s+(\d+)\s+\d+\s+R", blob):
        fraw = pdf.raw(int(num)) or b""
        is_type0 = b"/Type0" in fraw
        tu = pdf.ref_of(fraw, b"ToUnicode")
        cmap, codelen = {}, (2 if is_type0 else 1)
        if tu is not None:
            cmap, codelen = parse_cmap(pdf.stream(tu), 2 if is_type0 else 1)
        enc = b""
        for e in (b"UniGB-UCS2-H", b"UniGB-UTF16-H", b"GBK-EUC-H", b"GB-EUC-H"):
            if e in fraw:
                enc = e
        fonts[name.decode("latin-1")] = (cmap, codelen, enc)
    return fonts


def decode_show(raw_bytes, font):
    cmap, codelen, enc = font
    out = []
    if codelen == 2:
        for k in range(0, len(raw_bytes) - 1, 2):
            code = (raw_bytes[k] << 8) | raw_bytes[k + 1]
            out.append(cmap.get(code) or "")
    else:
        for b in raw_bytes:
            ch = cmap.get(b)
            if ch is not None:
                out.append(ch)
            else:
                out.append(bytes([b]).decode("cp1252", "replace"))
    s = "".join(out)
    s = s.replace("\x00", "")
    if not s.strip() and not cmap:
        for codec in ("gbk", "utf-8"):
            try:
                t = raw_bytes.decode(codec)
                if t.strip():
                    return t
            except Exception:
                pass
    return s


def content_of(pdf, page_raw):
    parts = []
    cm = re.search(rb"/Contents\s+(\d+)\s+\d+\s+R", page_raw)
    if cm:
        parts = [int(cm.group(1))]
    else:
        ca = re.search(rb"/Contents\s*\[(.*?)\]", page_raw, re.S)
        if ca:
            parts = [int(x) for x in re.findall(rb"(\d+)\s+\d+\s+R", ca.group(1))]
    chunks = []
    for p in parts:
        s = pdf.stream(p)
        if s:
            chunks.append(s)
    return b"\n".join(chunks)


def extract_page(pdf, page_num):
    raw = pdf.raw(page_num) or b""
    fonts = page_fonts(pdf, raw) or {}
    content = content_of(pdf, raw)
    if not content:
        return []
    lx = Lexer(content)
    stack = []
    tm = [1, 0, 0, 1, 0, 0]
    tlm = [1, 0, 0, 1, 0, 0]
    ctm = [1, 0, 0, 1, 0, 0]
    gstack = []
    leading = 0.0
    cur_font = ("", ({}, 2, b""))
    size = 10.0
    items = []

    def mul(m, n):
        a1, b1, c1, d1, e1, f1 = m
        a2, b2, c2, d2, e2, f2 = n
        return [
            a1 * a2 + b1 * c2,
            a1 * b2 + b1 * d2,
            c1 * a2 + d1 * c2,
            c1 * b2 + d1 * d2,
            e1 * a2 + f1 * c2 + e2,
            e1 * b2 + f1 * d2 + f2,
        ]

    while True:
        kind, val = lx.token()
        if kind == "eof":
            break
        if kind in ("num", "name", "str", "hex", "arr", "dict"):
            stack.append((kind, val))
            continue
        op = val
        nums = [v for k, v in stack if k == "num"]
        if op == b"q":
            gstack.append(list(ctm))
        elif op == b"Q":
            if gstack:
                ctm = gstack.pop()
        elif op == b"cm" and len(nums) >= 6:
            ctm = mul(nums[-6:], ctm)
        elif op == b"BT":
            tm = [1, 0, 0, 1, 0, 0]
            tlm = [1, 0, 0, 1, 0, 0]
        elif op == b"Tf" and len(stack) >= 2:
            nm = stack[-2][1]
            sz = stack[-1][1]
            fname = nm.decode("latin-1") if isinstance(nm, (bytes, bytearray)) else str(nm)
            cur_font = fonts.get(fname, ({}, 2, b""))
            size = float(sz) if isinstance(sz, float) else 10.0
        elif op == b"TL" and nums:
            leading = nums[-1]
        elif op == b"Tm" and len(nums) >= 6:
            tm = nums[-6:]
            tlm = list(tm)
        elif op in (b"Td", b"TD") and len(nums) >= 2:
            tx, ty = nums[-2], nums[-1]
            if op == b"TD":
                leading = -ty
            tlm = mul([1, 0, 0, 1, tx, ty], tlm)
            tm = list(tlm)
        elif op == b"T*":
            tlm = mul([1, 0, 0, 1, 0, -leading], tlm)
            tm = list(tlm)
        elif op in (b"Tj", b"'", b'"'):
            if op in (b"'", b'"'):
                tlm = mul([1, 0, 0, 1, 0, -leading], tlm)
                tm = list(tlm)
            if stack and stack[-1][0] in ("str", "hex"):
                k, sv = stack[-1]
                raw_s = sv if k == "str" else bytes.fromhex(sv.decode("ascii")) if sv else b""
                txt = decode_show(raw_s, cur_font)
                if txt.strip():
                    m = mul(tm, ctm)
                    eff = abs(size) * ((m[0] ** 2 + m[1] ** 2) ** 0.5) or 10.0
                    items.append((round(m[5], 1), round(m[4], 1), round(eff, 2), txt))
        elif op == b"TJ":
            if stack and stack[-1][0] == "arr":
                txts = []
                for k, sv in stack[-1][1]:
                    if k in ("str", "hex"):
                        raw_s = sv if k == "str" else bytes.fromhex(sv.decode("ascii")) if sv else b""
                        txts.append(decode_show(raw_s, cur_font))
                    elif k == "num" and sv < -180:
                        txts.append(" ")
                txt = "".join(txts)
                if txt.strip():
                    m = mul(tm, ctm)
                    eff = abs(size) * ((m[0] ** 2 + m[1] ** 2) ** 0.5) or 10.0
                    items.append((round(m[5], 1), round(m[4], 1), round(eff, 2), txt))
        stack = []
    return items


def render_page(items):
    if not items:
        return ""
    rows = []
    for y, x, size, txt in sorted(items, key=lambda t: (-t[0], t[1])):
        tol = max(3.0, 0.45 * size)
        placed = False
        for row in rows:
            if abs(row["y"] - y) <= tol:
                row["items"].append((x, size, txt))
                placed = True
                break
        if not placed:
            rows.append({"y": y, "items": [(x, size, txt)]})
    out = []
    for row in rows:
        cells = sorted(row["items"], key=lambda t: t[0])
        line = []
        prev_end = None
        for x, size, txt in cells:
            if prev_end is not None:
                gap = x - prev_end
                if gap > 1.7 * size:
                    line.append("\t")
                elif gap > 0.30 * size:
                    line.append(" ")
            line.append(txt)
            width = 0.0
            for ch in txt:
                width += size * (1.0 if ord(ch) > 0x2E80 else 0.52)
            prev_end = x + width
        out.append("".join(line).rstrip())
    return "\n".join(out)


def main():
    paths = sys.argv[1:]
    for path in paths:
        pdf = PDF(path)
        pages = page_objects(pdf)
        base = os.path.basename(path)
        print("#### FILE: " + base + " (" + str(len(pages)) + " pages)")
        for idx, pnum in enumerate(pages, 1):
            print("\n===== PAGE %d =====" % idx)
            print(render_page(extract_page(pdf, pnum)))
        print()


if __name__ == "__main__":
    main()