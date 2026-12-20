# Árvore de regiões e contêineres internos; offsets, limites e expansão sob demanda, somente leitura.
"""V1.16: bounded, read-only, lazy exploration of internal resources.

Offsets refer to the uncompressed source buffer of each node. Unknown record
semantics are not inferred. Candidate offset tables are explicitly labelled.
"""
from dataclasses import dataclass, field
import io
import struct
import zipfile
import zlib
import nitro_texture_formats as fmt
import nitro_textures as nt
import nitro_atlas as atlas

MAX_SOURCE = 512 * 1024 * 1024
MAX_DECOMPRESSED = 64 * 1024 * 1024
MAX_ENTRIES = 10000
MAX_DEPTH = 12
MAX_EMBEDDED = 5000

@dataclass
class Node:
    name: str
    buffer: bytes = field(repr=False)
    start: int = 0
    size: int = 0
    kind: str = 'Binario'
    note: str = ''
    depth: int = 0
    coordinate: str = 'arquivo original'
    asset: dict = field(default=None, repr=False)
    archive_member: int = -1
    record_count: int = -1
    record_stride: int = 0
    section_index: int = -1
    terminal: bool = False
    def __post_init__(self):
        if self.start < 0 or self.size < 0 or self.start + self.size > len(self.buffer):
            raise ValueError('Regiao interna fora dos limites.')
    def bytes(self):
        if self.archive_member >= 0:
            with zipfile.ZipFile(io.BytesIO(self.buffer[self.start:self.start+self.size])) as z:
                entry = z.infolist()[self.archive_member]
                if entry.flag_bits & 1:
                    raise ValueError('Entrada ZIP criptografada; nao suportada.')
                if entry.file_size > MAX_DECOMPRESSED:
                    raise ValueError('Entrada ZIP acima do limite de 64 MiB.')
                with z.open(entry) as fp:
                    data = fp.read(MAX_DECOMPRESSED+1)
                if len(data)!=entry.file_size or len(data)>MAX_DECOMPRESSED:
                    raise ValueError('Entrada ZIP incompleta ou excessiva.')
                return data
        return self.buffer[self.start:self.start+self.size]
    def child(self, name, off, size, **kw):
        if self.archive_member >= 0:
            raise ValueError('Abra a entrada ZIP antes de navegar.')
        if off < 0 or size < 0 or off+size > self.size:
            raise ValueError('Filho fora do contêiner.')
        return Node(name,self.buffer,self.start+off,size,depth=self.depth+1,coordinate=self.coordinate,**kw)
    @property
    def expandable(self):
        return not self.terminal and self.depth < MAX_DEPTH and (self.size>=4 or self.archive_member>=0)


def root(raw,name='Arquivo'):
    if len(raw)>MAX_SOURCE: raise ValueError('Arquivo acima de 512 MiB.')
    return Node(name,raw,0,len(raw),kind='Arquivo original')


def control_directory(data):
    """Validated table of eight 100/version-1 sections, also non-palette cases.
    Record semantics remain unknown; require all offsets and section markers.
    """
    if len(data)<112 or struct.unpack_from('<4I',data)!=(100,1,0,0): return None
    offs=struct.unpack_from('<8I',data,16)
    if offs[0]!=48 or any(x%4 for x in offs) or any(b-a<8 for a,b in zip(offs,offs[1:]+(len(data),))): return None
    records=[]
    for i,(a,b) in enumerate(zip(offs,offs[1:]+(len(data),))):
        if a<48 or a+8>b or b>len(data) or fmt.u32(data,a)!=100: return None
        n=fmt.u32(data,a+4)
        if n>100000: return None
        records.append((a,b-a,n))
    return records

# Record strides match both real samples; only expose individual records when
# the length equation is exact. No names or animation semantics are invented.
STRIDES=(1024,44,136,4,16,12,28,24)


# Reconhece candidatos estruturais; não tratar como confirmação de formato proprietário.
def offset_directory(data):
    """Conservative hypotheses for a count-prefixed directory with absolute
    offsets. Require contiguous, exhaustive spans and exact start of payload.
    A candidate is NOT confirmation of a game-specific archive format.
    """
    if len(data)<20: return None
    n=fmt.u32(data,0)
    if not 2<=n<=MAX_ENTRIES: return None
    # Try offset+length, then count + offset list with explicit end sentinel.
    end=4+8*n
    if end<=len(data):
        items=[struct.unpack_from('<II',data,4+8*i) for i in range(n)]
        pos=end
        for a,s in items:
            if a!=pos or s<4 or a+s>len(data):break
            pos=a+s
        else:
            if pos==len(data):return ('offset/tamanho',items)
    end=4+4*(n+1)
    if end<=len(data):
        offsets=struct.unpack_from('<%dI'%(n+1),data,4)
        if offsets[0]==end and offsets[-1]==len(data) and all(b-a>=4 for a,b in zip(offsets,offsets[1:])):
            return ('offsets + fim',[(a,b-a) for a,b in zip(offsets,offsets[1:])])
    return None


