# Criação e verificação de deltas NTPD; injeta manifesto e patches novos no modelo HTML.
"""Exportador de instaladores diferenciais NTPD para navegador.

Requer arquivos originais verificados e revisão do editor. Não inclui arquivos
completos do jogo; apenas operações binárias de cópia/literal comprimidas.
"""
import base64
import gzip
import json
import re
import struct
import zipfile
from pathlib import Path
import nitro_core as core

NAMES = [('texto', core.EN_NAME, 'texto.ptbz'),
         ('fonte_menu', core.FONT03_NAME, 'fonte_menu.ptbz'),
         ('fonte_dialogo', core.FONT04_NAME, 'fonte_dialogo.ptbz')]
TEMPLATE = Path(__file__).parent / 'MODELO_INSTALADOR.html'


# Gera operações de cópia do original e literais novos, sem distribuir o arquivo original completo.
def make_delta(source, target):
    """NTPD v1: procura trechos preservados em quaisquer deslocamentos binários."""
    if len(source)>core.MAX_FILE_SIZE or len(target)>core.MAX_FILE_SIZE:
        raise ValueError('Arquivo acima do limite de segurança')
    # Âncoras de 16 bytes em posições múltiplas de 4 no original. O destino
    # avança byte a byte: inserções de comprimento arbitrário não quebram a
    # sincronização e evitamos embutir quase todo o arquivo proprietário.
    width=16
    index={}
    for i in range(0,max(0,len(source)-width+1),4):
        key=source[i:i+width]
        bucket=index.setdefault(key,[])
        if len(bucket)<8:bucket.append(i)
    ops=[]; pending=bytearray(); p=0
    def flush_literal():
        if pending:
            ops.append((1,bytes(pending)))
            pending.clear()
    while p<len(target):
        candidates=index.get(target[p:p+width],()) if p+width<=len(target) else ()
        best=(0,0)
        for off in candidates:
            n=width
            while p+n<len(target) and off+n<len(source) and target[p+n]==source[off+n]:
                n+=1
            if n>best[1]:best=(off,n)
        if best[1]>=width:
            flush_literal()
            off,n=best
            if ops and ops[-1][0]==0 and ops[-1][1]+ops[-1][2]==off:
                ops[-1]=(0,ops[-1][1],ops[-1][2]+n)
            else:ops.append((0,off,n))
            p+=n
        else:
            pending.append(target[p]);p+=1
    flush_literal()
    buf=bytearray(struct.pack('<4sIII',b'NTPD',1,len(source),len(target)))
    for op in ops:
        if op[0]==0: buf += struct.pack('<BII',0,op[1],op[2])
        else: buf += struct.pack('<BI',1,len(op[1])) + op[1]
    return bytes(buf),len(ops)


# Reconstrói o destino e recusa operações fora dos limites.
def apply_delta(source, data):
    if len(data)<16: raise ValueError('Patch truncado')
    magic,vers,nsource,ndest=struct.unpack_from('<4sIII',data)
    if magic!=b'NTPD' or vers!=1 or nsource!=len(source) or ndest>core.MAX_FILE_SIZE:
        raise ValueError('Cabeçalho NTPD inválido')
    out=bytearray(); p=16
    while p<len(data):
        op=data[p];p+=1
        if op==0:
            if p+8>len(data):raise ValueError('Operação de cópia truncada')
            off,n=struct.unpack_from('<II',data,p);p+=8
            if off+n>len(source):raise ValueError('Cópia excede original')
            out+=source[off:off+n]
        elif op==1:
            if p+4>len(data):raise ValueError('Operação literal truncada')
            n,=struct.unpack_from('<I',data,p);p+=4
            if p+n>len(data):raise ValueError('Literal truncado')
            out+=data[p:p+n];p+=n
        else: raise ValueError('Operação desconhecida')
        if len(out)>ndest: raise ValueError('Patch acima do comprimento de destino')
    if len(out)!=ndest:raise ValueError('Destino com tamanho incorreto')
    return bytes(out)


