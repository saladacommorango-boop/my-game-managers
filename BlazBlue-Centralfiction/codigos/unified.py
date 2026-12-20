# -*- coding: utf-8 -*-
# GKariel Mods — V006 Beta; código formatado e documentado para manutenção.
"""Orquestração corrente (V006). Descobre arquivos, cria projetos, emparelha
referências JP/ENG e exporta mods manuais ou com instalador.
Nenhum recurso original do jogo é distribuído junto ao programa."""
from __future__ import annotations
import json, zipfile, hashlib, struct, zlib
from pathlib import Path, PurePosixPath
from manager_core import Project, Document, IdListDocument, document_map, classify, csv_read, csv_write, write_zip, safe_name
from bbcf_text import textmap, atf_member
VERSION = 'V007 Beta'
LANGS = {'eng', 'jpn', 'kor', 'chn', 'cht', 'chinese', 'japanese', 'korean', 'fre', 'fra', 'ger', 'deu', 'spa', 'ita', 'rus'}

def candidate(n):
    """Seleciona extensões conhecidas para inventário, sem lista fixa de nomes de PAC."""
    return n.casefold().endswith(('.pac', '_idlist.txt', '_glyph.abc', '_glyph.hip', '.atf'))

def locale(n):
    """Identifica o idioma a partir do caminho ou prefixo do IDLIST."""
    parts = PurePosixPath(n.casefold()).parts
    return next((x for x in reversed(parts[:-1]) if x in LANGS), parts[-1].split('_')[0] if parts[-1].endswith('_idlist.txt') else 'neutro')

def jp_partner(n):
    """Deriva o caminho provável da referência JPN a partir do ENG."""
    return n.casefold().replace('/eng/', '/jpn/').replace('/eng_idlist.txt', '/jpn_idlist.txt')

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def source_entries(path):
    """Enumera arquivos candidatos na pasta data ou ZIP equivalente.
Ignora nomes inseguros e rejeita duplicação de caminhos."""
    p = Path(path)
    if p.is_file():
        with zipfile.ZipFile(p) as z:
            names = {}
            seen = set()
            for n in z.namelist():
                a = n.replace('\\', '/')
                if a.endswith('/'):
                    continue
                try:
                    safe_name(a)
                except ValueError:
                    continue
                if a.casefold().startswith('data/') and candidate(a):
                    if a.casefold() in seen:
                        raise ValueError('Caminho duplicado na origem: ' + a)
                    seen.add(a.casefold())
                    names[a] = n
            return names
    if p.is_dir():
        root = p / 'data' if (p / 'data').is_dir() else p if p.name.casefold() == 'data' else None
        if root is None:
            raise ValueError('Selecione a pasta principal do jogo (contendo data) ou a pasta data.')
        return {'data/' + x.relative_to(root).as_posix(): str(x) for x in root.rglob('*') if x.is_file() and (not x.is_symlink()) and candidate(x.name)}
    raise ValueError('Origem não encontrada.')

def probe_pac(f):
    """Lê somente o cabeçalho e tabela de membros, inclusive em PAC comprimido.
Evita carregar imagens grandes quando não existe membro ATF."""
    first = f.read(16)
    if first[:8] == b'DFASFPAC':
        d = zlib.decompressobj()
        buf = bytearray()
        pending = b''

        def ensure(n):
            nonlocal pending
            while len(buf) < n:
                chunk = pending or f.read(65536)
                if not chunk:
                    raise ValueError('Cabeçalho PAC comprimido truncado')
                buf.extend(d.decompress(chunk, n - len(buf)))
                pending = d.unconsumed_tail
            return bytes(buf[:n])
    else:
        buf = bytearray(first)

        def ensure(n):
            if len(buf) < n:
                buf.extend(f.read(n - len(buf)))
            if len(buf) < n:
                raise ValueError('Cabeçalho PAC truncado')
            return bytes(buf[:n])
    head = ensure(32)
    if head[:4] != b'FPAC':
        return None
    header, total, count, version, namesize = struct.unpack_from('<5I', head, 4)
    if count == 0:
        return []
    if not (32 <= header <= min(total, 16 * 1024 * 1024) and version == 1 and (namesize > 0)):
        return None
    stride = (header - 32) // count
    if 32 + count * stride != header or stride < namesize + 12:
        return None
    table = ensure(header)
    return [table[32 + i * stride:32 + i * stride + namesize].split(b'\x00', 1)[0].decode('ascii', 'replace') for i in range(count)]

