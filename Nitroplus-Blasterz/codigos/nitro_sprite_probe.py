# Triagem de candidatos a sprites por cabeçalho e metadados; não confirma formatos desconhecidos.
"""Read-only hypotheses and bounded sample collection for sprite research."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import struct
import tempfile
import zipfile

# Exact names from the user's scan.csv. These are leads, not confirmed sprites.
SAMPLES = (
    ('zfuJblNg03nxmDjj0Hi32CYP00Wh200cf', 'C: possible data associated with first palette sample'),
    ('zfuJblNg02nxmDjj0Hi32CYP00Wh300cf', 'C: second possible related data file'),
    ('zfuJblNg03nxmDjc0Hi32CYP00Wh600nx', 'C: original palette/control sample'),
    ('zfuJblNg02nxmDjc0Hi32CYP00Wh700nx', 'C: similar palette/control sample'),
    ('0100sHoio0Ej1rpYL0gvWq4SQd2l0Hku0wJ', 'C: independent possible image data'),
    ('0100lHgio0Ej1rpYL0gvWq8SQd2w0Hku0wJ', 'C: independent similar control file'),
    ('nzkaptwu0pi00iik0zzkpqii00tbxiN', 'A: representative record bank'),
    ('h0toeccuevjtn06qv5e00ccjec04c', 'B: representative sequential-index bank'),
)
C_NAMES = {n for n,why in SAMPLES if why.startswith('C:') and ('data' in why)}
KINDS = ('Candidato A / banco','Candidato B / indices','Candidato C / paletas')
MAX_SAMPLE=12*1024*1024
MAX_TOTAL=32*1024*1024

def classify(header, size, name=''):
    if len(header)<16: return None
    a,b,c,d=struct.unpack_from('<4I',header)
    if a==0 and b in (2,3,4) and c==3 and 1<=d<=100000 and size>=256*1024:
        return KINDS[0]
    if header[:16]==struct.pack('<8H',*range(1,9)) and size>=256*1024:
        return KINDS[1]
    if name in C_NAMES and a==b==c==0 and d==1:
        return KINDS[2]
    return None

def collect(root, rows, destination, progress=None):
    """Collect originals by name, with explicit bounds, no writes in game folder."""
    root=Path(root).resolve(); destination=Path(destination).resolve()
    if destination.is_relative_to(root):
        raise ValueError('Salve o ZIP fora da pasta do jogo.')
    # Prefer exact relative path (flat data directory); reject ambiguous basenames.
    by_name={}
    for row in rows:
        rel=row['rel']; by_name.setdefault(PurePosixPath(rel).name,[]).append(rel)
    manifest={'version':'1.15','purpose':'Investigacao de sprites; formatos nao confirmados', 'files':[], 'missing':[], 'total_bytes':0}
    chosen=[]
    for name,why in SAMPLES:
        rels=by_name.get(name,[])
        if len(rels)!=1:
            manifest['missing'].append({'name':name,'reason':'ausente ou duplicado'});continue
        rel=rels[0]; pp=PurePosixPath(rel)
        if pp.is_absolute() or '..' in pp.parts or '\\' in rel or ':' in rel:
            manifest['missing'].append({'name':name,'reason':'caminho invalido'});continue
        p=root.joinpath(*pp.parts).resolve()
        if not p.is_relative_to(root) or not p.is_file():
            manifest['missing'].append({'name':name,'reason':'original ausente ou fora da pasta'});continue
        size=p.stat().st_size
        if not 0<size<=MAX_SAMPLE or manifest['total_bytes']+size>MAX_TOTAL:
            manifest['missing'].append({'name':name,'reason':'limite de tamanho'});continue
        chosen.append((p,rel,why,size));manifest['total_bytes']+=size
    if not chosen:
        raise ValueError('Nenhuma amostra deste catalogo foi localizada. Verifique a pasta de recursos.')
    destination.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(prefix='nitro_probe_',suffix='.zip',dir=destination.parent);os.close(fd)
    try:
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            for p,rel,why,size in chosen:
                with p.open('rb') as f:raw=f.read(MAX_SAMPLE+1)
                if len(raw)!=size:raise ValueError('Arquivo mudou durante coleta: '+rel)
                z.writestr('amostras/'+rel,raw)
                manifest['files'].append({'rel':rel,'reason':why,'size':size,'header':raw[:64].hex(' '),'sha256':hashlib.sha256(raw).hexdigest()})
                if progress:progress(len(manifest['files']),len(chosen))
            z.writestr('manifesto.json',json.dumps(manifest,ensure_ascii=False,indent=2))
        os.replace(temp,destination)
    finally:
        if os.path.exists(temp):os.unlink(temp)
    return manifest
