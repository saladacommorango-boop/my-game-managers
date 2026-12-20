# Catálogo, extração, edição de formatos reconhecidos e saída separada; valida hashes antes de reconstruir.
"""Selective texture catalog and experimental binary rebuilding. No in-place edits."""
from pathlib import Path, PurePosixPath
from collections import defaultdict
import hashlib, io, json, mmap, os, struct, zipfile
import nitro_texture_formats as fmt
import nitro_sprite_probe as probe
import nitro_atlas as atlas

MAX_PIXELS=32*1024*1024
MAX_IMPORT=64*1024*1024

def image_module():
    from PIL import Image
    return Image

def sha(raw): return hashlib.sha256(raw).hexdigest()

def source_path(root, rel):
    root=Path(root).resolve(); p=PurePosixPath(rel)
    if p.is_absolute() or not p.parts or '..' in p.parts or '\\' in rel or ':' in rel:
        raise ValueError('Caminho relativo invalido.')
    target=root.joinpath(*p.parts).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError('Arquivo original ausente ou fora da pasta selecionada: '+rel)
    return target

def identify(path):
    size=path.stat().st_size
    if not size: return ('Vazio',0,'')
    with path.open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as d:
        c=fmt.frame_container(d)
        if c: return ('Quadros indexados',len(c['entries']),f"{c['width']}x{c['height']}")
        bank=atlas.directory(d)
        if bank: return (atlas.KIND,len(bank),f"{bank[0]['w']}x{bank[0]['h']}")
        s=fmt.control_sections(d)
        if s: return ('Controle / paletas',s[0]['count_field'],'')
        if d[:4]==b'WBND': return ('Audio',0,'')
        if d[12:16] in (b'DXT1',b'DXT3',b'DXT5'): return ('DXT candidato',0,'')
        for sig,fn in [(fmt.PNG,fmt.png_extent),(b'DDS ',fmt.dds_extent),(b'BM',fmt.bmp_extent)]:
            if d[:len(sig)]==sig:
                result=fn(d,0)
                if result: return ('Imagem padrao',1,f'{result[1]}x{result[2]}')
        kind=probe.classify(d[:16],size,path.name)
        if kind: return (kind,0,'')
        return ('Desconhecido',0,'')

# Percorre os arquivos locais e registra categorias reconhecidas; não extrai tudo para o disco.
def catalog(root, stop=None, progress=None):
    root=Path(root).resolve(); rows=[]
    for base,dirs,names in os.walk(root,followlinks=False):
        dirs[:]=sorted(x for x in dirs if not (Path(base)/x).is_symlink())
        for name in sorted(names):
            if stop is not None and stop.is_set(): return rows
            p=Path(base)/name
            if p.is_symlink() or not p.is_file(): continue
            try:
                size=p.stat().st_size; kind,count,dims=identify(p)
                error=''
            except (OSError,ValueError,struct.error,OverflowError) as exc:
                size=0; kind='Erro'; count=0; dims=''; error=str(exc)
            rows.append(dict(rel=p.relative_to(root).as_posix(),size=size,kind=kind,count=count,dims=dims,error=error))
            if progress and len(rows)%50==0: progress(len(rows))
    return rows

def assets(raw, deep=False):
    c=fmt.frame_container(raw)
    if c:
        return [dict(key=f'frame:{e["index"]}',kind='Quadro',index=e['index'],frame_id=e['frame_id'],w=c['width'],h=c['height'],**{k:e[k] for k in ('offset','size','palette_offset')}) for e in c['entries']]
    bank=atlas.plain_assets(raw)
    if bank:return bank
    out=[]; sections=fmt.control_sections(raw)
    if sections:
        for i in range(sections[0]['count_field']):
            out.append(dict(key=f'palette:{i}',kind='Paleta (candidata)',index=i,w=256,h=256,offset=sections[0]['offset']+8+1024*i,size=1024))
    found=[]
    if deep:
        found=list(fmt.images(raw))
    else:
        for sig,ext,fn in [(fmt.PNG,'png',fmt.png_extent),(b'DDS ','dds',fmt.dds_extent),(b'BM','bmp',fmt.bmp_extent)]:
            if raw[:len(sig)]==sig:
                r=fn(raw,0)
                if r: found.append((0,*r,ext))
    for off,length,w,h,kind,ext in found:
        out.append(dict(key=f'image:{off}',kind=kind,w=w,h=h,offset=off,size=length,ext=ext,whole=off==0 and length==len(raw)))
    return out