def frame_children(node, data, c):
    entries=c['entries']; n=len(entries)
    out=[node.child('Cabecalho e diretorio',0,24+12*n,kind='Metadados',note='IDs, offsets, tamanhos; campos restantes sem semantica confirmada.',terminal=True)]
    # Show compressed data and palette separately; preview is reconstructed
    # using offsets relative to the original containing frame bank.
    for e in entries[:MAX_ENTRIES]:
        idx=e['index']; a=dict(key=f'frame:{idx}',kind='Quadro',index=idx,frame_id=e['frame_id'],w=c['width'],h=c['height'],offset=e['offset'],size=e['size'],palette_offset=e['palette_offset'])
        a['offset']+=node.start; a['palette_offset']+=node.start
        out.append(node.child(f'Quadro {idx:05d} (ID {e["frame_id"]})',e['offset'],e['size'],kind='Quadro indexado',note=f'{c["width"]} x {c["height"]}; paleta em 0x{a["palette_offset"]:X}',asset=a,terminal=True))
    if n>MAX_ENTRIES:out[0].note+=f' Exibindo os primeiros {MAX_ENTRIES}/{n} quadros.'
    return out


def image_children(node,data):
    out=[]
    for off,length,w,h,kind,ext in fmt.images(data):
        if len(out)>=MAX_EMBEDDED:break
        a=dict(key=f'image:{node.start+off}',kind=kind,w=w,h=h,offset=node.start+off,size=length,ext=ext,whole=False)
        out.append(node.child(f'{kind} @ 0x{node.start+off:X}',off,length,kind='Imagem '+kind,note=f'{w} x {h} | assinatura e tamanho validados',asset=a,terminal=True))
    return sorted(out,key=lambda x:x.start)


def decompress_single(data):
    """A single exact zlib/gzip stream only; bounded output, no trailing data."""
    if data.startswith(b'\x1f\x8b\x08'): mode=31; label='GZIP'
    elif len(data)>=2 and data[0]&15==8 and data[0]>>4<=7 and ((data[0]<<8)|data[1])%31==0 and not data[1]&32:mode=15;label='ZLIB'
    else:return None
    try:
        decoder=zlib.decompressobj(mode)
        out=decoder.decompress(data,MAX_DECOMPRESSED+1)
        if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail or len(out)>MAX_DECOMPRESSED:return None
        return label,out
    except zlib.error:return None


