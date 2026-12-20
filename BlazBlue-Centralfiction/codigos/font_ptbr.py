"""Gerador local ABC/HIP, limitado a letras/dígitos PT-BR.

Usa o atlas original do usuário e rasteriza somente glifos ausentes.
Nenhuma fonte ou textura do jogo é distribuída com o código.
"""
import os
import struct
import unicodedata
from pathlib import Path

ALFABETO = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789ÁÀÂÃÉÊÍÓÔÕÚÜÇáàâãéêíóôõúüç'

def _parts(abc):
    cap = struct.unpack_from('<H', abc, 20)[0]
    end = 22 + 2*(cap+1)
    n = struct.unpack_from('<H', abc, end)[0]
    pos = end+4
    if not n or len(abc) != pos+56*n:
        raise ValueError('ABC incompatível.')
    mapping = list(struct.unpack_from('<'+'H'*(cap+1), abc, 22))
    if any(i >= n for i in mapping):
        raise ValueError('Índice de glifo inválido.')
    records = [abc[pos+24*i:pos+24*(i+1)] for i in range(n)]
    rects = [abc[pos+24*n+32*i:pos+24*n+32*(i+1)] for i in range(n)]
    return mapping, records, rects, abc[end+2:end+4]

def _decode(hip):
    import numpy as np
    if len(hip)<32 or hip[:4] != b'HIP\0' or len(hip[32:])%3:
        raise ValueError('HIP incompatível.')
    w,h = struct.unpack_from('<II',hip,16)
    if not (0<w<=8192 and 0<h<=8192 and w*h<=32*1024*1024):
        raise ValueError('Dimensões do atlas fora do limite.')
    runs=np.frombuffer(hip[32:],dtype=np.uint8).reshape(-1,3)
    if int(runs[:,2].sum()) != w*h:
        raise ValueError('RLE HIP inválido.')
    return np.repeat(runs[:,:2],runs[:,2],axis=0).reshape(h,w,2)

def _encode(hip,pixels):
    import numpy as np
    flat=pixels.reshape(-1,2)
    starts=np.r_[0, np.flatnonzero(np.any(flat[1:]!=flat[:-1],axis=1))+1, len(flat)]
    sizes=np.diff(starts)
    counts=(sizes+254)//255
    colors=np.repeat(flat[starts[:-1]],counts,axis=0)
    lengths=np.full(int(counts.sum()),255,dtype=np.uint8)
    lengths[np.cumsum(counts)-1]=((sizes-1)%255+1).astype(np.uint8)
    body=np.column_stack((colors,lengths)).tobytes()
    result=bytearray(hip[:32])+body
    struct.pack_into('<I',result,8,len(result))
    if not np.array_equal(_decode(result),pixels):
        raise ValueError('Falha na releitura HIP.')
    return bytes(result)