def find_asset(raw,key):
    for a in assets(raw,deep=key.startswith('image:')):
        if a['key']==key: return a
    raise ValueError('Recurso nao encontrado: '+key)

def original_bytes(raw,a):
    if 'atlas_entry' in a:return atlas.image_bytes(raw,a)
    off=a['offset']; data=raw[off:off+a['size']]
    if a['kind']=='Quadro':
        po=a['palette_offset']; return fmt.frame_png(fmt.decode_frame(data,a['w']*a['h']),raw[po:po+1024],a['w'],a['h'])
    if a['key'].startswith('palette:'): return fmt.palette_png(data)
    return bytes(data)

def open_image(data):
    Image=image_module()
    with Image.open(io.BytesIO(data)) as im:
        if im.width*im.height>MAX_PIXELS: raise ValueError('Imagem grande demais para este editor.')
        im.load(); return im.copy()

def png_bytes(data):
    if data.startswith(fmt.PNG) and (r:=fmt.png_extent(data,0)) and r[0]==len(data): return data
    im=open_image(data); b=io.BytesIO(); im.save(b,format='PNG'); return b.getvalue()

def replacement_file(path):
    p=Path(path)
    if p.stat().st_size>MAX_IMPORT: raise ValueError('Imagem excede 64 MiB.')
    data=p.read_bytes(); im=open_image(data)
    return data, im.size

