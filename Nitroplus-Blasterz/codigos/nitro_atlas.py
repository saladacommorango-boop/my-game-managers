# Leitura do diretório de atlas indexado e regiões; associação heurística com controles/paletas, sem escrita.
"""Indexed texture banks with separate palette/rectangle control files.
One-entry layout verified on a real bank. Multi-entry layout is a strict
extension hypothesis: validate every span and pixel count before rendering.
All new resources are read-only; no original file is ever written.
"""
import functools, io, struct
from pathlib import Path, PurePosixPath
import nitro_texture_formats as fmt

KIND = 'Atlas indexado'
MAX_BYTES = 128 * 1024 * 1024

def directory(raw):
    if len(raw)<54 or raw[:12]!=b'\0'*12:return None
    n=fmt.u32(raw,12)
    if not 1<=n<=1024 or 16+36*n>=len(raw):return None
    entries=[];end=16+36*n
    for i in range(n):
        p=16+36*i
        reserved,w,h,r1,r2,r3,ident,flags,off,size=struct.unpack_from('<IHH7I',raw,p)
        if reserved or r1 or r2 or r3 or flags!=0xffff0000:return None
        if not (1<=w<=8192 and 1<=h<=8192 and 2<=w*h<=32*1024*1024 and w*h%2==0):return None
        if off!=end or size<4 or size%2 or off+size>len(raw):return None
        entries.append(dict(index=i,w=w,h=h,id=ident,offset=off,size=size));end=off+size
    return entries if end==len(raw) else None

def regions(raw):
    s=fmt.control_sections(raw)
    if not s:return []
    p=s[0]; q=s[1]; n=q['count_field']
    if n>10000 or q['size']!=8+44*n:return []
    out=[]
    for i in range(n):
        pos=q['offset']+8+44*i
        ident,unknown,pal,x,y,w,h,cx,cy,a,b=struct.unpack_from('<11I',raw,pos)
        if pal>=p['count_field'] or not (0<w<=8192 and 0<h<=8192 and x+w<=8192 and y+h<=8192):continue
        po=p['offset']+8+1024*pal
        out.append(dict(index=i,id=ident,palette_index=pal,x=x,y=y,w=w,h=h,record_offset=pos,palette=bytes(raw[po:po+1024])))
    return out

@functools.lru_cache(maxsize=3)
def decode(compressed,w,h):
    return fmt.decode_frame(compressed,w*h)

def plain_assets(raw):
    return [dict(key=f'atlas:{e["index"]}',kind='Atlas (indices em cinza)',frame_id=e['id'],w=e['w'],h=e['h'],offset=e['offset'],size=e['size'],atlas_entry=e,readonly=True,note='Indices originais, sem paleta; tons de cinza nao representam as cores do jogo.') for e in (directory(raw) or [])]

def matching(raw,control):
    entries=directory(raw) or []; rs=regions(control); result=[]
    for r in rs:
        es=[e for e in entries if e['id']==r['id'] and r['x']+r['w']<=e['w'] and r['y']+r['h']<=e['h']]
        if len(es)==1:result.append((es[0],r))
    return result

def paired_assets(atlas,control,selected_is_atlas,other_name,manual=False):
    matches=matching(atlas,control);out=[]
    status='associacao manual' if manual else 'associacao provavel por nome, ID e coordenadas'
    for e,r in matches:
        off,size=(e['offset'],e['size']) if selected_is_atlas else (r['record_offset'],44)
        out.append(dict(key=f'atlas_region:{e["index"]}:{r["index"]}',kind='Regiao colorida',frame_id=r['id'],w=r['w'],h=r['h'],offset=off,size=size,atlas_entry=e,region=r,atlas_raw=None if selected_is_atlas else atlas,readonly=True,note=f'{status}; parceiro: {other_name}; paleta {r["palette_index"]}; recorte ({r["x"]}, {r["y"]}).'))
    return out

def image_bytes(raw,a):
    from PIL import Image
    e=a['atlas_entry'];source=a.get('atlas_raw') or raw
    pixels=decode(bytes(source[e['offset']:e['offset']+e['size']]),e['w'],e['h'])
    if 'region' not in a:
        im=Image.frombytes('L',(e['w'],e['h']),pixels);b=io.BytesIO();im.save(b,format='PNG');return b.getvalue()
    r=a['region'];w=e['w'];x,y=r['x'],r['y'];rw,rh=r['w'],r['h']
    crop=b''.join(pixels[(y+i)*w+x:(y+i)*w+x+rw] for i in range(rh))
    return fmt.frame_png(crop,r['palette'],rw,rh)

def similarity(a,b):
    # The known filenames differ in four positions. Do not select on ID alone:
    # the same texture ID occurs in unrelated control files.
    a=PurePosixPath(a).name;b=PurePosixPath(b).name
    if len(a)!=len(b) or not a:return 0.0
    return sum(x==y for x,y in zip(a,b))/len(a)

# A associação do atlas é uma hipótese baseada em nomes/limites, não identificação definitiva.
def resolve(raw,rel,rows,read):
    is_atlas=bool(directory(raw));is_control=bool(regions(raw))
    if not (is_atlas or is_control):return [],''
    wanted='Controle / paletas' if is_atlas else KIND
    candidates=sorted([(similarity(rel,r['rel']),r['rel']) for r in rows if r['rel']!=rel and r['kind']==wanted and 0<r['size']<=MAX_BYTES],reverse=True)
    valid=[]
    for score,name in candidates[:12]:
        if score<0.72:break
        try:
            other=read(name)
            assets=paired_assets(raw,other,True,name) if is_atlas else paired_assets(other,raw,False,name)
            if assets:valid.append((score,name,assets))
        except (ValueError,OSError,struct.error):continue
    if not valid:return [],'Sem parceiro automatico; use Associar paletas / atlas.'
    if len(valid)>1 and valid[0][0]==valid[1][0]:return [],'Parceiros ambiguos; selecione manualmente.'
    _,name,assets=valid[0]
    return assets,'Parceiro provavel: '+name
