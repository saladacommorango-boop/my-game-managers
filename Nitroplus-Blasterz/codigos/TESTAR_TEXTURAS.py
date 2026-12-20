# Teste sintético de compressão, paletas, substituição, hashes e saída separada.
"""Testes autonomos sem arquivos proprietarios. Opcional: passe amostra real."""
import io, os, random, struct, sys, tempfile
from pathlib import Path
from PIL import Image
import nitro_textures as t
import nitro_texture_formats as f

def png(im):
    b=io.BytesIO();im.save(b,format='PNG');return b.getvalue()

def test():
    rng=random.Random(43)
    for raw in [b'\0'*4096,bytes(range(256))*40,bytes(rng.randrange(256) for _ in range(65536)), b'\x03\x02'*8193]:
        enc=t.encode_frame(raw);assert f.decode_frame(enc,len(raw))==raw
    w,h=32,32;n=3;data=[bytes([i])*w*h for i in range(n)]
    pal=bytes(v for i in range(256) for v in (i,i,255-i,255 if i else 0))
    c=[t.encode_frame(p) for p in data]; off=24+12*n+n*1024
    raw=bytearray(struct.pack('<5I',w,h,41,30,n))
    for i,x in enumerate(c):raw.extend(struct.pack('<3I',i*2,off,len(x)));off+=len(x)
    raw.extend(struct.pack('<I',n*2));raw.extend(pal*n);raw.extend(b''.join(c));raw=bytes(raw)
    a=t.assets(raw);assert len(a)==3
    old=t.original_bytes(raw,a[0]);assert t.rebuild(raw,{'frame:0':old})==raw
    edits={'frame:0':t.original_bytes(raw,a[2]),'frame:2':png(Image.new('RGBA',(w,h),(17,42,91,125)))}
    new=t.rebuild(raw,edits);na=t.assets(new);assert len(na)==len(a);assert t.original_bytes(new,na[0])==t.original_bytes(raw,a[2]);assert t.original_bytes(new,na[1])==t.original_bytes(raw,a[1]);assert t.open_image(t.original_bytes(new,na[2])).convert('RGBA').getpixel((0,0))==(17,42,91,125)
    try:t.rebuild(raw,{'frame:1':png(Image.new('RGBA',(w*2,h*2)))})
    except ValueError:pass
    else:raise AssertionError('HD deveria ser recusado')
    orig=png(Image.new('RGBA',(16,16),'blue'));newpng=png(Image.new('RGBA',(16,16),'red'))
    assert t.rebuild(orig,{'image:0':newpng})==newpng
    with tempfile.TemporaryDirectory() as td:
        p=Path(td);root=p/'data';root.mkdir();(root/'testfile').write_bytes(raw)
        assert t.catalog(root)[0]['count']==3
        changes={('testfile',k):v for k,v in edits.items()}; hashes={'testfile':t.sha(raw)}
        t.write_project(p/'edits.nttex',changes,hashes);assert t.read_project(p/'edits.nttex',root)==(changes,hashes)
        session=t.build_files(root,p/'output',changes,hashes);assert (session/'arquivos'/'testfile').read_bytes()==new;assert (root/'testfile').read_bytes()==raw
        (root/'testfile').write_bytes(raw+b'bad')
        try:t.read_project(p/'edits.nttex',root)
        except ValueError:pass
        else:raise AssertionError('Original modificado deve ser recusado')
    print('OK: compressao, paleta, troca de quadros, PNG, HD bloqueado, projeto, hash, saida separada.')
    if len(sys.argv)>1:
        raw=Path(sys.argv[1]).read_bytes();a=t.assets(raw);assert a and a[0]['kind']=='Quadro'
        img=t.original_bytes(raw,a[0]);assert t.rebuild(raw,{a[0]['key']:img})==raw
        if len(a)>1:
            c=t.rebuild(raw,{a[0]['key']:t.original_bytes(raw,a[1])});b=t.assets(c);assert t.original_bytes(c,b[0])==t.original_bytes(raw,a[1]);assert t.original_bytes(c,b[-1])==t.original_bytes(raw,a[-1]);assert [x['frame_id'] for x in a]==[x['frame_id'] for x in b]
        print('OK: amostra real, ida e volta identica, troca de quadros e IDs preservados.')
if __name__=='__main__':test()
