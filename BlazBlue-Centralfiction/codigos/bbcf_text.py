# -*- coding: utf-8 -*-
# GKariel Mods — V006 Beta; código formatado e documentado para manutenção.
"""Camada de baixo nível para PAC/ATF do BlazBlue Centralfiction.
Não altera a instalação: recebe e devolve bytes. Os formatos e offsets
são inferidos das amostras verificadas, não de documentação oficial."""
import argparse, csv, pathlib, struct, unicodedata, zipfile, zlib, collections, json, re

def u32(b, p):
    """Lê um inteiro sem sinal de 32 bits, little-endian, no offset p."""
    return struct.unpack_from('<I', b, p)[0]

def u16(b, p):
    """Lê um inteiro sem sinal de 16 bits, little-endian, no offset p."""
    return struct.unpack_from('<H', b, p)[0]

def put(b, p, v):
    """Grava um inteiro de 32 bits no buffer mutável."""
    struct.pack_into('<I', b, p, v)

def align(n):
    """Arredonda o tamanho para o próximo múltiplo de 16 bytes."""
    return n + 15 & ~15

def unpack_pac(blob):
    """Abre FPAC; se necessário, descomprime DFASFPAC com zlib.
Retorna bytes descomprimidos, tamanho do cabeçalho e membros.
Valida contagem, índices, limites e ausência de sobreposição."""
    if blob[:8] == b'DFASFPAC':
        assert u32(blob, 12) == len(blob) - 16, 'Compressed length mismatch'
        b = zlib.decompress(blob[16:])
        assert len(b) == u32(blob, 8)
    else:
        b = blob
    assert b[:4] == b'FPAC' and u32(b, 8) == len(b)
    header, total, count, version, namesize = struct.unpack_from('<5I', b, 4)
    assert count > 0 and version == 1 and (32 <= header <= len(b)) and (namesize > 0)
    stride = (header - 32) // count
    assert 32 + count * stride == header and stride % 16 == 0 and (stride >= namesize + 12)
    entries = {}
    ranges = []
    for i in range(count):
        p = 32 + i * stride
        name = b[p:p + namesize].split(b'\x00')[0].decode('ascii')
        off, size = struct.unpack_from('<II', b, p + namesize + 4)
        assert name and name not in entries and (header + off + size <= len(b))
        ranges.append((off, off + size))
        entries[name] = (p + namesize + 4, b[header + off:header + off + size])
    assert all((a[1] <= c[0] for a, c in zip(sorted(ranges), sorted(ranges)[1:])))
    return (b, header, entries)

def pack_pac(blob, replacements):
    """Reconstrói o PAC trocando apenas os membros solicitados.
Recalcula offsets e tamanhos e mantém os outros conteúdos.
Preserva o tipo de compressão usado na origem."""
    if not replacements:
        return blob
    b, header, entries = unpack_pac(blob)
    assert set(replacements) <= entries.keys()
    out = bytearray(b[:header])
    for name, (p, old) in entries.items():
        data = replacements.get(name, old)
        off = len(out) - header
        put(out, p, off)
        put(out, p + 4, len(data))
        out.extend(data)
        out.extend(b'\x00' * (align(len(out)) - len(out)))
    put(out, 8, len(out))
    raw = bytes(out)
    if blob[:8] != b'DFASFPAC':
        return raw
    c = zlib.compress(raw, 6)
    return b'DFASFPAC' + struct.pack('<II', len(raw), len(c)) + c