# Gera a carga diferencial do projeto atual e substitui os dois campos do modelo HTML.
def export_installer(base, en, jp, translations, erasures, output, title='Nitroplus Blasterz - Tradução Comunitária', version='1.0'):
    """Cria ZIP novo em local seguro. Falha antes de gravar se faltar original."""
    if not TEMPLATE.is_file(): raise FileNotFoundError('Modelo HTML de instalador ausente')
    original_root, current_en, current_jp = core.load_backup_sources(base)
    if not core.same_structure(en,current_en) or not core.same_structure(jp,current_jp):
        raise ValueError('Backup original mudou após abertura')
    title=str(title).strip(); version=str(version).strip()
    if not title or len(title)>100 or not version or len(version)>30:
        raise ValueError('Título ou versão inválidos')
    if any(c in title+version for c in '<>\r\n'):
        raise ValueError('Título/versão não podem ter caracteres de HTML')
    dest=Path(output).resolve()
    if dest.exists():raise FileExistsError('O ZIP de destino já existe; não sobrescreveremos')
    if original_root in dest.parents: raise ValueError('Escolha um destino fora da pasta de originais')
    text, changed, warnings=core.make_build(en,translations,erasures)
    targets={core.EN_NAME:text,
             core.FONT03_NAME:core.patch_font03(core.read_known(original_root/core.FONT03_NAME,core.FONT03_NAME)),
             core.FONT04_NAME:core.patch_font04(core.read_known(original_root/core.FONT04_NAME,core.FONT04_NAME))}
    manifest={'versao':title+' '+version,'historico_base':'Instalador comunitário produzido pelo Editor Nitroplus', 'arquivos':{}}
    compressed={}; embeds={}
    for key,name,patch_file in NAMES:
        original=core.read_known(original_root/name,name)
        target=targets[name]
        delta,count=make_delta(original,target)
        if apply_delta(original,delta)!=target:
            raise AssertionError('Falha na reconstrução do patch '+key)
        gz=gzip.compress(delta,compresslevel=9,mtime=0)
        if apply_delta(original,gzip.decompress(gz))!=target:
            raise AssertionError('Falha de verificação do ZIP '+key)
        compressed[patch_file]=gz
        embeds[key]=base64.b64encode(gz).decode('ascii')
        manifest['arquivos'][key]={'nome':name,'patch':patch_file,
            'original_sha256':core.sha(original),'ptbr_sha256':core.sha(target),
            'patch_sha256':core.sha(gz),'original_bytes':len(original),
            'ptbr_bytes':len(target),'operacoes':count}
    html=TEMPLATE.read_text(encoding='utf-8')
    # Substituir somente as constantes JS declaradas, nunca executá-las.
    meta=json.dumps(manifest,ensure_ascii=False,separators=(',',':'))
    patches=json.dumps(embeds,separators=(',',':'))
    html,n1=re.subn(r'const META=.*?;',lambda m:'const META='+meta+';',html,count=1,flags=re.S)
    html,n2=re.subn(r'const PATCHES=.*?;',lambda m:'const PATCHES='+patches+';',html,count=1,flags=re.S)
    if n1!=1 or n2!=1:raise ValueError('Modelo HTML incompatível')
    html=html.replace('Nitroplus Blasterz — Tradução PT-BR',title).replace('Instalar PT-BR','Instalar tradução').replace('Instalar PT-BR','Instalar tradução')
    html=html.replace('dados da versão 1.0 · GK','versão '+version+' · instalação comunitária')
    html=html.replace('Nitroplus Blasterz PT-BR 1.0',title+' '+version)
    readme=('INSTALADOR DIFERENCIAL — '+title+' '+version+'\n\n'
            'Feche o jogo. Extraia o ZIP. Abra INSTALAR_PTBR.html no Chrome/Edge.\n'
            'Selecione a pasta principal do jogo ou data, clique Verificar e depois Instalar.\n'
            'O instalador exige originais Steam compatíveis e preserva backup para restauração.\n'
            'Não distribua arquivos TDF/BMF completos do jogo.\n'
            'Este pacote contém apenas patches diferenciais, hashes e o instalador HTML.\n'
            'Créditos/autoria desta tradução: '+title+'\n'
            'Verifique o funcionamento em uma instalação limpa antes de publicar.\n')
    dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            z.writestr('INSTALAR_PTBR.html',html)
            z.writestr('MANIFESTO_1_0.json',json.dumps(manifest,ensure_ascii=False,indent=2))
            for name,raw in compressed.items():z.writestr(name,raw)
            z.writestr('LEIA_PRIMEIRO.txt',readme)
        with zipfile.ZipFile(dest) as z:
            if z.testzip() is not None:raise IOError('ZIP danificado')
            for key,name,p in NAMES:
                m=manifest['arquivos'][key]
                if core.sha(z.read(p))!=m['patch_sha256']:raise IOError('Patch divergente')
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    return {'saida':str(dest),'tamanho':dest.stat().st_size,'registros_modificados':len(changed),'avisos':len(warnings),'patches':{k:len(v) for k,v in compressed.items()}}