# Expansão sob demanda dos nós com limites de segurança.
def expand(node, scan_images=True):
    """Return direct children only. The UI expands them lazily on demand."""
    if not node.expandable:return []
    data=node.bytes()
    if node.archive_member>=0:
        return [Node('Conteudo descomprimido',data,0,len(data),kind='Entrada ZIP aberta',note='Offsets relativos a esta entrada descomprimida.',coordinate=node.coordinate+' / '+node.name,depth=node.depth+1)]
    if node.section_index>=0:
        n=node.record_count; stride=node.record_stride
        if n and stride and n<=MAX_ENTRIES and 8+n*stride==len(data):
            out=[node.child('Cabecalho da secao',0,8,kind='Metadados',terminal=True)]
            for i in range(n):
                off=8+i*stride
                if node.section_index==0 and stride==1024:
                    a=dict(key=f'palette:{i}',kind='Paleta (candidata)',w=256,h=256,offset=node.start+off,size=1024)
                    out.append(node.child(f'Paleta {i:04d}',off,stride,kind='Paleta BGRA (candidata)',asset=a,terminal=True,note='256 cores; interpretacao BGRA.'))
                else:
                    out.append(node.child(f'Registro {i:05d}',off,stride,kind='Registro binario',note='Campos sem significado confirmado.',terminal=True))
            return out
        # Unknown record layout: expose payload itself, no guessed splitting.
        return [node.child('Cabecalho da secao',0,8,kind='Metadados',terminal=True),node.child('Dados da secao',8,len(data)-8,kind='Binario',note='Layout dos registros ainda nao confirmado.')] if len(data)>8 else []
    c=fmt.frame_container(data)
    if c:return frame_children(node,data,c)
    aa=atlas.plain_assets(data)
    if aa:
        out=[node.child('Cabecalho e diretorio do atlas',0,aa[0]['offset'],kind='Metadados',terminal=True)]
        for a in aa:
            a['atlas_entry']=dict(a['atlas_entry'],offset=a['offset']+node.start)
            out.append(node.child(f'Atlas {a["frame_id"]} - {a["w"]} x {a["h"]}',a['offset'],a['size'],kind='Atlas em cinza',note=a['note'],asset=a,terminal=True))
        return out
    s=control_directory(data)
    if s:
        out=[node.child('Cabecalho / tabela de offsets',0,48,kind='Metadados',terminal=True)]
        for i,(off,size,n) in enumerate(s):
            stride=STRIDES[i] if size==8+n*STRIDES[i] else 0
            label='Paletas (candidatas)' if i==0 and stride==1024 else f'Secao {i}'
            out.append(node.child(label,off,size,kind='Secao interna',record_count=n,record_stride=stride,section_index=i,note=f'Contagem no cabecalho: {n}; '+(f'registros de {stride} bytes' if stride else 'layout nao identificado')))
        return out
    if data.startswith((b'PK\x03\x04',b'PK\x05\x06')):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                info=z.infolist()
                if len(info)>MAX_ENTRIES:raise ValueError('ZIP com mais de 10000 entradas; limite de seguranca.')
                return [node.child(f'{i:05d} | {m.filename}',0,node.size,kind='Entrada ZIP',archive_member=i,note=f'{m.file_size:,} bytes descomprimidos; {m.compress_size:,} comprimidos',terminal=m.file_size>MAX_DECOMPRESSED or bool(m.flag_bits&1)) for i,m in enumerate(info) if not m.is_dir()]
        except zipfile.BadZipFile:pass
    decompressed=decompress_single(data)
    if decompressed:
        label,raw=decompressed
        return [Node('Conteudo '+label,raw,0,len(raw),kind='Fluxo descomprimido',note='Fluxo completo validado; offsets relativos ao conteudo descomprimido.',coordinate=node.coordinate+' / '+label,depth=node.depth+1)]
    # An actual standard image is a leaf, even if it has a count-looking header.
    for sig,ext,fn in [(fmt.PNG,'png',fmt.png_extent),(b'DDS ','dds',fmt.dds_extent),(b'BM','bmp',fmt.bmp_extent)]:
        if data.startswith(sig):
            r=fn(data,0)
            if r and r[0]==len(data):
                a=dict(key=f'image:{node.start}',kind=r[3],w=r[1],h=r[2],offset=node.start,size=r[0],ext=ext,whole=False)
                return [node.child(r[3],0,len(data),kind='Imagem '+r[3],asset=a,terminal=True,note=f'{r[1]} x {r[2]}')]
    d=offset_directory(data)
    if d:
        layout,spans=d
        out=[node.child('Diretorio candidato',0,spans[0][0],kind='Hipotese de formato',note=layout+'; estrutura exata, significado nao confirmado.',terminal=True)]
        out.extend(node.child(f'Entrada candidata {i:05d}',off,size,kind='Entrada candidata',note='Divisao por offsets plausivel, nao confirmada.') for i,(off,size) in enumerate(spans))
        return out
    return image_children(node,data) if scan_images else []


def paired_children(node,assets):
    return [node.child(f'Regiao {a["region"]["index"]:04d} - {a["w"]} x {a["h"]}',a['offset'],a['size'],kind='Regiao colorida',note=a['note'],asset=a,terminal=True) for a in assets]

def preview_bytes(node):
    if not node.asset:raise ValueError('Este item nao possui uma imagem decodificada.')
    if node.asset['key'].startswith('palette:'):
        raw=node.bytes(); raw=bytes(v for i in range(0,len(raw),4) for v in (raw[i+2],raw[i+1],raw[i],raw[i+3]))
        return fmt.palette_png(raw)
    return nt.original_bytes(node.buffer,node.asset)


def metadata(node,limit=256):
    if node.archive_member>=0:
        return node.note+'\n\nExpanda para descomprimir a entrada; o offset interno ainda nao e conhecido.'
    data=node.buffer[node.start:node.start+min(limit,node.size)]
    lines=[f'{node.kind} | {node.size:,} bytes',f'Offset: {node.start} (0x{node.start:X}) em {node.coordinate}',node.note,'','Hexadecimal (inicio):']
    for i in range(0,len(data),16):
        s=data[i:i+16];lines.append(f'{node.start+i:08X}  {s.hex(" "):47s}  '+''.join(chr(x) if 32<=x<127 else '.' for x in s))
    if node.kind=='Registro binario' and len(data)%4==0:
        lines+=['','Campos uint32 LE (sem interpretacao):',' | '.join(map(str,struct.unpack('<%dI'%(len(data)//4),data)))]
    return '\n'.join(lines)
