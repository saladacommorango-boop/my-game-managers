# -*- coding: utf-8 -*-
# GKariel Mods — V006 Beta; código formatado e documentado para manutenção.
"""Testes do agrupamento, filtros e controlador da interface sem servidor gráfico.
Não substitui teste visual no Windows."""
import sys, json
from collections import Counter
from unified import UnifiedProject
from navigation import group_docs, matching, DEFAULT_STATUS, useful
from manager_core import source_kind

def test_controller(p):
    from gerenciador import App

    class Var:

        def __init__(self, v=''):
            self.v = v

        def set(self, v):
            self.v = v

        def get(self):
            return self.v

    class Tree:

        def __init__(self):
            self.items = {}
            self.selected = ()

        def insert(self, parent, index, iid, **kw):
            self.items[iid] = kw

        def get_children(self):
            return tuple(self.items)

        def delete(self, *items):
            for x in items:
                self.items.pop(x, None)
            self.selected = ()

        def selection_set(self, i):
            self.selected = (i,)

        def selection(self):
            return self.selected

        def see(self, i):
            pass
    a = App.__new__(App)
    a.nav = Tree()
    a.tree = Tree()
    a.classfilter = {}
    a.unlock = Var(False)
    for n in ('filtervar', 'classvar', 'q', 'techvar', 'scopeinfo', 'pageinfo', 'msg'):
        setattr(a, n, Var())
    a.clear_editor = lambda: setattr(a, 'row', None)
    a.update_summary = lambda: None
    a.maybe_apply = lambda: True
    a.edit_row = lambda r: setattr(a, 'row', r)
    a.install(p)
    assert a.nav_current == 'all' and len(a.matches) == sum((useful(d, r) for d in p.docs.values() for r in d.rows))
    item = next((i for i, (label, ks) in a.navmap.items() if label == 'Arcade — Ato 3'))
    a.nav.selection_set(item)
    a.select_scope()
    assert len(a.matches) == sum((useful(p.docs[k], r) for k in a.scope for r in p.docs[k].rows)) > 0
    key, row = a.visible[next(iter(a.visible))]
    a.tree.selection_set(next(iter(a.visible)))
    a.select_row()
    assert a.doc is p.docs[key] and a.row is row
    a.nav.selection_set('all')
    a.select_scope()
    a.q.set(row['id'])
    a.refilter()
    assert any((k == key and r['id'] == row['id'] for k, r in a.matches))
    return 'OK (controlador sem janela)'

def run(path):
    p, skip = UnifiedProject.from_source(path)
    groups = group_docs(p.docs)
    keys = [k for ks in groups.values() for k in ks]
    assert set(keys) == set(p.docs) and len(keys) == len(p.docs)
    allrows = list(matching(p.docs, keys))
    assert len(allrows) == sum((len(d.rows) for d in p.docs.values()))
    assert len({(k, r['id']) for k, r in allrows}) == len(allrows)
    assert sum((len(list(matching(p.docs, ks))) for ks in groups.values())) == len(allrows)
    assert all((p.docs[k].editable(r) for k, r in matching(p.docs, keys, status='Editáveis')))
    if groups['Menus e interface']:
        assert any((k.endswith('eng_idlist.txt') for k in groups['Menus e interface']))
    for i in (1, 2, 3):
        g = f'Arcade — Ato {i}'
        assert groups[g] and all((f'text_ac_act{i}' in k for k in groups[g]))
    k, r = next(((k, r) for k, r in allrows if k.endswith('text_ac_act3.pac') and p.docs[k].editable(r)))
    found = list(matching(p.docs, keys, query=r['id']))
    assert any((kk == k and rr['id'] == r['id'] for kk, rr in found))
    assert list(matching(p.docs, groups['Arcade — Ato 1'], query='text_ac_act3.pac')) == []
    useful_rows = list(matching(p.docs, keys, status=DEFAULT_STATUS))
    pure = list(matching(p.docs, keys, status='Japonês no ENG'))
    mixed = list(matching(p.docs, keys, status='Misto JP/EN'))
    assert all((source_kind(r['eng']) == 'LATINO' and p.docs[k].editable(r) for k, r in useful_rows))
    assert all((source_kind(r['eng']) == 'JAPONES' for k, r in pure))
    assert all((not p.docs[k].editable(r, True) for k, r in pure))
    assert all((source_kind(r['eng']) == 'MISTO' for k, r in mixed))
    assert all((p.docs[k].effective(r) == p.docs[k].base_map[r['id']] for k, r in allrows))
    return {'textos_para_editar': len(useful_rows), 'japones_no_eng': len(pure), 'mistos_jp_en': len(mixed), 'registros_ocultos_no_filtro_padrao': len(allrows) - len(useful_rows), 'arquivos': len(keys), 'registros': len(allrows), 'categorias': {g: {'arquivos': len(ks), 'registros': sum((len(p.docs[k].rows) for k in ks))} for g, ks in groups.items()}, 'busca_global': 'OK', 'filtros': 'OK', 'controlador': test_controller(p), 'avisos': len(skip)}
if __name__ == '__main__':
    print(json.dumps({'V132': run(sys.argv[1]), 'ORIGINAIS_RECUPERADOS': run(sys.argv[2])}, ensure_ascii=False, indent=2))