class UnifiedProject(Project):
    """Projeto usado pela interface. Conserva hashes SHA-256 dos arquivos-base e inventário."""

    def __init__(self, docs, title='Projeto novo', glossary=None, source=None, source_paths=(), originals=None):
        super().__init__(docs, title, glossary, source, source_paths)
        self.originals = {d.output: sha(d.base) for d in docs}
        self.inventory = []
        self.global_fonts = {}
        if originals is not None:
            for d in docs:
                if originals.get(d.output) != self.originals[d.output]:
                    raise ValueError('Base modificada ou hash ausente: ' + d.output + '. Recrie o projeto a partir dos PACs desejados.')

    @classmethod
    def from_source(cls, path, progress=None):
        """Lê arquivos ENG e neutros; JPN é referência por ID, não uma nova linha.
Outros idiomas e formatos desconhecidos ficam no inventário.
DCC e receitas são somente leitura."""
        p = Path(path).resolve()
        mapping = source_entries(p)
        look = {k.casefold(): k for k in mapping}
        docs = []
        skip = []
        inventory = []
        if len(look) != len(mapping):
            raise ValueError('Caminhos duplicados na origem.')
        with zipfile.ZipFile(p) if p.is_file() else _Null() as z:
            openfile = lambda n: z.open(mapping[n]) if z else open(mapping[n], 'rb')

            def read(n):
                with openfile(n) as f:
                    return f.read()
            for idx, n in enumerate(sorted(mapping)):
                if progress and idx % 30 == 0:
                    progress(idx + 1, len(mapping))
                lang = locale(n)
                item = {'arquivo': n, 'idioma': lang, 'estado': '', 'registros': 0, 'detalhes': ''}
                inventory.append(item)
                if n.casefold().endswith(('_glyph.abc', '_glyph.hip')):
                    item['estado'] = 'FONTE_REFERENCIA'
                    continue
                if n.casefold().endswith('.atf'):
                    item['estado'] = 'ATF_AVULSO_NAO_SUPORTADO'
                    skip.append(n + ' (ATF avulso, não editável)')
                    continue
                try:
                    is_id = n.casefold().endswith('_idlist.txt')
                    if not is_id:
                        with openfile(n) as f:
                            members = probe_pac(f)
                        if members is None:
                            item['estado'] = 'PAC_FORMATO_NAO_RECONHECIDO'
                            continue
                        if not atf_member(members):
                            texts = [x for x in members if x.casefold().endswith(('.lmd', '.csv', '.atf', '.txt'))]
                            item['estado'] = 'OUTRO_FORMATO_TEXTO' if texts else 'SEM_STRING_ATF'
                            item['detalhes'] = ', '.join(texts[:20])
                            if texts:
                                skip.append(n + ' (membros não suportados: ' + item['detalhes'] + ')')
                            continue
                    if lang not in ('eng', 'neutro'):
                        item['estado'] = 'IDIOMA_REFERENCIA' if lang == 'jpn' else 'OUTRO_IDIOMA'
                        continue
                    blob = read(n)
                    en = document_map(blob, n)
                    if not en:
                        item['estado'] = 'SEM_REGISTROS'
                        continue
                    jpname = look.get(jp_partner(n)) if lang == 'eng' else None
                    jp = {}
                    if jpname:
                        try:
                            jp = document_map(read(jpname), jpname)
                        except Exception:
                            skip.append(jpname + ' (referência JP indisponível)')
                    rows = []
                    for k, v in en.items():
                        c, status = classify(k, v, n)
                        rows.append(dict(id=k, tipo=c, jpn=jp.get(k, ''), eng=v, ptbr='', status=status, classe=c, acao='PRESERVAR' if status == 'PRESERVAR' else 'TRADUZIR', fonte='JP/EN' if k in jp else 'EN' if lang == 'eng' else 'NEUTRO'))
                    if is_id:
                        font = look.get(n.casefold().replace('_idlist.txt', '_glyph.abc'))
                        d = IdListDocument(n, n, blob, rows, font_blob=read(font) if font else b'')
                    else:
                        d = Document(n, n, blob, rows)
                    docs.append(d)
                    item['registros'] = len(rows)
                    locked = n.casefold().endswith(('/dcc_text1.pac', '/challengecomborecipe.pac'))
                    item['estado'] = 'SOMENTE_LEITURA' if locked or not d.glyphs else 'EDITAVEL'
                    item['detalhes'] = f'JP correspondente: {len(en.keys() & jp.keys())}; IDs exclusivos JP: {len(jp.keys() - en.keys())}; glifos: {len(d.glyphs)}'
                except Exception as e:
                    item['estado'] = 'ERRO_LEITURA'
                    item['detalhes'] = str(e) or type(e).__name__
                    skip.append(n + ' (' + item['detalhes'] + ')')
        if not docs:
            raise ValueError('Nenhum texto reconhecido na pasta data. Verifique a instalação.')
        obj = cls(docs, 'Projeto - ' + p.name, source=str(p), source_paths=[str(p)] if p.is_file() else [])
        obj.inventory = inventory
        # Preserve original ABC/HIP for menu font export and installer hashes.
        with zipfile.ZipFile(p) if p.is_file() else _Null() as z:
            for d in docs:
                if not isinstance(d, IdListDocument):
                    continue
                ap = d.output.casefold().replace('_idlist.txt', '_glyph.abc')
                hp = ap[:-3] + 'hip'
                if ap in look and hp in look:
                    paths = (look[ap], look[hp])
                    obj.global_fonts[d.key] = (paths, tuple(read(n) for n in paths))
                    obj.originals.update({n:sha(b) for n,b in zip(*obj.global_fonts[d.key])})
        return (obj, skip)

    def save(self, path):
        """Persiste manifest.json, bases, CSVs e referências de fonte num .bbcfproj (ZIP)."""
        self.guard_output(path)
        m = {'schema': 5, 'global_fonts': {k: list(v[0]) for k,v in self.global_fonts.items()}, 'title': self.title, 'source': self.source, 'source_paths': sorted(self.source_paths), 'originals': self.originals, 'inventory': self.inventory, 'docs': [{'key': d.key, 'output': d.output} for d in self.docs.values()]}

        def items():
            yield ('manifest.json', json.dumps(m, ensure_ascii=False, indent=2).encode())
            for d in self.docs.values():
                yield ('BASE/' + d.key, d.base)
                yield ('CSV/' + str(PurePosixPath(d.key).with_suffix('.csv')), csv_write(d.rows))
                if isinstance(d, IdListDocument) and d.font_blob:
                    yield ('FONTREF/' + d.key, d.font_blob)
                patch = getattr(d, 'font_patch', None)
                if patch:
                    yield ('FONTBR_ABC/' + d.key, patch[0])
                    yield ('FONTBR_HIP/' + d.key, patch[1])
            for paths, originals in self.global_fonts.values():
                for n, b in zip(paths, originals):
                    yield ('GLOBALFONT/' + n, b)
            for n, b in self.glossary.items():
                yield ('GLOSSARIO/' + safe_name(n), b)
        write_zip(path, items())

    @classmethod
    def load(cls, path):
        """Reabre projeto e confere hashes; aceita esquemas antigos compatíveis.
Não descarta silenciosamente alterações de textura."""
        with zipfile.ZipFile(path) as z:
            if len(set(z.namelist())) != len(z.namelist()):
                raise ValueError('Arquivo de projeto duplicado.')
            m = json.loads(z.read('manifest.json'))
            if m['schema'] not in (1, 2, 3, 4, 5):
                raise ValueError('Versão incompatível.')
            if m.get('assets'):
                raise ValueError('Projeto anterior contém alterações de texturas. Use a V002 para preservá-las ou crie um projeto somente de textos.')
            docs = []
            for x in m['docs']:
                k = safe_name(x['key'])
                o = safe_name(x['output'])
                blob = z.read('BASE/' + k)
                rows = csv_read(z.read('CSV/' + str(PurePosixPath(k).with_suffix('.csv'))))
                if k.casefold().endswith('_idlist.txt'):
                    docs.append(IdListDocument(k, o, blob, rows, font_blob=z.read('FONTREF/' + k) if 'FONTREF/' + k in z.namelist() else b''))
                else:
                    docs.append(Document(k, o, blob, rows))
            gloss = {n[len('GLOSSARIO/'):]: z.read(n) for n in z.namelist() if n.startswith('GLOSSARIO/') and (not n.endswith('/'))}
            obj = cls(docs, m['title'], gloss, m.get('source'), m.get('source_paths', []), m.get('originals'))
            obj.inventory = m.get('inventory', [])
            for k, paths in m.get('global_fonts', {}).items():
                d = obj.docs[k]
                if not isinstance(d, IdListDocument) or len(paths)!=2 or [n.casefold() for n in paths] != [d.output.casefold().replace('_idlist.txt','_glyph.abc'), d.output.casefold().replace('_idlist.txt','_glyph.hip')]:
                    raise ValueError('Referência de fontes de menu inválida.')
                paths=tuple(safe_name(n) for n in paths)
                raw=tuple(z.read('GLOBALFONT/'+n) for n in paths)
                if raw[0]!=d.font_blob or any(m['originals'].get(n)!=sha(b) for n,b in zip(paths,raw)):
                    raise ValueError('Fontes originais de menu incompatíveis.')
                obj.global_fonts[k]=(paths,raw)
                obj.originals.update({n:sha(b) for n,b in zip(paths,raw)})
            from bbcf_text import unpack_pac
            for d in docs:
                ap,hp='FONTBR_ABC/'+d.key,'FONTBR_HIP/'+d.key
                if ap in z.namelist() or hp in z.namelist():
                    from font_ptbr import verify_extension
                    if obj._font_protected(d):
                        raise ValueError('Fonte de arquivo protegido.')
                    old=obj._font_original(d)
                    new=(z.read(ap),z.read(hp))
                    verify_extension(*old,*new)
                    d.font_patch=new
                    d.refresh_font()
            return obj

    @staticmethod
    def _font_protected(d):
        return d.output.casefold().endswith(('/dcc_text1.pac','/challengecomborecipe.pac'))

    def _font_original(self, d):
        if isinstance(d, IdListDocument):
            if d.key not in self.global_fonts:
                raise ValueError('HIP original do menu não está no projeto. Reabra a pasta original completa.')
            return self.global_fonts[d.key][1]
        from bbcf_text import unpack_pac
        members=unpack_pac(d.base)[2]
        return members['font.abc'][1],members['font.hip'][1]

    def generate_ptbr(self):
        """Gera somente o alfabeto brasileiro em cópias, sem alterar as bases."""
        from font_ptbr import generate, verify_extension
        result=[]
        for d in self.docs.values():
            if self._font_protected(d) or not d.missing_alphabet():
                continue
            try:
                old=self._font_original(d)
                a,h,added=generate(*old)
                if added:
                    verify_extension(*old,a,h)
                    d.font_patch=(a,h)
                    d.refresh_font()
                result.append((d.key, 'Adicionados: '+added))
            except Exception as e:
                result.append((d.key, 'NÃO GERADO: '+str(e)))
        return result

    def mod_files(self):
        """Constrói somente os arquivos alterados, com seus caminhos data/... originais.
Bloqueia DCC e receitas de desafio."""
        result = {}
        for d in self.docs.values():
            if d.output.lower().endswith(('/dcc_text1.pac', '/challengecomborecipe.pac')):
                if any((d.effective(r) != d.base_map[r['id']] for r in d.rows)):
                    raise ValueError('Arquivo de comandos/DCC protegido: restaure as edições desse PAC antes de exportar.')
                continue
            patched = d.build()
            if sha(patched) != self.originals[d.output]:
                result[d.output] = patched
            if isinstance(d, IdListDocument) and getattr(d,'font_patch',None):
                paths, old = self.global_fonts[d.key]
                for n,b in zip(paths,d.font_patch):
                    if sha(b)!=self.originals[n]:
                        result[n]=b
        for p in result:
            safe_name(p)
            if not p.lower().startswith('data/'):
                raise ValueError('Caminho de instalação incerto: ' + p + '. Crie projeto a partir da pasta original do jogo.')
            if p.lower().endswith(('/dcc_text1.pac', '/challengecomborecipe.pac')):
                raise ValueError('Arquivo de comandos/DCC protegido.')
        if not result:
            raise ValueError('Nenhum arquivo modificado para exportar.')
        return result

    def export_mod(self, path, installer=False):
        """Gera o ZIP drag-and-drop ou ZIP com scripts de instalação e restauração.
O manifesto contém hashes originais e modificados; não é ModLoad."""
        self.guard_export(path)
        files = self.mod_files()
        manifest = {'version': VERSION, 'files': [{'path': p, 'original_sha256': self.originals[p], 'modified_sha256': sha(v)} for p, v in sorted(files.items())]}
        instructions = 'Feche o jogo. Faça backup e use idioma inglês.\nExtraia a pasta data na pasta principal do jogo (Steam).\nValidação estrutural não substitui teste em jogo.\n'
        if installer:
            instructions = 'Extraia o ZIP em pasta separada. Execute INSTALAR.bat, informe a pasta do jogo e confirme.\nO instalador verifica SHA256 da origem e cria backup antes de substituir.\nRestaure usando RESTAURAR.bat e a pasta de backup correspondente.\n'
        items = [(p, v) for p, v in sorted(files.items())] + [('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2).encode()), ('LEIA-ME.txt', instructions.encode())]
        if installer:
            root = Path(__file__).resolve().parent / 'installer'
            items += [(n, (root / n).read_bytes()) for n in ('INSTALAR.bat', 'RESTAURAR.bat', 'instalador.ps1')]
        write_zip(path, items)

    def export_patch(self, path):
        self.export_mod(path, False)

    def export_pac(self, path, key):
        if self.docs[key].output.lower().endswith(('/dcc_text1.pac', '/challengecomborecipe.pac')):
            raise ValueError('Arquivo de comandos/DCC protegido; não exportado.')
        if isinstance(self.docs[key], IdListDocument) and getattr(self.docs[key], 'font_patch', None):
            raise ValueError('Menus com fontes PT-BR: use Criar mod ZIP para incluir ABC/HIP juntos.')
        super().export_pac(path, key)

class _Null:

    def __enter__(self):
        return None

    def __exit__(self, *e):
        pass