def encode_frame(indices):
    """Greedy word-LZ encoder; preserve original decoding semantics."""
    if not indices or len(indices)%2: raise ValueError('Quantidade de pixels deve ser par.')
    words=struct.unpack('<%dH'%(len(indices)//2),indices); n=len(words)
    last={}; out=bytearray(); i=0
    while i<n:
        flag=0; tokens=[]
        for bit in range(15,-1,-1):
            if i==n: break
            # Hash a two-word prefix. A one-word distance may overlap.
            key=(words[i],words[i+1]) if i+1<n else None
            prev=last.get(key,-100000) if key else -100000
            dist=i-prev; length=0
            if i+1<n and words[i]==words[i+1] and i and words[i-1]==words[i]:
                dist=1
            if 1<=dist<=4096:
                limit=min(17,n-i)
                while length<limit and words[i+length]==words[i+length-dist]: length+=1
            if length>=2:
                flag|=1<<bit; tokens.append(((length-2)<<12)|(dist-1)); step=length
            else:
                tokens.append(words[i]); step=1
            for j in range(i,i+step):
                if j+1<n: last[(words[j],words[j+1])]=j
            i+=step
            # Bound dictionary memory for noisy images.
            if len(last)>65536: last={k:v for k,v in last.items() if i-v<=4096}
        out.extend(struct.pack('<%dH'%(1+len(tokens)),flag,*tokens))
    return bytes(out)

def indexed_pixels(data,w,h):
    Image=image_module(); im=open_image(data)
    if im.size!=(w,h): raise ValueError(f'Resolucao diferente: esperado {w}x{h}, recebido {im.width}x{im.height}. HD fica em rascunho.')
    # Exported indexed PNG retains exact palette and indices. RGBA changes
    # require quantization to the actual 256-color container.
    if im.mode!='P': im=im.convert('RGBA').quantize(colors=256,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE)
    rgba=im.getpalette('RGBA')
    if rgba is None: raise ValueError('Paleta ausente.')
    rgba=bytearray(rgba)
    rgba.extend(b'\0'*(1024-len(rgba)))
    tr=im.info.get('transparency')
    if isinstance(tr,int) and 0<=tr<256: rgba[4*tr+3]=0
    elif isinstance(tr,(bytes,bytearray)):
        for i,v in enumerate(tr[:256]): rgba[4*i+3]=v
    return im.tobytes(),bytes(v for i in range(0,1024,4) for v in (rgba[i+2],rgba[i+1],rgba[i],rgba[i+3]))

# Somente formatos editáveis reconhecidos podem ser reconstruídos.
def rebuild(raw,changes):
    """Experimental: change existing image slots, never change dimensions/count/timing."""
    if any(k.startswith(('atlas:','atlas_region:')) for k in changes):raise ValueError('Atlas e regioes: somente leitura nesta versao.')
    c=fmt.frame_container(raw)
    if c:
        entries=c['entries']; w,h=c['width'],c['height']; n=len(entries)
        valid_keys={f'frame:{i}' for i in range(n)}
        if any(k not in valid_keys for k in changes): raise ValueError('Recurso de quadro invalido.')
        out=bytearray(raw[:entries[0]['offset']]); expected={}
        for e in entries:
            i=e['index']; key=f'frame:{i}'; po=e['palette_offset']; a=e['offset']; b=a+e['size']
            compressed=raw[a:b]
            if key in changes:
                pixels,palette=indexed_pixels(changes[key],w,h)
                old=fmt.decode_frame(compressed,w*h)
                if pixels!=old: compressed=encode_frame(pixels)
                if fmt.decode_frame(compressed,w*h)!=pixels: raise ValueError('Falha de verificacao do compressor.')
                out[po:po+1024]=palette; expected[i]=(pixels,palette)
            struct.pack_into('<II',out,20+12*i+4,len(out),len(compressed)); out.extend(compressed)
        checked=fmt.frame_container(out)
        if not checked or any(checked[k]!=c[k] for k in ('width','height','field2','field3','table_end_field')): raise ValueError('Falha estrutural na saida.')
        for e,o in zip(checked['entries'],entries):
            if e['frame_id']!=o['frame_id']: raise ValueError('ID alterado.')
            a=e['offset']; b=a+e['size']; p=e['palette_offset']; i=e['index']
            if i in expected:
                pix,pal=expected[i]
                if fmt.decode_frame(out[a:b],w*h)!=pix or out[p:p+1024]!=pal: raise ValueError('Quadro nao corresponde a edicao.')
            elif out[a:b]!=raw[o['offset']:o['offset']+o['size']] or out[p:p+1024]!=raw[o['palette_offset']:o['palette_offset']+1024]: raise ValueError('Quadro nao editado mudou.')
        return bytes(out)
    out=bytearray(raw); spans=[]
    for key,data in changes.items():
        a=find_asset(raw,key)
        if key.startswith('palette:'): raise ValueError('Paleta candidata: somente leitura.')
        im=open_image(data)
        if im.size!=(a['w'],a['h']): raise ValueError('Dimensoes da textura alteradas; HD ainda nao suportado.')
        ext=a['ext']; detector={'png':fmt.png_extent,'dds':fmt.dds_extent,'bmp':fmt.bmp_extent}[ext]
        if ext=='png':
            if not data.startswith(fmt.PNG): data=png_bytes(data)
        elif not data.startswith(b'DDS ' if ext=='dds' else b'BM'): raise ValueError('Importe uma imagem no formato original '+ext.upper())
        result=detector(data,0)
        if not result or result[0]!=len(data) or result[1:3]!=(a['w'],a['h']) or result[3]!=a['kind']: raise ValueError('Formato de substituicao incompativel.')
        start=a['offset']; end=start+a['size']
        if any(start<y and end>x for x,y in spans): raise ValueError('Recursos sobrepostos.')
        spans.append((start,end))
        if not a['whole'] and len(data)!=a['size']: raise ValueError('Imagem embutida exige o mesmo tamanho binario; ponteiros desconhecidos.')
        if ext=='dds' and data[4:128]!=raw[start+4:start+128]: raise ValueError('Cabecalho DDS diferente; preserve formato e mipmaps originais.')
        out[start:end]=data
    return bytes(out)

def write_project(path,changes,hashes):
    path=Path(path)
    if path.suffix.lower()!='.nttex': raise ValueError('Use extensao .nttex.')
    if not changes: raise ValueError('Nenhuma alteracao para salvar.')
    records=[]
    temp=path.with_name(path.name+'.tmp')
    if temp.exists(): raise ValueError('Arquivo temporario existente; escolha outro nome.')
    try:
        with zipfile.ZipFile(temp,'x',zipfile.ZIP_DEFLATED) as z:
            for i,((rel,key),data) in enumerate(sorted(changes.items())):
                member=f'edit/{i:06d}.bin'; z.writestr(member,data)
                records.append(dict(rel=rel,key=key,member=member,sha256=hashes[rel]))
            z.writestr('project.json',json.dumps(dict(format='nitro-textures-v1',records=records),ensure_ascii=False))
        os.replace(temp,path)
    finally:
        if temp.exists(): temp.unlink()

def read_project(path,root):
    changes={}; hashes={}
    with zipfile.ZipFile(path) as z:
        info=z.getinfo('project.json')
        if info.file_size>8*1024*1024: raise ValueError('Manifesto excessivo.')
        doc=json.loads(z.read(info))
        if doc.get('format')!='nitro-textures-v1': raise ValueError('Projeto incompativel.')
        for r in doc['records']:
            rel=r['rel']; key=r['key']; p=source_path(root,rel)
            if rel not in hashes: hashes[rel]=sha(p.read_bytes())
            if hashes[rel]!=r['sha256']: raise ValueError('Original alterado: '+rel)
            if (rel,key) in changes: raise ValueError('Recurso duplicado no projeto.')
            info=z.getinfo(r['member'])
            if info.file_size>MAX_IMPORT: raise ValueError('Imagem de projeto grande demais.')
            data=z.read(info); open_image(data)
            changes[(rel,key)]=data
    return changes,hashes

# Grava a saída em outra pasta; os arquivos originais são a referência de hash.
def build_files(root,target,changes,hashes,progress=None):
    root=Path(root).resolve(); target=Path(target).resolve()
    if target==root or target.is_relative_to(root) or root.is_relative_to(target): raise ValueError('Escolha uma pasta de saida separada do jogo.')
    if not changes: raise ValueError('Nenhuma edicao pendente.')
    target.mkdir(parents=True,exist_ok=True)
    # Reserve unique output; mark incomplete until every file is verified.
    for i in range(1,100000):
        session=target/f'texturas_build_{i:04d}'
        try: session.mkdir(); break
        except FileExistsError: continue
    else: raise ValueError('Muitas sessoes de saida.')
    marker=session/'INCOMPLETO.txt'; marker.write_text('Nao instalar: geracao ainda nao validada.',encoding='utf-8')
    grouped=defaultdict(dict)
    for (rel,key),data in changes.items(): grouped[rel][key]=data
    result=[]
    for rel,edits in grouped.items():
        if progress: progress(rel)
        raw=source_path(root,rel).read_bytes()
        if sha(raw)!=hashes.get(rel): raise ValueError('Original mudou: '+rel)
        rebuilt=rebuild(raw,edits)
        dest=session/'arquivos'/Path(rel); dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(rebuilt)
        if sha(dest.read_bytes())!=sha(rebuilt): raise IOError('Falha na escrita: '+rel)
        result.append(dict(arquivo=rel,original_sha256=sha(raw),novo_sha256=sha(rebuilt),recursos=list(edits)))
    (session/'manifesto.json').write_text(json.dumps(dict(experimental=True,arquivos=result),indent=2,ensure_ascii=False),encoding='utf-8')
    marker.unlink(); return session
