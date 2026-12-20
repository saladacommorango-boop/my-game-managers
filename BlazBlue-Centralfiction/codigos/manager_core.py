# -*- coding: utf-8 -*-
# GKariel Mods — V006 Beta; código formatado e documentado para manutenção.
"""Regras de edição, formatos de projeto, validação e importação de traduções.
Document representa um PAC; IdListDocument representa o TXT UTF-16LE.
UnifiedProject (unified.py) é a implementação corrente usada na interface."""
from __future__ import annotations
import csv, io, json, os, re, struct, tempfile, unicodedata, zipfile
from pathlib import Path, PurePosixPath
from collections import Counter
from dataclasses import dataclass, field
from bbcf_text import textmap, unpack_pac, pack_pac, get_atf, edit_atf, font_chars, atf_member
VERSION = 'V007 Beta'
FIELDS = ['id', 'tipo', 'jpn', 'eng', 'ptbr', 'status', 'classe', 'acao', 'prioridade', 'fonte', 'revisao']
ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789ÁÀÂÃÉÊÍÓÔÕÚÜÇáàâãéêíóôõúüç'
TOKEN = re.compile('\\^[^\\s;^]+;')
LOCKED = {'CODIGO_INTERNO', 'COMANDO_SEM_TEXTO', 'IDENTIFICACAO_TECNICA_OU_OCULTA', 'CODIGO_NAO_EDITAR', 'JAPONES_NO_ENG'}
SCHEMA = 1

def safe_name(n):
    """Aceita apenas caminhos relativos normalizados, sem travessia de diretórios."""
    p = PurePosixPath(n)
    if p.is_absolute() or any((x in ('..', '.') or ':' in x or '\\' in x for x in p.parts)) or (not p.parts) or (p.as_posix() != n):
        raise ValueError('Caminho inválido: ' + n)
    return n

def canonical(t):
    return t.replace('\r\n', '\n').replace('\r', '\n').replace('\n', ' ')

def tokens(t):
    return TOKEN.findall(t)

def csv_read(b):
    """Lê CSV UTF-8 (BOM opcional), exige ID e referências compatíveis."""
    f = io.StringIO(b.decode('utf-8-sig'), newline='')
    r = csv.DictReader(f)
    if not r.fieldnames or len(set(r.fieldnames)) != len(r.fieldnames):
        raise ValueError('Cabeçalho CSV inválido')
    if not {'id', 'eng', 'ptbr'} <= set(r.fieldnames):
        raise ValueError('CSV precisa das colunas id, eng e ptbr.')
    out = []
    for row in r:
        if None in row or any((v is None for v in row.values())):
            raise ValueError('Linha CSV incompleta ou inválida.')
        out.append(row)
    return out

def csv_write(rows):
    """Serializa os registros para CSV UTF-8 com BOM."""
    f = io.StringIO(newline='')
    w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode('utf-8-sig')

def metrics(blob):
    e = unpack_pac(blob)[2]
    if 'font.abc' not in e:
        return {}
    return abc_metrics(e['font.abc'][1])

def abc_metrics(a):
    """Lê as métricas da fonte ABC para estimar larguras e verificar glifos.
Não gera imagens nem fontes."""
    cap = struct.unpack_from('<H', a, 20)[0]
    end = 22 + 2 * (cap + 1)
    n = struct.unpack_from('<H', a, end)[0]
    pos = end + 4
    if len(a) != pos + 56 * n:
        raise ValueError('Formato ABC não reconhecido.')
    m = struct.unpack_from('<' + 'H' * (cap + 1), a, 22)
    return {chr(i): struct.unpack_from('<4f4h', a, pos + 24 * v)[6] for i, v in enumerate(m) if v and v < n}

