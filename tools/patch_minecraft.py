#!/usr/bin/env python3
"""Patch Alpha 1.1.2_01 Minecraft.class callsites without changing code size."""
import argparse
import struct
import sys
from pathlib import Path


def u1(b, p): return b[p]
def u2(b, p): return struct.unpack_from('>H', b, p)[0]
def u4(b, p): return struct.unpack_from('>I', b, p)[0]
def p2(v): return struct.pack('>H', v)


class ClassFile:
    def __init__(self, data):
        self.data = bytearray(data)
        if self.data[:4] != b'\xca\xfe\xba\xbe':
            raise ValueError('Input is not a JVM class file')
        self.minor = u2(self.data, 4)
        self.major = u2(self.data, 6)
        self.cp_count = u2(self.data, 8)
        self.cp, self.cp_end = self._parse_cp(self.data, self.cp_count)

    @staticmethod
    def _parse_cp(data, count):
        cp = [None] * count
        p = 10
        i = 1
        while i < count:
            tag = data[p]
            start = p
            p += 1
            if tag == 1:
                n = u2(data, p)
                raw = bytes(data[p + 2:p + 2 + n])
                try:
                    value = raw.decode('utf-8')
                except UnicodeDecodeError:
                    value = raw.decode('utf-8', 'replace')
                p += 2 + n
                cp[i] = (tag, value, start, p)
            elif tag in (3, 4):
                p += 4
                cp[i] = (tag, None, start, p)
            elif tag in (5, 6):
                p += 8
                cp[i] = (tag, None, start, p)
                i += 1
            elif tag in (7, 8, 16, 19, 20):
                a = u2(data, p)
                p += 2
                cp[i] = (tag, a, start, p)
            elif tag in (9, 10, 11, 12, 17, 18):
                a, c = u2(data, p), u2(data, p + 2)
                p += 4
                cp[i] = (tag, a, c, start, p)
            elif tag == 15:
                a, c = u1(data, p), u2(data, p + 1)
                p += 3
                cp[i] = (tag, a, c, start, p)
            else:
                raise ValueError('Unsupported constant-pool tag %d at index %d' % (tag, i))
            i += 1
        return cp, p

    def utf8(self, idx):
        e = self.cp[idx]
        if not e or e[0] != 1:
            raise ValueError('Constant pool index %d is not UTF8' % idx)
        return e[1]

    def class_name(self, idx):
        e = self.cp[idx]
        if not e or e[0] != 7:
            raise ValueError('Constant pool index %d is not Class' % idx)
        return self.utf8(e[1])

    def memberref(self, idx):
        e = self.cp[idx]
        if not e or e[0] not in (9, 10, 11):
            return None
        owner = self.class_name(e[1])
        nt = self.cp[e[2]]
        if not nt or nt[0] != 12:
            raise ValueError('Invalid NameAndType entry for member ref %d' % idx)
        return owner, self.utf8(nt[1]), self.utf8(nt[2])

    def add_utf8(self, value, extra):
        for i, e in enumerate(self.cp):
            if e and e[0] == 1 and e[1] == value:
                return i
        raw = value.encode('utf-8')
        extra.extend(b'\x01' + p2(len(raw)) + raw)
        idx = self.cp_count
        self.cp.append((1, value, None, None))
        self.cp_count += 1
        return idx

    def add_class(self, name, extra):
        for i, e in enumerate(self.cp):
            if e and e[0] == 7 and self.utf8(e[1]) == name:
                return i
        ni = self.add_utf8(name, extra)
        extra.extend(b'\x07' + p2(ni))
        idx = self.cp_count
        self.cp.append((7, ni, None, None))
        self.cp_count += 1
        return idx

    def add_name_and_type(self, name, desc, extra):
        for i, e in enumerate(self.cp):
            if e and e[0] == 12 and self.utf8(e[1]) == name and self.utf8(e[2]) == desc:
                return i
        ni = self.add_utf8(name, extra)
        di = self.add_utf8(desc, extra)
        extra.extend(b'\x0c' + p2(ni) + p2(di))
        idx = self.cp_count
        self.cp.append((12, ni, di, None, None))
        self.cp_count += 1
        return idx

    def add_methodref(self, owner_idx, name, desc, extra):
        for i, e in enumerate(self.cp):
            if e and e[0] == 10:
                info = self.memberref(i)
                if info == (self.class_name(owner_idx), name, desc):
                    return i
        nt = self.add_name_and_type(name, desc, extra)
        extra.extend(b'\x0a' + p2(owner_idx) + p2(nt))
        idx = self.cp_count
        self.cp.append((10, owner_idx, nt, None, None))
        self.cp_count += 1
        return idx


