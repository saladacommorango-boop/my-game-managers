# -*- coding: utf-8 -*-
# GKariel Mods — V006 Beta; código formatado e documentado para manutenção.
"""Classificação visual e filtros por conteúdo. Não altera arquivos nem traduções."""
from pathlib import PurePosixPath
import re
from manager_core import TOKEN, source_kind
GROUPS = ('Menus e interface', 'Seleção de personagens', 'História principal', 'Histórias secundárias', 'Histórias cômicas (Gag)', 'Arcade — Ato 1', 'Arcade — Ato 2', 'Arcade — Ato 3', 'Arcade — outros atos', 'Tutoriais', 'Desafios', 'Glossário e biblioteca', 'Galeria', 'Frases de vitória', 'Títulos de jogador', 'Loja e moedas', 'Sala e lobby', 'Créditos', 'DCC (protegido)', 'Outros textos')
DEFAULT_STATUS = 'Textos para editar'
STATUS = {DEFAULT_STATUS: 'UTILEIS', 'Todos': None, 'Japonês no ENG': 'JAPONES_ENG', 'Misto JP/EN': 'MISTO_ENG', 'Símbolos/códigos': 'SIMBOLOS_ENG', 'Editáveis': 'EDITAVEIS', 'Traduzidos': 'TRADUZIDO', 'Conferidos': 'CONFERIDO_SEM_ALTERACAO', 'Pendentes': 'PENDENTE', 'Preservados': 'PRESERVAR', 'Revisar': 'REVISAR'}
TECH = ['Todos', 'Alterados', 'Com comandos', 'Com quebras', 'Linhas longas', 'Glifos ausentes', 'Sem referência JP', 'Somente leitura']

def group_for(doc):
    """Agrupa os documentos por caminho; novos arquivos sem categoria vão para Outros textos."""
    p = doc.output.casefold().replace('\\', '/')
    n = PurePosixPath(p).name
    if n.startswith('text_ac_act'):
        m = re.match('text_ac_act(\\d+)', n)
        a = int(m[1]) if m else 0
        return f'Arcade — Ato {a}' if a in (1, 2, 3) else 'Arcade — outros atos'
    if n.startswith('text_main_'):
        return 'História principal'
    if n.startswith('text_sub_'):
        return 'Histórias secundárias'
    if n.startswith('text_gag'):
        return 'Histórias cômicas (Gag)'
    if 'tutorial' in n:
        return 'Tutoriais'
    if 'challenge' in n or '/challenge/' in p:
        return 'Desafios'
    if 'charsele' in n or 'char_select' in n:
        return 'Seleção de personagens'
    if n.endswith('_idlist.txt'):
        return 'Menus e interface'
    if '/library/' in p or n.startswith('library'):
        return 'Glossário e biblioteca'
    if '/gallery/' in p or n.startswith('gallery'):
        return 'Galeria'
    if n.startswith('winmsg'):
        return 'Frases de vitória'
    if 'playertitle' in n:
        return 'Títulos de jogador'
    if 'itemshop' in p or 'platinumcoin' in p:
        return 'Loja e moedas'
    if 'myroom' in p or 'lobby' in p:
        return 'Sala e lobby'
    if 'staffroll' in n:
        return 'Créditos'
    if 'dcc' in p:
        return 'DCC (protegido)'
    if '/etc/text/' in p or 'menu' in n:
        return 'Menus e interface'
    return 'Outros textos'

def label_for(doc):
    """Transforma o caminho técnico em um rótulo legível para a interface."""
    p = doc.output.casefold()
    n = PurePosixPath(doc.output).name
    if n.casefold().endswith('_idlist.txt'):
        return 'Menus, opções e interface'
    if 'charsele_text' in p:
        return 'Seleção de personagens'
    if 'char_select_challenge' in p:
        return 'Textos dos desafios'
    if 'tutorial_text' in p:
        return 'Textos dos tutoriais'
    m = re.search('text_(main|sub)_ep(\\d+)', p)
    if m:
        return f'Episódio {int(m[2]):02d}'
    m = re.search('text_ac_act(\\d+)', p)
    if m:
        return f'Diálogos do Ato {int(m[1])}'
    m = re.search('winmsg_act(\\d+)', p)
    if m:
        return f'Vitórias — Ato {int(m[1])}'
    if 'lobbyobj' in p:
        return 'Objetos do lobby'
    return n

def group_docs(docs):
    """Organiza todos os documentos em categorias, inclusive categorias vazias."""
    groups = {g: [] for g in GROUPS}
    for key, d in sorted(docs.items(), key=lambda x: x[0].casefold()):
        groups[group_for(d)].append(key)
    return groups

def useful(d, r, unlock=False):
    """Triagem de texto latino editável; não é uma contagem garantida de traduções pendentes."""
    return d.editable(r, unlock) and source_kind(r['eng']) == 'LATINO'

def matching(docs, keys, status='Todos', category='Todas', query='', tech='Todos', unlock=False):
    """Aplica status, classe, busca e filtros técnicos a um conjunto de arquivos.
Retorna pares (caminho, registro), evitando confundir IDs iguais em PACs diferentes."""
    status = STATUS[status]
    q = query.strip().casefold()
    for key in keys:
        d = docs[key]
        for r in d.rows:
            if status == 'EDITAVEIS' and (not d.editable(r, unlock)):
                continue
            if status == 'UTILEIS' and (not useful(d, r, unlock)):
                continue
            if status == 'JAPONES_ENG' and source_kind(r['eng']) != 'JAPONES':
                continue
            if status == 'MISTO_ENG' and source_kind(r['eng']) != 'MISTO':
                continue
            if status == 'SIMBOLOS_ENG' and source_kind(r['eng']) != 'SIMBOLOS':
                continue
            if status not in ('EDITAVEIS', 'UTILEIS', 'JAPONES_ENG', 'MISTO_ENG', 'SIMBOLOS_ENG', None) and r['status'] != status:
                continue
            if category != 'Todas' and r['classe'] != category:
                continue
            if q and (not any((q in s.casefold() for s in (r['id'], r['jpn'], r['eng'], r['ptbr'], key, label_for(d))))):
                continue
            v = d.effective(r)
            if tech == 'Alterados' and v == d.base_map[r['id']]:
                continue
            if tech == 'Com comandos' and (not TOKEN.search(v)):
                continue
            if tech == 'Com quebras' and (not ('\n' in v or '\r' in v or '^n;' in v)):
                continue
            if tech == 'Linhas longas' and max(d.line_widths(v), default=0) <= 1540:
                continue
            if tech == 'Glifos ausentes' and (not set(v) - d.glyphs - {'\n', '\r', '\t'}):
                continue
            if tech == 'Sem referência JP' and r['jpn']:
                continue
            if tech == 'Somente leitura' and d.editable(r, unlock):
                continue
            yield (key, r)