def protected_wrap(t, m, limit=1540, maxlines=3):
    """Estima quebras de linha sem partir palavras ou comandos de botões.
O limite é empírico e não substitui validação visual."""
    out = []
    for line in t.split('\n'):
        protected = set()
        for match in re.finditer('\\^[^\\s;^]+;(?:\\s*(?:[+＋・]\\s*)?\\^[^\\s;^]+;)+', line):
            protected.update(range(match.start(), match.end()))
        cuts = [i for i, c in enumerate(line) if c == ' ' and i > 0 and (i not in protected)] + [len(line)]
        if not line:
            out.append('')
            continue
        start = 0
        while start < len(line):
            opts = [i for i in cuts if i > start and sum((m.get(c, 0) for c in line[start:i])) <= limit]
            if not opts:
                raise ValueError('Palavra ou combinação maior que o limite. Ajuste manualmente.')
            cut = max(opts)
            out.append(line[start:cut])
            start = cut + 1
    if len(out) > maxlines:
        raise ValueError('O texto ultrapassa o máximo provisório de três linhas.')
    return '\n'.join(out)
CJK = re.compile('[\\u3040-\\u30ff\\u3400-\\u9fff\\uff66-\\uff9f\\U00020000-\\U0002fa1f]')
LATIN = re.compile('[A-Za-zÀ-ÖØ-öø-ÿĀ-ſＡ-Ｚａ-ｚ]')

def source_kind(value):
    """Classifica a escrita do texto ENG, ignorando comandos internos.
Japonês puros e mistos ficam separados dos textos latinos."""
    v = TOKEN.sub('', value)
    if CJK.search(v):
        return 'MISTO' if LATIN.search(v) else 'JAPONES'
    if LATIN.search(v):
        return 'LATINO'
    return 'SIMBOLOS'

def classify(key, en, name):
    """Define classe e status iniciais com regras conservadoras por ID, caminho e escrita."""
    if name.casefold().endswith(('/dcc_text1.pac', '/challengecomborecipe.pac')):
        return ('CODIGO_NAO_EDITAR', 'PRESERVAR')
    if name.casefold().endswith('_idlist.txt') and key.startswith(('Reserve', 'CMDLIST_')):
        return ('CODIGO_NAO_EDITAR', 'PRESERVAR')
    if source_kind(en) == 'JAPONES':
        return ('JAPONES_NO_ENG', 'PRESERVAR')
    if name.casefold().endswith('_idlist.txt') and key.startswith(('Chara_Name', 'BGM_')):
        return ('NOME_PROPRIO', 'PRESERVAR')
    if key.startswith('CHID_'):
        return ('CODIGO_INTERNO', 'PRESERVAR')
    if key.startswith('NAME_'):
        return ('NOME_PROPRIO', 'PRESERVAR')
    if not en.strip() or not re.sub('[\\s+＋・→⇒,.:/\\-\\[\\]()]', '', TOKEN.sub('', en)):
        return ('COMANDO_SEM_TEXTO', 'PRESERVAR')
    if 'staffroll' in name.lower():
        return ('CREDITO', 'PRESERVAR')
    if source_kind(en) == 'MISTO':
        return ('MISTO_JP_EN', 'PENDENTE')
    if 'tutorial_text' in name.lower():
        return ('TUTORIAL', 'PENDENTE')
    if 'challenge' in name.lower():
        return ('DESAFIO_GOLPE_COMANDO', 'PENDENTE')
    if 'story_arcade' in name.lower() or 'text_ac_act' in name.lower():
        return ('ARCADE', 'PENDENTE')
    if 'winmsg' in name.lower():
        return ('VITORIA', 'PENDENTE')
    if '/library/' in name.lower():
        return ('GLOSSARIO', 'PENDENTE')
    if '/gallery/' in name.lower():
        return ('GALERIA', 'PENDENTE')
    return ('DIALOGO_HISTORIA' if 'text_main_' in name or 'text_sub_' in name or 'text_gag' in name else 'INTERFACE', 'PENDENTE')