def atf_entries(a):
    """Interpreta a tabela ATF e associa cada ID ao descritor e ao texto UTF-16LE.
Descritores compartilhados e variantes desconhecidas não são suportados."""
    assert a[:4] == b'ATF\x00'
    h = struct.unpack_from('<20I', a)
    assert h[1] == h[5] and h[6] == 48 * h[5] and (h[10] == 16 * h[9]) and (h[18] == h[17] * 2)
    assert h[4] + h[6] <= h[8] and h[8] + h[10] <= h[12] and (h[12] + h[14] <= h[16]) and (h[16] + h[18] == len(a))
    result = {}
    used = []
    for i in range(h[5]):
        ki, ti = struct.unpack_from('<II', a, h[4] + 48 * i)
        assert ki < h[9] and ti < h[9]
        used.extend([ki, ti])
        kp, tp = (h[8] + 16 * ki, h[8] + 16 * ti)
        ko, kl = struct.unpack_from('<II', a, kp)
        to, tl = struct.unpack_from('<II', a, tp)
        assert ko + kl <= h[14] and to + tl < h[17]
        key = a[h[12] + ko:h[12] + ko + kl].rstrip(b'\x00').decode('ascii')
        end = h[16] + 2 * (to + tl)
        assert a[end:end + 2] == b'\x00\x00'
        assert key not in result
        result[key] = (tp, a[h[16] + 2 * to:end].decode('utf-16le'))
    assert len(set(used)) == len(used), 'Shared descriptors: unsupported'
    return result