def instruction_length(code, pc):
    op = code[pc]
    if op in (0x10, 0x12, 0x15, 0x16, 0x17, 0x18, 0x19,
              0x36, 0x37, 0x38, 0x39, 0x3a, 0xa9, 0xbc):
        return 2
    if op in (0x11, 0x13, 0x14, 0x84,
              0x99, 0x9a, 0x9b, 0x9c, 0x9d, 0x9e,
              0x9f, 0xa0, 0xa1, 0xa2, 0xa3, 0xa4, 0xa5, 0xa6,
              0xa7, 0xa8, 0xc6, 0xc7,
              0xb2, 0xb3, 0xb4, 0xb5, 0xb6, 0xb7, 0xb8,
              0xbb, 0xbd, 0xc0, 0xc1):
        return 3
    if op in (0xb9, 0xba):
        return 5
    if op == 0xc5:
        return 4
    if op in (0xc8, 0xc9):
        return 5
    if op == 0xaa:  
        pad = (4 - ((pc + 1) & 3)) & 3
        base = pc + 1 + pad
        if base + 12 > len(code): raise ValueError('Truncated tableswitch')
        low, high = struct.unpack_from('>ii', code, base + 4)
        n = high - low + 1
        if n < 0: raise ValueError('Invalid tableswitch bounds')
        return 1 + pad + 12 + 4 * n
    if op == 0xab:  
        pad = (4 - ((pc + 1) & 3)) & 3
        base = pc + 1 + pad
        if base + 8 > len(code): raise ValueError('Truncated lookupswitch')
        n = struct.unpack_from('>i', code, base + 4)[0]
        if n < 0: raise ValueError('Invalid lookupswitch pair count')
        return 1 + pad + 8 + 8 * n
    if op == 0xc4:  
        if pc + 1 >= len(code): raise ValueError('Truncated wide')
        return 6 if code[pc + 1] == 0x84 else 4

    if op <= 0xc9:
        return 1
    raise ValueError('Unknown opcode 0x%02x at bytecode offset %d' % (op, pc))


def skip_attributes(data, p, count):
    for _ in range(count):
        name_idx = u2(data, p)
        length = u4(data, p + 2)
        p += 6 + length
        if p > len(data): raise ValueError('Truncated class attribute')
    return p


def patch_class(raw):
    cf = ClassFile(raw)
    if cf.class_name(u2(cf.data, cf.cp_end + 2)) != 'net/minecraft/client/Minecraft':
        raise ValueError('Input class is not net.minecraft.client.Minecraft')

    display_create = set()
    display_update = set()
    for i, entry in enumerate(cf.cp):
        if entry and entry[0] == 10:
            target = cf.memberref(i)
            if target == ('org/lwjgl/opengl/Display', 'create', '()V'):
                display_create.add(i)
            elif target == ('org/lwjgl/opengl/Display', 'update', '()V'):
                display_update.add(i)
    if not display_create or not display_update:
        raise ValueError('Expected Display.create() and Display.update() references were not found')

    extra = bytearray()
    helper_class = cf.add_class('net/minecraft/client/VSyncHelper', extra)
    helper_create = cf.add_methodref(helper_class, 'create', '()V', extra)
    helper_update = cf.add_methodref(helper_class, 'update', '()V', extra)


    insert_at = cf.cp_end
    data = bytearray(cf.data[:insert_at] + extra + cf.data[insert_at:])
    struct.pack_into('>H', data, 8, cf.cp_count)


    c2 = ClassFile(data)
    p = c2.cp_end
    p += 6  
    interfaces = u2(data, p)
    p += 2 + interfaces * 2
    fields = u2(data, p)
    p += 2
    for _ in range(fields):
        p += 6
        ac = u2(data, p)
        p += 2
        p = skip_attributes(data, p, ac)
    methods = u2(data, p)
    p += 2
    counts = {'create': 0, 'update': 0}
    seen_refs = {'create': set(), 'update': set()}
    for _ in range(methods):
        access = u2(data, p)
        name_idx = u2(data, p + 2)
        desc_idx = u2(data, p + 4)
        attr_count = u2(data, p + 6)
        method_name = c2.utf8(name_idx)
        method_desc = c2.utf8(desc_idx)
        p += 8
        for _a in range(attr_count):
            attr_name_idx = u2(data, p)
            attr_len = u4(data, p + 2)
            attr_name = c2.utf8(attr_name_idx)
            attr_start = p + 6
            if attr_name == 'Code':
                code_len = u4(data, attr_start + 4)
                code_start = attr_start + 8
                code = data[code_start:code_start + code_len]
                pc = 0
                while pc < len(code):
                    op = code[pc]
                    if op == 0xb8:
                        ref_idx = u2(code, pc + 1)
                        if ref_idx in display_create:
                            struct.pack_into('>H', data, code_start + pc + 1, helper_create)
                            counts['create'] += 1
                            seen_refs['create'].add(ref_idx)
                        elif ref_idx in display_update:
                            struct.pack_into('>H', data, code_start + pc + 1, helper_update)
                            counts['update'] += 1
                            seen_refs['update'].add(ref_idx)
                    n = instruction_length(code, pc)
                    if n <= 0 or pc + n > len(code):
                        raise ValueError('Invalid bytecode length at %s.%s%s offset %d' %
                                         ('Minecraft', method_name, method_desc, pc))
                    pc += n
                if pc != len(code): raise ValueError('Instruction scan did not end at code boundary')
            p = attr_start + attr_len
    if seen_refs['create'] != display_create or seen_refs['update'] != display_update:
        raise ValueError('Not all Display.create/update references in bytecode were patched (counts=%r)' % counts)
    if counts['create'] < 1 or counts['update'] < 1:
        raise ValueError('No VSync callsites were patched')
    return bytes(data), counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('input', type=Path)
    ap.add_argument('output', type=Path)
    args = ap.parse_args()
    try:
        patched, counts = patch_class(args.input.read_bytes())
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_bytes(patched)
        print('Patched Minecraft.class: %d Display.create() call(s), %d Display.update() call(s)' %
              (counts['create'], counts['update']))
    except Exception as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        sys.exit(1)

if __name__ == '__main__':
    main()