@dataclass
class Document:
    """Modelo de documento PAC. base é imutável; rows guarda a tradução editável.
byid e base_map mantêm o vínculo com os IDs originais."""
    key: str
    output: str
    base: bytes
    rows: list
    base_map: dict = field(init=False, repr=False)
    byid: dict = field(init=False, repr=False)
    glyphs: set = field(init=False, repr=False)
    widths: dict = field(init=False, repr=False)

    def __post_init__(self):
        safe_name(self.key)
        safe_name(self.output)
        if not self.key.lower().endswith('.pac') or not self.output.lower().endswith('.pac'):
            raise ValueError('Extensão PAC esperada.')
        self.base_map = textmap(self.base)
        self.rows = [{k: str(r.get(k, '')) for k in FIELDS} for r in self.rows]
        self.byid = {r['id']: r for r in self.rows}
        if len(self.byid) != len(self.rows) or set(self.byid) != set(self.base_map):
            raise ValueError('IDs incompatíveis: ' + self.key)
        self.refresh_font()

    def refresh_font(self):
        try:
            patch = getattr(self, "font_patch", None)
            self.widths = abc_metrics(patch[0]) if patch else metrics(self.base)
        except (ValueError, AssertionError, struct.error, IndexError, KeyError):
            self.widths = {}
        self.glyphs = set(self.widths)

    @property
    def narrative(self):
        return bool(re.search('(text_main_|text_sub_|text_gag|text_ac_act)', self.key, re.I))

    @property
    def tutorial(self):
        return 'tutorial_text' in self.key.lower()

    @property
    def challenge(self):
        return 'challenge' in self.key.lower()

    def hard_locked(self, r):
        """Protege códigos, DCC, receitas, fontes desconhecidas e classes bloqueadas."""
        return not self.glyphs or self.key.casefold().endswith(('/dcc_text1.pac', '/challengecomborecipe.pac')) or r['id'].startswith('CHID_') or (r['classe'] in LOCKED)

    def editable(self, r, unlock=False):
        return not self.hard_locked(r) and (unlock or r['status'] != 'PRESERVAR')

    def effective(self, r):
        return r['ptbr'] if r['ptbr'] else r['eng']

    def validate(self, r, value, unlock=False, allow_unchanged=True):
        """Valida um novo texto antes de gravá-lo: comandos, glifos, caracteres de controle e limites estimados."""
        value = unicodedata.normalize('NFC', value.replace('\r\n', '\n').replace('\r', '\n'))
        if value == self.effective(r) and allow_unchanged:
            return value
        if not value:
            raise ValueError('Texto vazio: use Restaurar EN para limpar a tradução.')
        if not self.editable(r, unlock):
            raise ValueError('Registro protegido: ' + r['id'])
        if '\x00' in value or any((ord(c) < 32 and c not in '\n\t' for c in value)):
            raise ValueError('Caractere de controle inválido.')
        allowed = [tokens(self.base_map[r['id']])]
        if tokens(r['jpn']):
            allowed.append(tokens(r['jpn']))
        if tokens(value) not in allowed:
            raise ValueError('Sequência de comandos diferente do PAC-base e do japonês: ' + r['id'])
        if self.glyphs:
            missing = set(value) - self.glyphs - {'\n', '\r', '\t'}
            if missing:
                raise ValueError('Glifos ausentes: ' + ''.join(sorted(missing)))
        else:
            raise ValueError('PAC sem fonte ABC suportada. Não é possível validar novos textos.')
        if self.challenge and '\n' in value:
            raise ValueError('Desafios: mantenha uma única linha.')
        if r['id'].startswith('NAME_') and '\n' in value:
            raise ValueError('Identificações: mantenha uma única linha.')
        if self.narrative and (not r['id'].startswith('NAME_')) or self.tutorial:
            if len(value.split('\n')) > 3 or max(self.line_widths(value), default=0) > 1540:
                raise ValueError('Limite provisório de 1540 unidades / 3 linhas excedido. Use Ajustar linhas ou edite o texto.')
        return value

    def line_widths(self, t):
        return [sum((self.widths.get(c, 0) for c in line)) for line in t.split('\n')]

    def update(self, r, value, unlock=False):
        """Valida e atualiza somente o registro em memória."""
        value = self.validate(r, value, unlock)
        if value == self.effective(r):
            return False
        r['ptbr'] = value
        r['status'] = 'TRADUZIDO' if value != r['eng'] else 'CONFERIDO_SEM_ALTERACAO'
        r['acao'] = 'TRADUZIR'
        r['revisao'] = 'Edição manual - Gerenciador'
        return True

    def reset(self, r, unlock=False):
        """Apaga a tradução do registro e restaura a referência inglesa."""
        if not self.editable(r, unlock):
            raise ValueError('Registro protegido.')
        if r['ptbr'] == '':
            return False
        r['ptbr'] = ''
        r['status'] = 'PENDENTE'
        r['acao'] = 'TRADUZIR'
        r['revisao'] = 'Restaurado ao EN original'
        return True

    def check_export(self):
        """Revalida diferenças em relação ao arquivo-base antes de exportar."""
        for r in self.rows:
            v = self.effective(r)
            old = self.base_map[r['id']]
            if v == old:
                continue
            if self.hard_locked(r):
                raise ValueError('Código protegido alterado: ' + r['id'])
            if not r['ptbr'] and v == r['eng']:
                self.validate(r, v, unlock=True, allow_unchanged=False)
                continue
            self.validate(r, v, unlock=True, allow_unchanged=False)

    def build(self):
        """Recria o PAC apenas se algum texto foi alterado.
Confere todos os IDs e a integridade dos membros não textuais."""
        self.check_export()
        expected = {r['id']: self.effective(r) for r in self.rows}
        changes = {k: v for k, v in expected.items() if v != self.base_map[k]}
        patch = getattr(self, 'font_patch', None)
        if not changes and not patch:
            return self.base
        member = atf_member(unpack_pac(self.base)[2])
        repl = {member: edit_atf(get_atf(self.base), changes)} if changes else {}
        if patch:
            repl.update({'font.abc': patch[0], 'font.hip': patch[1]})
        b = pack_pac(self.base, repl)
        if textmap(b) != expected:
            raise ValueError('Falha de validação ATF.')
        before = unpack_pac(self.base)[2]
        after = unpack_pac(b)[2]
        if set(before) != set(after) or any((before[k][1] != after[k][1] for k in before if k not in repl)):
            raise ValueError('Membro não textual foi alterado.')
        return b

    def missing_alphabet(self):
        return ''.join((c for c in ALPHABET if c not in self.glyphs))

