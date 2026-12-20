"""Teste local com ZIP de originais fornecido pelo usuário, sem dados do jogo no código."""
import sys, tempfile, zipfile
from pathlib import Path
from unified import UnifiedProject,sha
from manager_core import ALPHABET, IdListDocument
from bbcf_text import unpack_pac,textmap
from font_ptbr import verify_extension

def run(source):
    with tempfile.TemporaryDirectory() as td:
        root=Path(td); src=root/'originals.zip'
        # Uma fonte PAC real fornece um par ABC/HIP para o teste de menu fictício.
        with zipfile.ZipFile(source) as z, zipfile.ZipFile(src,'w') as out:
            n=next(n for n in z.namelist() if n.endswith('/eng/text_ac_act3.pac'))
            raw=z.read(n); members=unpack_pac(raw)[2]
            out.writestr(n,raw)
            out.writestr('data/dcc/eng/dcc_text1.pac',raw)
            out.writestr('data/localize/eng_glyph.abc',members['font.abc'][1])
            out.writestr('data/localize/eng_glyph.hip',members['font.hip'][1])
            out.writestr('data/localize/eng_idlist.txt','TESTE\r\nTest\r\n'.encode('utf-16'))
        p,_=UnifiedProject.from_source(src)
        report=p.generate_ptbr()
        assert all('NÃO GERADO' not in s for _,s in report),report
        d=p.docs[n];m=p.docs['data/localize/eng_idlist.txt']
        assert set(ALPHABET)<=d.glyphs and set(ALPHABET)<=m.glyphs
        assert not getattr(p.docs['data/dcc/eng/dcc_text1.pac'],'font_patch',None)
        row=next(r for r in d.rows if d.editable(r) and not r['id'].startswith('NAME_') and '^' not in r['eng'])
        d.update(row,'Ação, café e coração.')
        m.update(m.rows[0],'Ação, café e coração.')
        dst=root/'mod.zip';p.export_mod(dst,True)
        with zipfile.ZipFile(dst) as z:
            assert n in z.namelist() and 'data/localize/eng_glyph.abc' in z.namelist() and 'data/localize/eng_glyph.hip' in z.namelist()
            assert 'data/dcc/eng/dcc_text1.pac' not in z.namelist()
            assert textmap(z.read(n))[row['id']]=='Ação, café e coração.'
            verify_extension(members['font.abc'][1],members['font.hip'][1],z.read('data/localize/eng_glyph.abc'),z.read('data/localize/eng_glyph.hip'))
            assert z.testzip() is None
        proj=root/'test.bbcfproj';p.save(proj);q=UnifiedProject.load(proj)
        assert q.mod_files()==p.mod_files()
        assert q.originals==p.originals and sha(d.base)==sha(raw)
        assert not q.generate_ptbr()  # idempotente
        print('OK: fonte PAC, menu ABC/HIP, texto acentuado, DCC protegido, ZIP/instalador e projeto.')
if __name__=='__main__':run(sys.argv[1])
