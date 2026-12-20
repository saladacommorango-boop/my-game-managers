# Teste sintético de associação, regiões coloridas, offsets e proibição de reinserção de atlas.
"""Testes do atlas indexado. Para validacao real, passe atlas e controle."""
import io,struct,sys,tempfile
from pathlib import Path
from PIL import Image
import nitro_atlas as a
import nitro_textures as t
import nitro_container as c

def synthetic():
    w,h=32,16; pix=bytes(range(256))*2; encoded=t.encode_frame(pix)
    atlas=struct.pack('<4I',0,0,0,1)+struct.pack('<IHH7I',0,w,h,0,0,0,41,0xffff0000,52,len(encoded))+encoded
    pal=bytes(v for i in range(256) for v in (i,0,255-i,255 if i else 0))
    sections=[struct.pack('<II',100,1)+pal,struct.pack('<II11I',100,1,41,0,0,0,0,16,16,8,8,1,1)]+[struct.pack('<II',100,0)]*6
    off=48; offsets=[]
    for s in sections:offsets.append(off);off+=len(s)
    ctrl=struct.pack('<12I',100,1,0,0,*offsets)+b''.join(sections)
    return atlas,ctrl

def check(raw,ctrl,aname,cname,expected):
    bank=a.directory(raw);assert bank
    assets=a.paired_assets(raw,ctrl,True,cname);assert len(assets)==len(expected)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);(root/aname).write_bytes(raw);(root/cname).write_bytes(ctrl)
        rows=t.catalog(root);assert {x['kind'] for x in rows}=={a.KIND,'Controle / paletas'}
        read=lambda rel:(root/rel).read_bytes()
        for source,name in [(raw,aname),(ctrl,cname)]:
            paired,msg=a.resolve(source,name,rows,read);assert len(paired)==len(expected),msg
            nodes=c.paired_children(c.root(source),paired)
            for item,node,dim in zip(paired,nodes,expected):
                original=t.original_bytes(source,item)
                assert t.open_image(original).size==dim
                assert c.preview_bytes(node)==original
            assert 'Parceiro provavel' in msg
        plain=t.assets(raw)[0];assert t.open_image(t.original_bytes(raw,plain)).size==(bank[0]['w'],bank[0]['h'])
        assert c.preview_bytes(c.expand(c.root(raw))[1])==t.original_bytes(raw,plain)
        try:t.rebuild(raw,{plain['key']:t.original_bytes(raw,plain)})
        except ValueError:pass
        else:raise AssertionError('Atlas nao pode ser reimportado ainda')
        # A nested bank must retain offsets relative to the original buffer.
        prefix=b'abcd1234';n=c.Node('nested',prefix+raw,8,len(raw));assert c.preview_bytes(c.expand(n)[1])==t.original_bytes(raw,plain)
        assert a.directory(raw+b'x') is None
    return assets

if __name__=='__main__':
    raw,ctrl=synthetic();check(raw,ctrl,'test_bank_001','test_pale_001',[(16,16)])
    print('OK: catalogo, associacao bilateral, PNG, offsets aninhados, bloqueio de escrita, dados invalidos.')
    if len(sys.argv)==3:
        p,q=map(Path,sys.argv[1:]);assets=check(p.read_bytes(),q.read_bytes(),p.name,q.name,[(1020,720),(640,360),(260,720)])
        print('OK real: atlas de 2048x2048; tres regioes coloridas; ambos os arquivos abrem as imagens.')