def idlist_parse(raw):
    """Lê pares ID/valor em TXT UTF-16LE, preservando as linhas físicas e seus terminadores."""
    if not raw.startswith(b'\xff\xfe'):
        raise ValueError('IDLIST sem BOM UTF-16LE.')
    txt = raw[2:].decode('utf-16le')
    lines = txt.splitlines(keepends=True)
    pairs = {}
    i = 0
    while i < len(lines):
        k = lines[i].rstrip('\r\n')
        if not k.strip() or k.startswith('//'):
            i += 1
            continue
        if i + 1 >= len(lines) or k in pairs or (not k.strip()):
            raise ValueError('Estrutura IDLIST não reconhecida: ' + k[:60])
        v = lines[i + 1].rstrip('\r\n')
        pairs[k] = (i + 1, v)
        i += 2
    return (lines, pairs)

def idlist_map(raw):
    return {k: v for k, (_, v) in idlist_parse(raw)[1].items()}

@dataclass
class IdListDocument(Document):
    """Especialização para menus e interface *_idlist.txt; usa métricas ABC externas somente para consulta."""
    font_blob: bytes = b''

    def __post_init__(self):
        safe_name(self.key)
        safe_name(self.output)
        self.base_map = idlist_map(self.base)
        self.rows = [{k: str(r.get(k, '')) for k in FIELDS} for r in self.rows]
        self.byid = {r['id']: r for r in self.rows}
        if len(self.byid) != len(self.rows) or set(self.byid) != set(self.base_map):
            raise ValueError('IDs incompatíveis: ' + self.key)
        self.refresh_font()

    def refresh_font(self):
        try:
            patch = getattr(self, "font_patch", None)
            self.widths = abc_metrics(patch[0] if patch else self.font_blob) if (patch or self.font_blob) else {}
        except (ValueError, AssertionError, struct.error, IndexError, KeyError):
            self.widths = {}
        self.glyphs = set(self.widths)

    def hard_locked(self, r):
        return r['id'].startswith(('Reserve', 'CMDLIST_')) or super().hard_locked(r)

    def validate(self, r, value, unlock=False, allow_unchanged=True):
        """Impede quebras físicas dentro de valores e preserva comandos ^...; e ^n;."""
        value = unicodedata.normalize('NFC', value)
        if allow_unchanged and value == self.effective(r):
            return value
        if not value.strip() or not self.editable(r, unlock):
            raise ValueError('Registro protegido ou vazio.')
        if any((ord(c) < 32 for c in value)):
            raise ValueError('IDLIST: use ^n; para quebras; preserve os comandos.')
        pattern = '\\^[A-Za-z][^;\\r\\n]*;'
        old = self.base_map[r['id']]
        if re.findall(pattern, value) != re.findall(pattern, old):
            raise ValueError('Comandos ou quebras diferentes da referência ENG.')
        visible = lambda t: re.sub(pattern, '', t)
        if not self.glyphs:
            raise ValueError('Fonte ABC de referência ausente ou incompatível.')
        missing = set(visible(value)) - self.glyphs - (set(visible(old)) - self.glyphs)
        if missing:
            raise ValueError('Novos glifos ausentes: ' + ''.join(sorted(missing)))
        return value

    def line_widths(self, t):
        return [sum((self.widths.get(c, 0) for c in re.sub('\\^[A-Za-z][^;\\r\\n]*;', '', line))) for line in t.split('^n;')]

    def build(self):
        """Substitui somente as linhas de valor. Preserva BOM, IDs, ordem e terminadores."""
        self.check_export()
        expected = {r['id']: self.effective(r) for r in self.rows}
        if expected == self.base_map:
            return self.base
        lines, pairs = idlist_parse(self.base)
        for k, (i, v) in pairs.items():
            if expected[k] != v:
                lines[i] = expected[k] + lines[i][len(v):]
        blob = b'\xff\xfe' + ''.join(lines).encode('utf-16le')
        if idlist_map(blob) != expected or list(idlist_map(blob)) != list(self.base_map):
            raise ValueError('Falha na validação IDLIST.')
        return blob

