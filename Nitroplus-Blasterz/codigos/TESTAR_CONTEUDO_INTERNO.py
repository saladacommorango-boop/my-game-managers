# Teste sintético de diretórios, contêineres, offsets e validação de dados inválidos.
"""Testes de navegacao interna, sem arquivos de jogo embutidos.
Opcional: passe caminhos de amostras reais para validacao adicional.
"""
import io,struct,sys,zipfile,zlib
from pathlib import Path
from PIL import Image
import nitro_container as c
import nitro_textures as t

def png():
    b=io.BytesIO();Image.new('RGBA',(11,8),(30,70,120,140)).save(b,format='PNG');return b.getvalue()

def make_control():
    sections=[];offsets=[];off=48
    for stride,n in zip(c.STRIDES,(3,3,7,3,3,4,2,4)):
        x=struct.pack('<II',100,n)+b'\0'*(stride*n);offsets.append(off);sections.append(x);off+=len(x)
    return struct.pack('<12I',100,1,0,0,*offsets)+b''.join(sections)

def make_directory(items):
    off=4+8*len(items);pairs=[]
    for x in items:pairs.extend([off,len(x)]);off+=len(x)
    return struct.pack('<%dI'%(1+len(pairs)),len(items),*pairs)+b''.join(items)

def test():
    image=png();ctrl=make_control();n=c.root(ctrl);children=c.expand(n)
    assert len(children)==9 and b''.join(x.bytes() for x in children)==ctrl
    assert sum(x.record_count for x in children[1:])==29
    for section in children[1:]:assert b''.join(x.bytes() for x in c.expand(section))==section.bytes()
    palette=c.expand(children[1])[1];assert t.open_image(c.preview_bytes(palette)).size==(256,256)
    # A nested offset table holding compressed and original content.
    inside=make_directory([b'data'+image,ctrl]);outer=make_directory([zlib.compress(inside),image]);r=c.root(outer);a=c.expand(r)
    assert len(a)==3 and a[1].kind=='Entrada candidata'
    inner=c.expand(a[1])[0];assert inner.bytes()==inside and inner.start==0
    x=c.expand(inner);assert x[1].start==20
    im=c.expand(x[1])[0];assert im.start==24 and c.preview_bytes(im)==image
    assert len(c.expand(x[2]))==9
    assert c.preview_bytes(c.expand(a[2])[0])==image
    # A ZIP with nested members is browsable without extraction to disk.
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('nested/record.bin',inside);z.writestr('image.png',image)
    archive=c.root(b.getvalue());members=c.expand(archive);assert len(members)==2
    assert c.expand(members[0])[0].bytes()==inside
    assert c.preview_bytes(c.expand(c.expand(members[1])[0])[0])==image
    # Reject corrupt pointers and preserve unknown data.
    broken=bytearray(ctrl);struct.pack_into('<I',broken,20,999999);assert c.control_directory(bytes(broken)) is None
    assert c.offset_directory(outer+b'x') is None
    unknown=c.root(b'abcd1234');assert c.expand(unknown)==[] and unknown.bytes()==b'abcd1234'
    print('OK: secoes, registros, paletas, offsets, contêineres aninhados, ZIP, zlib, PNG, limites e dados desconhecidos.')
    for arg in sys.argv[1:]:
        p=Path(arg);raw=p.read_bytes();a=c.expand(c.root(raw,p.name))
        if c.control_directory(raw):
            assert len(a)==9 and b''.join(x.bytes() for x in a)==raw
            for section in a[1:]:
                sub=c.expand(section)
                if sub:assert b''.join(x.bytes() for x in sub)==section.bytes()
            print(f'OK real: {p.name} | 8 secoes, {sum(x.record_count for x in a[1:])} registros')
        elif t.fmt.frame_container(raw):
            count=len(a)-1
            for i in (1,len(a)//2,len(a)-1):
                node=a[i];original=t.assets(raw)[i-1];assert c.preview_bytes(node)==t.original_bytes(raw,original)
            print(f'OK real: {p.name} | {count} quadros, 3 previas comparadas com V1.15')
        else:print(f'Amostra: {p.name} | {len(a)} itens reconhecidos')
if __name__=='__main__':test()
