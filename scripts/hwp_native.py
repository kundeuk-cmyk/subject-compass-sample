#!/usr/bin/env python3
"""Pure-Python HWP 5.0 binary table and text extractor using olefile.

Replaces external hwp5proc/hwp5html dependency on Windows/CI when absent.
Extracts structured tables (row/col/rowSpan/colSpan/cell text) plus preceding paragraph text.
"""
import os
import re
import struct
import zlib

import olefile

TAG_PARA_HEADER = 66
TAG_PARA_TEXT = 67
TAG_CTRL_HEADER = 71
TAG_LIST_HEADER = 72
TAG_TABLE = 77

# Control characters that occupy 8 WCHARs (16 bytes total = 2 + 14 extra bytes)
EXT_CHAR_CODES = set(range(1, 10)) | {11, 12} | set(range(14, 24))


def _records(stream):
    i, n = 0, len(stream)
    while i + 4 <= n:
        hdr = struct.unpack('<I', stream[i:i + 4])[0]
        tag = hdr & 0x3FF
        level = (hdr >> 10) & 0x3FF
        size = (hdr >> 20) & 0xFFF
        i += 4
        if size == 0xFFF:
            if i + 4 > n:
                break
            size = struct.unpack('<I', stream[i:i + 4])[0]
            i += 4
        if i + size > n:
            break
        payload = stream[i:i + size]
        i += size
        yield tag, level, payload


def clean_para_text(payload):
    out = []
    i, n = 0, len(payload)
    while i + 1 < n:
        ch = struct.unpack('<H', payload[i:i + 2])[0]
        i += 2
        if ch in EXT_CHAR_CODES:
            i += 14
            continue
        if ch in (0, 13):
            continue
        if ch == 10:
            out.append('\n')
            continue
        if ch in (24, 30, 31):
            out.append(' ')
            continue
        if ch < 32 or (0xD800 <= ch <= 0xDFFF):
            continue
        out.append(chr(ch))
    return re.sub(r'[ \t\u00a0\u3000]+', ' ', ''.join(out)).strip()


def _is_compressed(ole):
    if not ole.exists('FileHeader'):
        return True
    hdr = ole.openstream('FileHeader').read()
    if len(hdr) >= 40:
        flags = struct.unpack('<I', hdr[36:40])[0]
        return bool(flags & 0x01), bool(flags & 0x02)
    return True, False


def _section_streams(ole):
    secs = [p for p in ole.listdir() if len(p) == 2 and p[0] == 'BodyText' and p[1].startswith('Section')]
    return sorted(secs, key=lambda p: int(re.sub(r'\D+', '', p[1]) or 0))