def document_map(blob, key):
    return idlist_map(blob) if key.casefold().endswith('_idlist.txt') else textmap(blob)

def atomic_write(path, write):
    """Grava em arquivo temporário na mesma pasta e substitui o destino ao concluir."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.bbcf-', suffix='.tmp', dir=path.parent)
    os.close(fd)
    try:
        write(Path(tmp))
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def write_zip(path, items):
    """Empacota itens em ZIP e verifica sua integridade antes da substituição atômica."""

    def write(tmp):
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for name, data in items:
                z.writestr(safe_name(name), data)
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() is not None:
                raise ValueError('ZIP inválido.')
    atomic_write(path, write)

class Project:
    """Classe-base de projetos; inclui métodos legados da V001.
UnifiedProject sobrescreve a leitura/salvamento/exportação de mods na versão atual."""

    def __init__(self, docs, title='Projeto novo', glossary=None, source=None, source_paths=()):
        self.docs = {d.key: d for d in docs}
        self.title = title
        self.glossary = glossary or {}
        self.source = source
        self.source_paths = set(map(str, source_paths))
        if not self.docs:
            raise ValueError('Nenhum PAC de texto reconhecido.')
        if len(self.docs) != len(docs) or len({d.output.casefold() for d in docs}) != len(docs):
            raise ValueError('Caminhos de saída duplicados.')

    def stats(self):
        return Counter((r['status'] for d in self.docs.values() for r in d.rows))

    def guard_output(self, path):
        p = Path(path).resolve()
        if str(p) in self.source_paths:
            raise ValueError('Não é permitido sobrescrever um arquivo de origem.')
        if self.source and Path(self.source).is_dir() and p.is_relative_to(Path(self.source).resolve()):
            raise ValueError('Escolha um destino fora da pasta original do jogo.')

    def save(self, path):
        self.guard_output(path)
        manifest = {'schema': SCHEMA, 'title': self.title, 'source': self.source, 'source_paths': sorted(self.source_paths), 'docs': [{'key': d.key, 'output': d.output} for d in self.docs.values()]}

        def items():
            yield ('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2).encode())
            for d in self.docs.values():
                yield ('BASE/' + d.key, d.base)
                yield ('CSV/' + str(PurePosixPath(d.key).with_suffix('.csv')), csv_write(d.rows))
            for n, b in self.glossary.items():
                yield ('GLOSSARIO/' + safe_name(n), b)
        write_zip(path, items())

    @classmethod
    def load(cls, path):
        with zipfile.ZipFile(path) as z:
            if len(set(z.namelist())) != len(z.namelist()):
                raise ValueError('Projeto com nomes duplicados.')
            m = json.loads(z.read('manifest.json'))
            if m['schema'] != SCHEMA:
                raise ValueError('Versão de projeto incompatível.')
            docs = []
            for info in m['docs']:
                key = safe_name(info['key'])
                output = safe_name(info['output'])
                d = Document(key, output, z.read('BASE/' + key), csv_read(z.read('CSV/' + str(PurePosixPath(key).with_suffix('.csv')))))
                d.check_export()
                docs.append(d)
            glossary = {n[len('GLOSSARIO/'):]: z.read(n) for n in z.namelist() if n.startswith('GLOSSARIO/') and (not n.endswith('/'))}
        return cls(docs, m['title'], glossary, m.get('source'), m.get('source_paths', []))

    @classmethod
    def from_source(cls, path):
        path = Path(path).resolve()
        docs = []
        skipped = []
        z = zipfile.ZipFile(path) if path.is_file() else None
        try:
            names = [n for n in z.namelist() if n.lower().endswith('.pac')] if z else [p.relative_to(path).as_posix() for p in path.rglob('*') if p.is_file() and p.suffix.lower() == '.pac']
            if len({n.casefold() for n in names}) != len(names):
                raise ValueError('Arquivos PAC duplicados no mesmo caminho.')
            lookup = {n.casefold(): n for n in names}
            read = (lambda n: z.read(n)) if z else lambda n: (path / n).read_bytes()
            for n in sorted(names):
                parts = PurePosixPath(n).parts
                lang = [i for i, p in enumerate(parts[:-1]) if p.lower() == 'eng']
                if not lang:
                    continue
                try:
                    safe_name(n)
                    blob = read(n)
                    en = textmap(blob)
                    members = unpack_pac(blob)[2]
                    if not en and (not {'font.abc', 'font.hip'} <= members.keys()):
                        continue
                    jp_parts = list(parts)
                    jp_parts[lang[-1]] = 'jpn'
                    jpname = lookup.get('/'.join(jp_parts).casefold())
                    jp = {}
                    if jpname:
                        try:
                            jp = textmap(read(jpname))
                        except Exception:
                            skipped.append(jpname + ' (referência JP não lida)')
                    rows = []
                    for k, v in en.items():
                        classe, status = classify(k, v, n)
                        rows.append(dict(id=k, tipo=classe, jpn=jp.get(k, ''), eng=v, ptbr='', status=status, classe=classe, acao='PRESERVAR' if status == 'PRESERVAR' else 'TRADUZIR', fonte='JP/EN' if k in jp else 'EN'))
                    out = 'HISTORIA/' + n if n.startswith('eng/') else 'data/ETC/text/' + n[2:] if n.startswith('2/eng/') else n
                    docs.append(Document(n, out, blob, rows))
                except Exception as exc:
                    skipped.append(n + ' (' + str(exc or type(exc).__name__) + ')')
        finally:
            if z:
                z.close()
        source_paths = [str(path)] if path.is_file() else []
        return (cls(docs, 'Projeto - ' + path.name, source=str(path), source_paths=source_paths), skipped)

    def resolve_csv(self, name, selected=None):
        """Resolve o nome do CSV para um documento; usa a seleção somente como fallback."""
        n = name.replace('\\', '/')
        n = n[4:] if n.startswith('CSV/') else n
        stem = str(PurePosixPath(n).with_suffix('')).casefold()
        exact = [d for d in self.docs.values() if str(PurePosixPath(d.key).with_suffix('')).casefold() == stem]
        if len(exact) == 1:
            return exact[0]
        matches = [d for d in self.docs.values() if PurePosixPath(d.key).stem.casefold() == PurePosixPath(n).stem.casefold()]
        if len(matches) == 1:
            return matches[0]
        if selected:
            return self.docs[selected]
        raise ValueError('CSV sem PAC correspondente: ' + name)

    def import_csvs(self, items, selected=None, unlock=False):
        """Valida o lote inteiro por arquivo, ID e original ENG/JP antes de aplicar.