def _system_font(size):
    from PIL import ImageFont
    windir=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
    for name in (str(windir/'arial.ttf'),str(windir/'segoeui.ttf'),'DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(name,size)
        except OSError:
            pass
    raise ValueError('Nenhuma fonte latina local encontrada (Arial, Segoe UI ou DejaVu Sans).')

def generate(abc, hip, required=ALFABETO):
    """Preenche regiões vazias sem substituir nenhum glifo existente."""
    import numpy as np
    from PIL import Image, ImageDraw
    if not set(required)<=set(ALFABETO):
        raise ValueError('Somente alfabeto PT-BR suportado.')
    m,r,t,flag=_parts(abc)
    missing=[c for c in sorted(set(required)) if ord(c)>=len(m) or not m[ord(c)]]
    if not missing:
        return abc, hip, ''
    pix=_decode(hip)
    h,w=pix.shape[:2]
    rects=[struct.unpack('<8I',x) for x in t]
    if any(not(0<=x1<=x2<=w and 0<=y1<=y2<=h) for x1,x2,y1,y2,*_ in rects):
        raise ValueError('Retângulos ABC fora do HIP.')
    cell_h=rects[0][3]-rects[0][2]
    if not 8<=cell_h<=256:
        raise ValueError('Altura da fonte não reconhecida.')
    font=_system_font(max(6,round(cell_h*.77)))
    # Inferir o posicionamento da linha de base pelos glifos latinos originais.
    samples=[]
    for c in 'AEHIMNOXacemnox':
        i=m[ord(c)] if ord(c)<len(m) else 0
        if i:
            x1,x2,y1,y2,*_=rects[i]
            ys=np.where(np.any(pix[y1:y2,x1:x2,1]>32,axis=1))[0]
            if ys.size:
                samples.append(int(ys[-1])+1)
    baseline=round(float(np.median(samples))) if samples else round(cell_h*.82)
    baseline=max(3,min(cell_h-2,baseline))
    start_y=max(x[3] for x in rects)+2
    x,y=1,start_y
    m.extend([0]*max(0,max(map(ord,missing))+1-len(m)))
    for c in missing:
        base=unicodedata.normalize('NFD',c)[0]
        bi=m[ord(base)] if ord(base)<len(m) else 0
        if bi:
            met=struct.unpack('<4f4h',r[bi])[4:]
            nw=rects[bi][1]-rects[bi][0] if bi<len(rects) else max(3,met[1])
        else:
            nw=max(3,round(font.getlength(c))+2)
            met=(0,nw,nw,0)
        nw=max(3,nw)
        if nw>=w-2:
            raise ValueError('Glifo maior que o atlas.')
        while True:
            if x+nw+1>=w:
                x=1;y+=cell_h+2
            if y+cell_h>=h:
                raise ValueError('Sem área livre para todos os glifos PT-BR.')
            if not np.any(pix[y:y+cell_h,x:x+nw]):
                break
            x+=nw+2
        # Rasterização local, mantendo as métricas da letra-base quando existente.
        box=font.getbbox(c,anchor='ls')
        bw=max(1,box[2]-box[0]);bh=max(1,box[3]-box[1])
        glyph=Image.new('L',(bw,bh));ImageDraw.Draw(glyph).text((-box[0],-box[1]),c,font=font,anchor='ls',fill=255)
        top=baseline+box[1]
        gh=min(bh,cell_h-2);gw=min(bw,max(1,nw-1))
        if top<0:top=0
        if top+gh>cell_h:top=cell_h-gh
        glyph=glyph.resize((gw,gh),Image.Resampling.LANCZOS)
        mask=Image.new('L',(nw,cell_h));mask.paste(glyph,((nw-gw)//2,top))
        alpha=np.array(mask)
        if not np.any(alpha):
            raise ValueError('Glifo local vazio: '+c)
        tile=np.stack((np.full_like(alpha,255),alpha),axis=-1)
        tile[alpha==0]=0
        pix[y:y+cell_h,x:x+nw]=tile
        if len(r)>=65535:
            raise ValueError('Limite de glifos ABC.')
        m[ord(c)]=len(r)
        r.append(struct.pack('<4f4h',x/w,y/h,(x+nw)/w,(y+cell_h)/h,*met))
        t.append(struct.pack('<8I',x,x+nw,y,y+cell_h,0,0,0,0))
        rects.append((x,x+nw,y,y+cell_h,0,0,0,0))
        x+=nw+2
    out=abc[:20]+struct.pack('<H',len(m)-1)+struct.pack('<'+'H'*len(m),*m)+struct.pack('<H',len(r))+flag+b''.join(r)+b''.join(t)
    om,orr,ot,_=_parts(abc);nm,nr,nt,_=_parts(out)
    if any(nm[i]!=v for i,v in enumerate(om) if v) or nr[:len(orr)]!=orr or nt[:len(ot)]!=ot:
        raise ValueError('Glifo original alterado.')
    return out,_encode(hip,pix),''.join(missing)

def verify_extension(old_abc,old_hip,new_abc,new_hip):
    """Valida extensões carregadas de projeto, sem permitir mudar o atlas antigo."""
    import numpy as np
    om,orr,ot,of=_parts(old_abc);nm,nr,nt,nf=_parts(new_abc)
    if len(nm)<len(om) or nr[:len(orr)]!=orr or nt[:len(ot)]!=ot or of!=nf:
        raise ValueError('Registros originais da fonte foram alterados.')
    if old_abc[:20]!=new_abc[:20] or old_hip[:8]!=new_hip[:8] or old_hip[12:32]!=new_hip[12:32]:
        raise ValueError('Cabeçalhos de fonte incompatíveis.')
    if any(nm[i]!=v for i,v in enumerate(om) if v):
        raise ValueError('Mapeamento original alterado.')
    added={chr(i) for i,v in enumerate(nm) if v and (i>=len(om) or not om[i])}
    if not added<=set(ALFABETO):
        raise ValueError('Glifos fora do preset PT-BR.')
    a,b=_decode(old_hip),_decode(new_hip)
    if a.shape!=b.shape:
        raise ValueError('Dimensões HIP modificadas.')
    # Qualquer pixel não vazio original permanece byte a byte.
    mask=np.any(a,axis=2)
    if not np.array_equal(a[mask],b[mask]):
        raise ValueError('Pixels originais alterados.')
    # Também preservar toda a região ocupada pelos retângulos originais.
    for raw in ot:
        x1,x2,y1,y2,*_=struct.unpack('<8I',raw)
        if not np.array_equal(a[y1:y2,x1:x2],b[y1:y2,x1:x2]):
            raise ValueError('Região original alterada.')
    return added