def grids_hwp(path):
    """Extract tables as [{'grid': [[...]], 'prelude': str, 'where': str}] from a .hwp binary."""
    if not olefile.isOleFile(path):
        return []
    ole = olefile.OleFileIO(path)
    out = []
    try:
        compressed, encrypted = _is_compressed(ole)
        if encrypted:
            return []
        for sec_idx, sec in enumerate(_section_streams(ole)):
            raw = ole.openstream(sec).read()
            if compressed:
                try:
                    data = zlib.decompress(raw, -15)
                except Exception:
                    data = raw
            else:
                data = raw

            # Stack of open tables: dict(level, nrow, ncol, cells, cur_cell, prelude)
            table_stack = []
            recent_paras = []

            def flush_table(tbl):
                nonlocal recent_paras
                nrow = tbl['nrow']
                ncol = tbl['ncol']
                cells = tbl['cells']
                if tbl['cur_cell'] is not None:
                    cells.append(tbl['cur_cell'])
                    tbl['cur_cell'] = None
                if not cells:
                    return
                for c in cells:
                    nrow = max(nrow, c['row'] + c['row_span'])
                    ncol = max(ncol, c['col'] + c['col_span'])
                if nrow <= 0 or ncol <= 0 or nrow > 2000 or ncol > 80:
                    return
                grid = [['' for _ in range(ncol)] for _ in range(nrow)]
                for c in cells:
                    txt = re.sub(r'\s+', ' ', ' '.join(c['texts'])).strip()
                    if not txt:
                        continue
                    for r_i in range(c['row'], min(c['row'] + c['row_span'], nrow)):
                        for c_i in range(c['col'], min(c['col'] + c['col_span'], ncol)):
                            if not grid[r_i][c_i]:
                                grid[r_i][c_i] = txt
                out.append({
                    'grid': grid,
                    'prelude': tbl['prelude'][-1500:],
                    'where': f'hwp:{sec[1]}#{len(out)}',
                })
                # Preserve short banner/heading tables (e.g. '2025학년도 입학생 교육과정') for the next table,
                # and trim stale preambles after large curriculum tables so cohort headers don't leak forward.
                if nrow <= 4:
                    banner_parts = []
                    seen_b = set()
                    for r_row in grid:
                        for cell_txt in r_row:
                            ct = (cell_txt or '').strip()
                            if ct and ct not in seen_b:
                                seen_b.add(ct)
                                banner_parts.append(ct)
                    banner = ' '.join(banner_parts).strip()
                    if banner and len(banner) <= 200:
                        recent_paras.append(banner)
                        if len(recent_paras) > 40:
                            recent_paras = recent_paras[-25:]
                elif nrow >= 8:
                    recent_paras = recent_paras[-4:]

            for tag, level, payload in _records(data):
                # Pop any table whose nesting level is strictly greater than current record level
                # Exception: top-level record inside table cells is at level >= tbl['level'] + 1 (LIST_HEADER is tbl['level']+1 or tbl['level'])
                while table_stack and level < table_stack[-1]['cell_level']:
                    # Wait: check if this is another LIST_HEADER belonging to the SAME table
                    if tag == TAG_LIST_HEADER and level == table_stack[-1]['list_level']:
                        break
                    flush_table(table_stack.pop())

                if tag == TAG_CTRL_HEADER and len(payload) >= 4:
                    ctrl_id = payload[:4][::-1]
                    if ctrl_id == b'tbl ':
                        prelude = ' '.join(recent_paras[-30:])
                        table_stack.append({
                            'ctrl_level': level,
                            'list_level': None,
                            'cell_level': level + 1,
                            'nrow': 0,
                            'ncol': 0,
                            'cells': [],
                            'cur_cell': None,
                            'prelude': prelude,
                            'expect_table': True,
                        })
                        continue

                if tag == TAG_TABLE and table_stack and len(payload) >= 8:
                    top = table_stack[-1]
                    if top['expect_table']:
                        _, nrow, ncol = struct.unpack('<IHH', payload[:8])
                        top['nrow'] = nrow
                        top['ncol'] = ncol
                        top['expect_table'] = False
                        continue

                if tag == TAG_LIST_HEADER and table_stack:
                    top = table_stack[-1]
                    # Cell LIST_HEADER sits right after TAG_TABLE (usually level == ctrl_level + 1, sometimes ctrl_level)
                    if (top['list_level'] is None or level == top['list_level']) and len(payload) >= 16:
                        if top['list_level'] is None:
                            top['list_level'] = level
                            top['cell_level'] = level
                        if top['cur_cell'] is not None:
                            top['cells'].append(top['cur_cell'])
                        col, row, col_span, row_span = struct.unpack('<HHHH', payload[8:16])
                        top['cur_cell'] = {
                            'col': col,
                            'row': row,
                            'col_span': max(col_span, 1),
                            'row_span': max(row_span, 1),
                            'texts': [],
                        }
                        continue

                if tag == TAG_PARA_TEXT:
                    txt = clean_para_text(payload)
                    if not txt:
                        continue
                    if table_stack and table_stack[-1]['cur_cell'] is not None:
                        # Do not pollute parent cell if level belongs to active table
                        table_stack[-1]['cur_cell']['texts'].append(txt)
                    else:
                        recent_paras.append(txt)
                        if len(recent_paras) > 60:
                            recent_paras = recent_paras[-40:]

            while table_stack:
                flush_table(table_stack.pop())
    finally:
        ole.close()
    return out


def extract_text(path):
    """Extract clean paragraphs from an HWP5 binary without control-char garbage."""
    if not olefile.isOleFile(path):
        return ''
    ole = olefile.OleFileIO(path)
    out = []
    try:
        compressed, encrypted = _is_compressed(ole)
        if encrypted:
            return ''
        for sec in _section_streams(ole):
            raw = ole.openstream(sec).read()
            if compressed:
                try:
                    data = zlib.decompress(raw, -15)
                except Exception:
                    data = raw
            else:
                data = raw
            for tag, _lvl, payload in _records(data):
                if tag == TAG_PARA_TEXT:
                    txt = clean_para_text(payload)
                    if txt:
                        out.append(txt)
    finally:
        ole.close()
    return '\n'.join(out)