Células vazias não apagam traduções."""
        plan = []
        seen = set()
        for name, b in items:
            d = self.resolve_csv(name, selected)
            for row in csv_read(b):
                k = row['id']
                pair = (d.key, k)
                if pair in seen:
                    raise ValueError('ID duplicado na importação: ' + k)
                seen.add(pair)
                r = d.byid.get(k)
                if r is None or row['eng'] != r['eng'] or ('jpn' in row and row['jpn'] != r['jpn']):
                    raise ValueError('Referência original incompatível: ' + d.key + ' / ' + k)
                value = row['ptbr']
                if not value:
                    continue
                if canonical(value) == canonical(d.effective(r)):
                    continue
                value = d.validate(r, value, unlock)
                plan.append((d, r, value))
        for d, r, v in plan:
            d.update(r, v, unlock)
        return len(plan)

    def import_pac(self, key, blob, unlock=False):
        """Importa valores de um arquivo modificado somente se o conjunto de IDs coincidir."""
        d = self.docs[key]
        src = document_map(blob, d.key)
        if set(src) != set(d.byid):
            raise ValueError('O PAC importado tem IDs diferentes do arquivo selecionado.')
        plan = []
        for k, v in src.items():
            r = d.byid[k]
            if v != d.effective(r):
                plan.append((r, d.validate(r, v, unlock)))
        for r, v in plan:
            d.update(r, v, unlock)
        return len(plan)

    def guard_export(self, path):
        """Bloqueia destinos de origem e sobreposição de arquivos existentes."""
        self.guard_output(path)
        if Path(path).exists():
            raise ValueError('Escolha um nome novo: exportações não sobrescrevem arquivos existentes.')

    def export_csv(self, path, key=None):
        self.guard_export(path)
        if key:
            atomic_write(path, lambda p: p.write_bytes(csv_write(self.docs[key].rows)))
        else:
            write_zip(path, ((str(PurePosixPath('CSV/' + d.key).with_suffix('.csv')), csv_write(d.rows)) for d in self.docs.values()))

    def export_pac(self, path, key):
        self.guard_export(path)
        b = self.docs[key].build()
        atomic_write(path, lambda p: p.write_bytes(b))

    def export_patch(self, path):
        self.guard_export(path)

        def items():
            for d in self.docs.values():
                yield (d.output, d.build())
            yield ('LEIA-ME.txt', ('Exportado pelo Gerenciador BBCF ' + VERSION + '.\nUse idioma inglês. Faça backup e feche o jogo.\nHISTORIA/eng é uma etiqueta para os PACs de história quando a origem foi Text.zip/V076, não um caminho confirmado de instalação.\nUse os caminhos correspondentes da sua instalação; não crie pastas/arquivos ausentes.\nTeste no jogo; a validação do editor é estrutural.\n').encode('utf-8'))
        write_zip(path, items())