def edit_atf(a, changes):
    """Acrescenta os novos textos no fim da tabela UTF-16LE e atualiza seus descritores.
IDs e demais registros permanecem intactos; verifica o resultado relendo a tabela."""
    e = atf_entries(a)
    assert set(changes) <= e.keys()
    out = bytearray(a)
    base = u32(a, 64)
    for key, value in changes.items():
        pos, old = e[key]
        if value == old:
            continue
        assert '\x00' not in value
        raw = value.encode('utf-16le')
        put(out, pos, (len(out) - base) // 2)
        put(out, pos + 4, len(raw) // 2)
        out.extend(raw + b'\x00\x00')
    put(out, 68, (len(out) - base) // 2)
    put(out, 72, len(out) - base)
    new = bytes(out)
    expected = {k: changes.get(k, v[1]) for k, v in e.items()}
    assert {k: v[1] for k, v in atf_entries(new).items()} == expected
    return new

def atf_member(names):
    """Localiza string.atf ou um único membro .atf sem ambiguidade."""
    names = list(names)
    preferred = [n for n in names if n.casefold() == 'string.atf']
    if len(preferred) == 1:
        return preferred[0]
    variants = [n for n in names if n.casefold().endswith('.atf')]
    return variants[0] if len(variants) == 1 else None

def get_atf(blob):
    """Extrai o membro de texto de um PAC compatível."""
    b, head, entries = unpack_pac(blob)
    name = atf_member(entries)
    return entries[name][1] if name else None

def font_chars(blob):
    """Consulta os caracteres mapeados no font.abc, sem modificar a fonte."""
    f = unpack_pac(blob)[2]['font.abc'][1]
    cap = u16(f, 20)
    assert 22 + 2 * (cap + 1) + 2 <= len(f)
    return {chr(i) for i in range(cap + 1) if u16(f, 22 + 2 * i)}

def textmap(blob):
    """Retorna o dicionário ID → texto de um PAC."""
    a = get_atf(blob)
    return {k: v[1] for k, v in atf_entries(a).items()} if a else {}

def category(name, key):
    if key.startswith('CHID_'):
        return 'CODIGO_NAO_EDITAR'
    if key.startswith('NAME_'):
        return 'NOME_PRESERVAR'
    if 'staffroll' in name:
        return 'CREDITOS'
    if name.startswith('eng/'):
        return 'DIALOGO'
    return 'INTERFACE'

def export(source, dest):
    """Comando auxiliar legado de exportação CSV para arquivos já extraídos.
O gerenciador gráfico usa UnifiedProject, não esta rotina."""
    dest.mkdir(parents=True, exist_ok=True)
    report = []
    with zipfile.ZipFile(source) as z:
        for name in z.namelist():
            if not name.startswith(('eng/', '2/eng/')) or not name.endswith('.pac'):
                continue
            blob = z.read(name)
            en = textmap(blob)
            if not en:
                continue
            jpname = name.replace('eng/', 'jpn/', 1)
            jp = textmap(z.read(jpname)) if jpname in z.namelist() else {}
            destfile = dest / pathlib.PurePosixPath(name).with_suffix('.csv')
            destfile.parent.mkdir(parents=True, exist_ok=True)
            with destfile.open('w', encoding='utf-8-sig', newline='') as f:
                w = csv.writer(f)
                w.writerow(['id', 'tipo', 'jpn', 'eng', 'ptbr', 'status'])
                for key, val in en.items():
                    typ = category(name, key)
                    w.writerow([key, typ, jp.get(key, ''), val, '', 'PENDENTE' if typ in ('DIALOGO', 'INTERFACE') else 'PRESERVAR'])
            accents = ''.join((c for c in 'áàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ' if c not in font_chars(blob)))
            report.append({'arquivo': name, 'registros_en': len(en), 'dialogos': sum((category(name, k) == 'DIALOGO' for k in en)), 'interface': sum((category(name, k) == 'INTERFACE' for k in en)), 'codigos': sum((category(name, k) == 'CODIGO_NAO_EDITAR' for k in en)), 'nomes': sum((category(name, k) == 'NOME_PRESERVAR' for k in en)), 'sem_jp': len(en.keys() - jp.keys()), 'somente_jp': len(jp.keys() - en.keys()), 'acentos_ausentes': accents})
    (dest / 'inventario.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report

def deaccent(s):
    return ''.join((c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn'))

def build(source, csvdir, out, ascii_test=False, allow_missing=False):
    """Comando auxiliar legado para aplicar CSV a arquivos extraídos.
Não é o processo de criação de mod usado pela interface."""
    report = []
    with zipfile.ZipFile(source) as z, zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as output:
        for name in z.namelist():
            if not name.startswith(('eng/', '2/eng/')) or not name.endswith('.pac'):
                continue
            p = csvdir / pathlib.PurePosixPath(name).with_suffix('.csv')
            if not p.exists():
                continue
            blob = z.read(name)
            src = textmap(blob)
            chars = font_chars(blob) if src else set()
            changes = {}
            with p.open(encoding='utf-8-sig', newline='') as f:
                for row in csv.DictReader(f):
                    k = row['id']
                    v = row['ptbr']
                    if not v:
                        continue
                    assert k in src and row['eng'] == src[k], f'Source mismatch: {name}:{k}'
                    if k.startswith('CHID_'):
                        raise ValueError('Cannot edit CHID: ' + k)
                    if ascii_test:
                        v = deaccent(v)
                    if v != src[k]:
                        changes[k] = v
            if not changes:
                continue
            missing = sorted({c for v in changes.values() for c in re.sub('<[^>]*>', '', v) if c not in chars and c not in '\r\n\t'})
            if missing and (not allow_missing):
                raise ValueError(f'Missing glyphs {missing} in {name}; font must be fixed first')
            a = get_atf(blob)
            modified = pack_pac(blob, {'string.atf': edit_atf(a, changes)})
            original_members = unpack_pac(blob)[2]
            new_members = unpack_pac(modified)[2]
            assert original_members.keys() == new_members.keys()
            assert all((original_members[k][1] == new_members[k][1] for k in original_members if k != 'string.atf'))
            assert textmap(modified) == {k: changes.get(k, v) for k, v in src.items()}
            output.writestr(name, modified)
            report.append({'arquivo': name, 'alterados': len(changes), 'glifos_ausentes': missing})
    return report

def main():
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest='cmd', required=True)
    a = s.add_parser('export')
    a.add_argument('source', type=pathlib.Path)
    a.add_argument('dest', type=pathlib.Path)
    a = s.add_parser('build')
    a.add_argument('source', type=pathlib.Path)
    a.add_argument('csvdir', type=pathlib.Path)
    a.add_argument('out', type=pathlib.Path)
    a.add_argument('--ascii-test', action='store_true')
    a.add_argument('--allow-missing', action='store_true')
    args = p.parse_args()
    result = export(args.source, args.dest) if args.cmd == 'export' else build(args.source, args.csvdir, args.out, args.ascii_test, args.allow_missing)
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
