# -*- coding: utf-8 -*-
# GKariel Mods — V006 Beta; código formatado e documentado para manutenção.
"""Testes locais de leitura, edição, formatos e exportação.
Exige amostras fornecidas pelo usuário; nenhum arquivo original acompanha o projeto."""
import tempfile, zipfile, sys, json
from pathlib import Path
from unified import UnifiedProject, sha
from manager_core import csv_write
from bbcf_text import unpack_pac, textmap

def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('Expected rejection')

def run(source):
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        game = root / 'game'
        (game / 'data').mkdir(parents=True)
        with zipfile.ZipFile(source) as z:
            paths = [n for n in z.namelist() if n.endswith('/tutorial_text.pac') or n.endswith('/charsele_text.pac')]
            for p in paths:
                out = game / p
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(z.read(p))
        assert len(paths) == 2
        orig = {n: (game / n).read_bytes() for n in paths}
        tutorial = next((p for p in paths if p.endswith('/tutorial_text.pac')))
        jp_path = game / tutorial.replace('/eng/', '/jpn/')
        jp_path.parent.mkdir(parents=True, exist_ok=True)
        jp_path.write_bytes(orig[tutorial])
        dcc = game / tutorial.replace('tutorial_text.pac', 'dcc_text1.pac')
        dcc.write_bytes(orig[tutorial])
        (game / 'data' / 'random.png').write_bytes(b'not a texture parser input')
        p, skip = UnifiedProject.from_source(game)
        assert len(p.docs) == 3 and (not any(('dcc_text1.pac' in x for x in skip)))
        locked = p.docs[tutorial.replace('tutorial_text.pac', 'dcc_text1.pac')]
        assert not any((locked.editable(r, True) for r in locked.rows))
        reject(p.mod_files)
        d = p.docs[tutorial]
        row = next((r for r in d.rows if r['status'] != 'PRESERVAR' and (not r['id'].startswith(('NAME_', 'CHID_'))) and ('^' not in r['eng']) and (d.glyphs >= set('Teste')) and (r['eng'] != 'Teste')))
        assert row['jpn'] == row['eng']
        reject(lambda: d.update(row, 'Teste ^invalid;'))
        reject(lambda: d.update(row, 'Teste\x00'))
        reject(lambda: p.import_csvs([('tutorial_text.csv', csv_write([dict(row, eng='INCORRETO', ptbr='Teste')]))]))
        assert p.import_csvs([('tutorial_text.csv', csv_write([dict(row, ptbr='Teste')]))]) == 1
        f = p.mod_files()
        assert set(f) == {d.key}
        oldmap = textmap(orig[d.key])
        newmap = textmap(f[d.key])
        assert oldmap.keys() == newmap.keys()
        assert {k for k in oldmap if oldmap[k] != newmap[k]} == {row['id']} and newmap[row['id']] == 'Teste'
        old = unpack_pac(orig[d.key])[2]
        now = unpack_pac(f[d.key])[2]
        assert old.keys() == now.keys() and all((old[k][1] == now[k][1] for k in old if k != 'string.atf'))
        saved = root / 'p.bbcfproj'
        p.save(saved)
        loaded = UnifiedProject.load(saved)
        assert loaded.mod_files() == f
        for assets in ([], [{'path': 'data/example.pac'}]):
            legacy = root / ('old-text.zip' if not assets else 'old-texture.zip')
            with zipfile.ZipFile(saved) as z, zipfile.ZipFile(legacy, 'w') as dst:
                for n in z.namelist():
                    data = z.read(n)
                    if n == 'manifest.json':
                        m = json.loads(data)
                        m['schema'] = 2
                        m['assets'] = assets
                        data = json.dumps(m).encode()
                    dst.writestr(n, data)
            if assets:
                reject(lambda: UnifiedProject.load(legacy))
            else:
                assert UnifiedProject.load(legacy).mod_files() == f
        manual = root / 'manual.zip'
        installer = root / 'installer.zip'
        loaded.export_mod(manual)
        loaded.export_mod(installer, True)
        with zipfile.ZipFile(manual) as z:
            assert z.testzip() is None
            assert set(z.namelist()) == set(f) | {'LEIA-ME.txt', 'manifest.json'}
            m = json.loads(z.read('manifest.json'))
            for x in m['files']:
                assert x['original_sha256'] == sha(orig[x['path']]) and x['modified_sha256'] == sha(f[x['path']])
        with zipfile.ZipFile(installer) as z:
            assert z.testzip() is None and {'INSTALAR.bat', 'RESTAURAR.bat', 'instalador.ps1'} <= set(z.namelist())
            assert set((n for n in z.namelist() if n.startswith('data/'))) == set(f)
        reject(lambda: loaded.export_mod(manual))
        reject(lambda: loaded.export_pac(game / tutorial, d.key))
        assert all(((game / n).read_bytes() == v for n, v in orig.items()))
        d.reset(row)
        reject(p.mod_files)
    full, sk = UnifiedProject.from_source(source)
    original, origskip = UnifiedProject.from_source(sys.argv[2])
    assert len(full.docs) == 39 and len(original.docs) == 17
    idpath = 'data/localize/eng_idlist.txt'
    d = original.docs[idpath]
    assert len(d.rows) == 6144 and len(d.glyphs) > 0
    row = next((r for r in d.rows if d.editable(r) and r['eng'] not in ('Teste', '') and (not any((c in r['eng'] for c in ('^', '\r', '\n')))) and (set('Teste') <= d.glyphs)))
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        new = root / 'future.zip'
        pac = next((x for x in original.docs.values() if 'text_ac_act1' in x.key))
        with zipfile.ZipFile(new, 'w') as z:
            z.writestr('data/Future/Undiscovered/new_archive.pac', pac.base)
            z.writestr(idpath, d.base + 'FUTURE_TEST_ID\r\nNew text\r\n'.encode('utf-16le'))
            z.writestr('data/localize/eng_glyph.abc', d.font_blob)
        future, _ = UnifiedProject.from_source(new)
        assert len(future.docs) == 2 and 'FUTURE_TEST_ID' in future.docs[idpath].byid
        assert len(future.docs['data/Future/Undiscovered/new_archive.pac'].rows) == len(pac.rows)
        d.update(row, 'Teste')
        from manager_core import idlist_map, idlist_parse
        patched = d.build()
        old_lines, pairs = idlist_parse(d.base)
        new_lines, new_pairs = idlist_parse(patched)
        assert len(old_lines) == len(new_lines) and list(pairs) == list(new_pairs)
        assert {i for i, (x, y) in enumerate(zip(old_lines, new_lines)) if x != y} == {pairs[row['id']][0]}
        assert idlist_map(patched)[row['id']] == 'Teste'
        reject(lambda: d.update(row, 'Teste^n;'))
        reject(lambda: d.update(row, 'Teste\nOutra linha'))
        assert set(original.mod_files()) == {idpath}
        project = root / 'original.bbcfproj'
        original.save(project)
        reloaded = UnifiedProject.load(project)
        assert reloaded.mod_files() == original.mod_files() and reloaded.docs[idpath].font_blob == d.font_blob
        out = root / 'menus.zip'
        reloaded.export_mod(out, True)
        with zipfile.ZipFile(out) as z:
            assert z.read(idpath) == patched and set((x for x in z.namelist() if x.startswith('data/'))) == {idpath}
    coverage = set(full.docs) | set(original.docs)
    count = sum((len((full.docs.get(k) or original.docs[k]).rows) for k in coverage))
    result = {'V132': {'arquivos': len(full.docs), 'registros': sum(full.stats().values()), 'avisos': sk}, 'originais_reais_recuperados': {'arquivos': len(original.docs), 'registros': sum(original.stats().values()), 'avisos': origskip}, 'cobertura_combinada': {'arquivos': len(coverage), 'registros': count, 'observacao': 'União de amostras distintas; não corresponde à instalação Steam completa.'}, 'testes': ['leitura PAC original e traduzido', 'associação JP por ID', 'importação CSV por ID', 'bloqueio de comandos inválidos', 'preservação dos membros não textuais e IDs', 'salvar/reabrir projeto', 'migração V002 somente textos', 'rejeição V002 com texturas', 'mod ZIP manual e instalador: conteúdo e SHA256', 'DCC e receitas somente leitura', 'IDLIST UTF-16LE e linhas preservadas, exportação somente TXT', 'descoberta de PAC em pasta desconhecida e ID novo simulado'], 'resultado': 'OK', 'nao_testado': ['instalação Steam completa', 'execução do instalador no Windows', 'interface gráfica em Windows', 'renderização e comportamento no jogo']}
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    run(sys.argv[1])
