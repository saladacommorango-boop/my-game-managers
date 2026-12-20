# -*- coding: utf-8 -*-
# GKariel Mods — V006 Beta; código formatado e documentado para manutenção.
"""Interface desktop Tkinter. A UI trabalha com UnifiedProject, sem acesso direto de escrita ao jogo.
O arquivo ativo é definido pela seleção do registro, não pelo nome da categoria."""
from __future__ import annotations
import argparse, json, traceback, sys, zipfile
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog as fd, messagebox as mb
from manager_core import protected_wrap, csv_write, TOKEN
from unified import UnifiedProject as Project, VERSION
HERE = Path(__file__).resolve().parent
SEED = HERE / 'BASE_OPCIONAL.bbcfproj'
PAGE = 350
from navigation import STATUS, TECH, DEFAULT_STATUS, group_docs, label_for, matching, useful

class App:
    """Controlador da interface: mantém projeto, categoria, página, seleção e edição pendente."""

    def __init__(self, root):
        """Monta menus, barra lateral, filtros, lista paginada e painéis de edição.
O JP começa oculto e pode ser exibido quando necessário."""
        self.root = root
        root.title('BlazBlue Centralfiction | Gerenciador ' + VERSION)
        root.geometry(f'{min(1280, root.winfo_screenwidth() - 45)}x{min(750, root.winfo_screenheight() - 95)}')
        root.minsize(900, 570)
        self.p = None
        self.path = None
        self.doc = None
        self.row = None
        self.loaded = ''
        self.dirty = False
        self.filling = False
        self.page = 0
        self.matches = []
        self.searchjob = None
        self.scope = []
        self.navmap = {}
        self.nav_current = None
        self.visible = {}
        self.groups = {}
        self.scope_total = 0
        style = ttk.Style(root)
        if 'vista' in style.theme_names():
            style.theme_use('vista')
        elif 'clam' in style.theme_names():
            style.theme_use('clam')
        style.configure('Title.TLabel', font=('Segoe UI', 15, 'bold'))
        style.configure('Subtitle.TLabel', font=('Segoe UI', 10))
        style.configure('Treeview', rowheight=24)
        self.menu = tk.Menu(root)
        root.configure(menu=self.menu)
        self.make_menu('Projeto', [('Abrir projeto…', self.open_project), ('Ler pasta do jogo…', self.new_folder), ('Ler ZIP de arquivos originais…', self.new_zip), ('Salvar projeto', self.save), ('Salvar como…', lambda: self.save(True)), ('Fechar projeto', self.close_project), ('Sair', self.quit)])
        self.make_menu('Importar', [('CSV individual…', self.import_csv), ('Pasta de CSVs…', self.import_folder), ('ZIP de CSVs…', self.import_zip), ('Arquivo traduzido para o selecionado…', self.import_pac)])
        self.make_menu('Exportar', [('CSV atual…', self.export_csv), ('Todos os CSVs (ZIP)…', self.export_csv_zip), ('Arquivo atual…', self.export_pac), ('Mod manual (ZIP)…', self.export_patch), ('Criar instalador (ZIP)…', self.export_installer)])
        self.make_menu('Fontes PT-BR', [('Gerar fontes PT-BR', self.generate_ptbr), ('Auditoria de glifos', self.audit)])
        self.make_menu('Validação', [('Auditoria de glifos', self.audit), ('Inventário da leitura', self.show_inventory), ('Salvar diagnóstico da leitura…', self.export_inventory)])
        self.make_menu('Ajuda', [('Glossário do projeto', self.glossary), ('Sobre / segurança', self.about)])
        top = ttk.Frame(root, padding=(12, 9))
        top.pack(fill='x')
        ttk.Label(top, text='BLazBlue Centralfiction'.replace('BLaz', 'Blaz'), style='Title.TLabel').pack(side='left')
        ttk.Label(top, text='   EDITOR DE TEXTOS | ' + VERSION, style='Subtitle.TLabel').pack(side='left')
        self.summary = tk.StringVar(value='Abra um projeto ou leia os arquivos originais.')
        ttk.Label(top, textvariable=self.summary).pack(side='right')
        bar = ttk.Frame(root, padding=(12, 0, 12, 6))
        bar.pack(fill='x')
        for txt, fn in [('Abrir projeto', self.open_project), ('Ler pasta', self.new_folder), ('Salvar projeto', self.save), ('Importar CSV', self.import_csv), ('Exportar CSV', self.export_csv), ('Exportar arquivo', self.export_pac), ('Criar mod ZIP', self.export_patch), ('Criar instalador', self.export_installer)]:
            ttk.Button(bar, text=txt, command=fn).pack(side='left', padx=(0, 4))
        main = ttk.Panedwindow(root, orient='horizontal')
        main.pack(fill='both', expand=True, padx=8, pady=3)
        side = ttk.Frame(main, padding=(5, 4))
        main.add(side, weight=0)
        ttk.Label(side, text='CATEGORIAS DO JOGO', style='Subtitle.TLabel').pack(anchor='w', pady=(0, 8))
        navbox = ttk.Frame(side)
        navbox.pack(fill='both', expand=True)
        self.nav = ttk.Treeview(navbox, show='tree', selectmode='browse', height=24)
        self.nav.column('#0', width=252, minwidth=175, stretch=True)
        ns = ttk.Scrollbar(navbox, orient='vertical', command=self.nav.yview)
        self.nav.configure(yscrollcommand=ns.set)
        ns.pack(side='right', fill='y')
        self.nav.pack(fill='both', expand=True)
        self.nav.bind('<<TreeviewSelect>>', self.select_scope)
        ttk.Label(side, text='Contagem: textos para editar / registros totais.', wraplength=235, justify='left').pack(fill='x', pady=(8, 3))
        text_tab = ttk.Frame(main)
        main.add(text_tab, weight=1)
        filters = ttk.Frame(text_tab, padding=(6, 4))
        filters.pack(fill='x')
        self.scopeinfo = tk.StringVar(value='Abra a pasta original do jogo.')
        ttk.Label(filters, textvariable=self.scopeinfo, style='Subtitle.TLabel').grid(row=0, column=0, columnspan=4, sticky='w', pady=(0, 7))
        ttk.Label(filters, text='Buscar:').grid(row=1, column=0, sticky='w')
        self.q = tk.StringVar()
        e = ttk.Entry(filters, textvariable=self.q)
        e.grid(row=1, column=1, sticky='ew', padx=5)
        self.q.trace_add('write', self.schedule_search)
        ttk.Label(filters, text='Status:').grid(row=1, column=2)
        self.filtervar = tk.StringVar(value=DEFAULT_STATUS)
        self.filter = ttk.Combobox(filters, textvariable=self.filtervar, state='readonly', values=list(STATUS), width=20)
        self.filter.grid(row=1, column=3, padx=5)
        self.filter.bind('<<ComboboxSelected>>', self.refilter)
        ttk.Label(filters, text='Classe:').grid(row=2, column=0, sticky='w', pady=(5, 0))
        self.classvar = tk.StringVar(value='Todas')
        self.classfilter = ttk.Combobox(filters, textvariable=self.classvar, state='readonly', width=24)
        self.classfilter.grid(row=2, column=1, sticky='ew', padx=5, pady=5)
        self.classfilter.bind('<<ComboboxSelected>>', self.refilter)
        ttk.Label(filters, text='Técnico:').grid(row=2, column=2)
        self.techvar = tk.StringVar(value='Todos')
        tech = ttk.Combobox(filters, textvariable=self.techvar, state='readonly', values=TECH, width=19)
        tech.grid(row=2, column=3, sticky='ew', padx=5)
        tech.bind('<<ComboboxSelected>>', self.refilter)
        self.unlock = tk.BooleanVar()
        ttk.Checkbutton(filters, text='Liberar nomes e créditos preservados', variable=self.unlock, command=self.refilter).grid(row=3, column=0, columnspan=2, sticky='w')
        self.show_jp = tk.BooleanVar(value=False)
        ttk.Checkbutton(filters, text='Exibir JP', variable=self.show_jp, command=self.toggle_jp).grid(row=3, column=2, sticky='w')
        ttk.Button(filters, text='Filtro padrão', command=self.reset_filters).grid(row=3, column=3, sticky='e', padx=5)
        filters.columnconfigure(1, weight=1)
        body = ttk.Panedwindow(text_tab, orient='vertical')
        body.pack(fill='both', expand=True, padx=12, pady=(4, 4))
        listframe = ttk.Frame(body)
        body.add(listframe, weight=3)
        self.tree = ttk.Treeview(listframe, columns=('arquivo', 'id', 'status', 'en', 'pt'), show='headings', selectmode='browse', height=9)
        for col, txt, w in [('arquivo', 'Arquivo', 150), ('id', 'ID', 165), ('status', 'Status', 90), ('en', 'Referência ENG', 240), ('pt', 'Texto atual', 240)]:
            self.tree.heading(col, text=txt)
            self.tree.column(col, width=w, minwidth=75, stretch=col in ('en', 'pt'))
        sc = ttk.Scrollbar(listframe, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=sc.set)
        self.tree.pack(side='left', fill='both', expand=True)
        sc.pack(side='right', fill='y')
        self.tree.bind('<<TreeviewSelect>>', self.select_row)
        lower = ttk.Frame(body)
        body.add(lower, weight=4)
        paging = ttk.Frame(lower)
        paging.pack(fill='x', pady=(1, 5))
        ttk.Button(paging, text='◀ Página', command=lambda: self.change_page(-1)).pack(side='left')
        ttk.Button(paging, text='Página ▶', command=lambda: self.change_page(1)).pack(side='left', padx=4)
        self.pageinfo = tk.StringVar()
        ttk.Label(paging, textvariable=self.pageinfo).pack(side='left', padx=8)
        self.idinfo = tk.StringVar(value='Selecione um registro.')
        ttk.Label(paging, textvariable=self.idinfo).pack(side='right')
        texts = ttk.Panedwindow(lower, orient='horizontal')
        texts.pack(fill='both', expand=True)
        self.texts = texts
        self.jp = self.textpane(texts, 'JAPONÊS ORIGINAL', False)
        self.en = self.textpane(texts, 'REFERÊNCIA ENG', False)
        self.pt = self.textpane(texts, 'TRADUÇÃO / TEXTO DE SAÍDA', True)
        self.texts.forget(self.jp.master)
        self.pt.bind('<<Modified>>', self.text_changed)
        self.details = tk.StringVar(value='')
        ttk.Label(lower, textvariable=self.details, wraplength=850).pack(fill='x', pady=5)
        actions = ttk.Frame(lower)
        actions.pack(fill='x', pady=(0, 4))
        for txt, fn in [('Aplicar edição', self.apply), ('Ajustar linhas', self.wrap), ('Restaurar EN', self.reset), ('Marcar conferido', self.confirm_review), ('Copiar EN → editor', lambda: self.copy(self.en)), ('Glifos e largura', self.show_record_audit)]:
            ttk.Button(actions, text=txt, command=fn).pack(side='left', padx=(0, 5))
        self.msg = tk.StringVar(value='Nenhum arquivo do jogo é alterado diretamente.')
        ttk.Label(root, textvariable=self.msg, relief='sunken', anchor='w', padding=(8, 4)).pack(fill='x', side='bottom')
        root.protocol('WM_DELETE_WINDOW', self.quit)
        root.bind('<Control-s>', lambda e: self.save())
        root.bind('<Control-Return>', lambda e: self.apply())
        root.bind('<Control-o>', lambda e: self.open_project())
        self.clear_editor()
        if SEED.exists():
            root.after(60, lambda: self.run(lambda: self.load(SEED)))

    def toggle_jp(self):
        """Mostra ou oculta a referência japonesa sem alterar o registro."""
        if self.show_jp.get():
            self.texts.insert(0, self.jp.master, weight=1)
        else:
            self.texts.forget(self.jp.master)

    def make_menu(self, title, items):
        m = tk.Menu(self.menu, tearoff=False)
        self.menu.add_cascade(label=title, menu=m)
        for label, fn in items:
            m.add_command(label=label, command=fn)

    def textpane(self, parent, label, editable):
        frame = ttk.Frame(parent, padding=3)
        parent.add(frame, weight=1)
        ttk.Label(frame, text=label).pack(anchor='w', pady=(0, 3))
        s = ttk.Scrollbar(frame)
        t = tk.Text(frame, wrap='word', height=8, font=('Segoe UI', 11), undo=editable, yscrollcommand=s.set, padx=6, pady=6)
        s.config(command=t.yview)
        s.pack(side='right', fill='y')
        t.pack(fill='both', expand=True)
        t.config(state='normal' if editable else 'disabled')
        return t

    def run(self, fn):
        try:
            self.root.configure(cursor='watch')
            self.root.update_idletasks()
            return fn()
        except Exception as exc:
            self.msg.set('Operação interrompida. Nenhum original foi sobrescrito.')
            mb.showerror('Não foi possível concluir', str(exc) or type(exc).__name__, parent=self.root)
        finally:
            self.root.configure(cursor='')

    def require(self, doc=False):
        if self.p is None:
            mb.showinfo('Projeto', 'Abra ou crie um projeto primeiro.')
            return False
        if doc and self.doc is None:
            mb.showinfo('Arquivo', 'Selecione um registro na lista ou um arquivo na categoria.')
            return False
        return True

    def set_text(self, t, value, editable=False):
        t.config(state='normal')
        t.delete('1.0', 'end')
        t.insert('1.0', value)
        t.edit_reset()
        t.edit_modified(False)
        t.config(state='normal' if editable else 'disabled')

    def clear_editor(self):
        self.row = None
        self.loaded = ''
        self.filling = True
        for t in (self.jp, self.en, self.pt):
            self.set_text(t, '')
        self.filling = False
        self.idinfo.set('Selecione um registro.')
        self.details.set('')

    def update_summary(self):
        if not self.p:
            self.summary.set('Nenhum projeto')
            return
        s = self.p.stats()
        self.summary.set(f"{len(self.p.docs)} arquivos | {sum(s.values()):,} registros | {s.get('TRADUZIDO', 0) + s.get('CONFERIDO_SEM_ALTERACAO', 0):,} tratados".replace(',', '.'))
        self.root.title(('● ' if self.dirty else '') + self.p.title + ' | Gerenciador ' + VERSION)

    def load(self, path):
        p = Project.load(path)
        self.install(p, Path(path))
        self.msg.set('Projeto carregado: ' + Path(path).name)

    def install(self, p, path=None):
        """Instala um projeto em memória e reconstrói a árvore de categorias e contagens."""
        self.p = p
        self.path = path
        self.dirty = False
        self.doc = None
        self.clear_editor()
        self.filtervar.set(DEFAULT_STATUS)
        self.q.set('')
        self.classvar.set('Todas')
        self.techvar.set('Todos')
        self.groups = group_docs(p.docs)
        self.navmap = {}
        self.nav.delete(*self.nav.get_children())
        self.useful_counts = {k: sum((useful(d, r) for r in d.rows)) for k, d in p.docs.items()}
        keys = [k for group in self.groups.values() for k in group]
        self.navmap['all'] = ('Todos os textos', keys)
        self.nav.insert('', 'end', iid='all', text=f'Todos ({sum(self.useful_counts.values()):,}/{sum((len(p.docs[k].rows) for k in keys)):,})'.replace(',', '.'))
        for i, (group, ks) in enumerate(self.groups.items()):
            g = f'g{i}'
            self.navmap[g] = (group, ks)
            self.nav.insert('', 'end', iid=g, text=f'{group} ({sum((self.useful_counts[k] for k in ks)):,}/{sum((len(p.docs[k].rows) for k in ks)):,})'.replace(',', '.'), open=False)
            for j, k in enumerate(ks):
                item = f'{g}f{j}'
                self.navmap[item] = (label_for(p.docs[k]), [k])
                self.nav.insert(g, 'end', iid=item, text=f'{label_for(p.docs[k])} ({self.useful_counts[k]:,}/{len(p.docs[k].rows):,})'.replace(',', '.'))
        self.nav_current = 'all'
        self.nav.selection_set('all')
        self.set_scope('all')
        self.update_summary()
        if len(p.docs) < 10:
            self.msg.set('Poucos arquivos encontrados. Use Validação > Salvar diagnóstico da leitura para investigar.')

    def maybe_apply(self):
        """Pede confirmação antes de abandonar uma edição ainda não aplicada."""
        if not self.row or self.pt.get('1.0', 'end-1c') == self.loaded:
            return True
        ans = mb.askyesnocancel('Edição não aplicada', 'Aplicar a edição atual antes de continuar?')
        if ans is None:
            return False
        if ans:
            return bool(self.apply())
        self.set_text(self.pt, self.loaded, self.doc.editable(self.row, self.unlock.get()))
        return True

    def maybe_save(self):
        """Protege alterações pendentes ao fechar ou trocar de projeto."""
        if not self.maybe_apply():
            return False
        if not self.dirty:
            return True
        ans = mb.askyesnocancel('Projeto alterado', 'Salvar as alterações no projeto?')
        return False if ans is None else bool(self.save()) if ans else True

    def open_project(self):
        if not self.maybe_save():
            return
        p = fd.askopenfilename(filetypes=[('Projeto BBCF', '*.bbcfproj'), ('Todos', '*.*')])
        if p:
            self.run(lambda: self.load(p))

    def new_folder(self):
        if not self.maybe_save():
            return
        p = fd.askdirectory(title='Selecione a pasta principal do jogo ou data')
        if p:
            self.run(lambda: self.read_source(p))

    def new_zip(self):
        if not self.maybe_save():
            return
        p = fd.askopenfilename(filetypes=[('ZIP com arquivos originais', '*.zip')])
        if p:
            self.run(lambda: self.read_source(p))

    def read_source(self, p):
        """Executa leitura dinâmica e apresenta avisos/inventário."""

        def progress(i, total):
            self.msg.set(f'Investigando arquivos {i}/{total}...')
            self.root.update_idletasks()
        project, skip = Project.from_source(p, progress)
        self.install(project)
        self.dirty = True
        self.update_summary()
        self.msg.set(f'{len(project.docs)} arquivos de texto; {len(skip)} avisos. Consulte Validação > Inventário da leitura.')
        if len(project.docs) < 10:
            self.msg.set(f'Apenas {len(project.docs)} arquivos reconhecidos. Salve o diagnóstico em Validação.')
        if skip:
            self.report('Avisos da leitura', '\n'.join(skip))

    def save(self, saveas=False):
        if not self.require() or not self.maybe_apply():
            return False
        path = self.path
        if saveas or path is None or path.resolve() == SEED.resolve():
            value = fd.asksaveasfilename(title='Salvar cópia do projeto', defaultextension='.bbcfproj', filetypes=[('Projeto BBCF', '*.bbcfproj')], initialfile='Meu_projeto.bbcfproj')
            if not value:
                return False
            path = Path(value)
        if path.resolve() == SEED.resolve():
            mb.showwarning('Base protegida', 'Salve uma cópia com outro nome.')
            return False

        def action():
            self.p.save(path)
            self.path = path
            self.dirty = False
            self.update_summary()
            self.msg.set('Projeto salvo: ' + path.name)
            return True
        return bool(self.run(action))

    def close_project(self):
        if not self.maybe_save():
            return
        self.p = None
        self.path = None
        self.doc = None
        self.dirty = False
        self.scope = []
        self.scope_total = 0
        self.navmap = {}
        self.nav_current = None
        self.nav.delete(*self.nav.get_children())
        self.clear_editor()
        self.tree.delete(*self.tree.get_children())
        self.pageinfo.set('')
        self.scopeinfo.set('Abra a pasta original do jogo.')
        self.update_summary()

    def quit(self):
        if self.maybe_save():
            self.root.destroy()

    def set_scope(self, item):
        """Define o conjunto de arquivos mostrado na categoria ou arquivo selecionado."""
        label, self.scope = self.navmap[item]
        self.nav_current = item
        self.doc = self.p.docs[self.scope[0]] if len(self.scope) == 1 else None
        self.clear_editor()
        self.scope_total = sum((len(self.p.docs[k].rows) for k in self.scope))
        self.scopeinfo.set(f'{label} | {sum((self.useful_counts[k] for k in self.scope)):,} textos para editar | {self.scope_total:,} registros'.replace(',', '.'))
        self.classfilter['values'] = ['Todas'] + sorted({r['classe'] for k in self.scope for r in self.p.docs[k].rows})
        self.classvar.set('Todas')
        self.page = 0
        self.refresh_list()

    def select_scope(self, event=None):
        if not self.p:
            return
        selected = self.nav.selection()
        if not selected or selected[0] == self.nav_current:
            return
        item = selected[0]
        if not self.maybe_apply():
            if self.nav_current:
                self.nav.selection_set(self.nav_current)
            return
        self.set_scope(item)

    def reset_filters(self):
        if not self.p or not self.maybe_apply():
            return
        self.q.set('')
        self.filtervar.set(DEFAULT_STATUS)
        self.classvar.set('Todas')
        self.techvar.set('Todos')
        self.refilter()

    def refilter(self, event=None):
        if not self.p:
            return
        if not self.maybe_apply():
            return
        self.clear_editor()
        self.doc = self.p.docs[self.scope[0]] if len(self.scope) == 1 else None
        self.page = 0
        self.refresh_list()

    def schedule_search(self, *args):
        if self.searchjob:
            self.root.after_cancel(self.searchjob)
        self.searchjob = self.root.after(250, self.refilter)

    def refresh_list(self, keep=None):
        """Filtra o escopo inteiro; mantém a página do registro selecionado quando possível."""
        if not self.p:
            return
        if isinstance(keep, str) and self.doc:
            keep = (self.doc.key, keep)
        self.matches = list(matching(self.p.docs, self.scope, self.filtervar.get(), self.classvar.get(), self.q.get(), self.techvar.get(), self.unlock.get()))
        if keep:
            for i, (k, r) in enumerate(self.matches):
                if (k, r['id']) == keep:
                    self.page = i // PAGE
                    break
        self.page = max(0, min(self.page, max(0, (len(self.matches) - 1) // PAGE)))
        self.draw_page(keep)

    def draw_page(self, keep=None):
        """Renderiza uma página. Usa identificadores visuais distintos de IDs do jogo."""
        self.filling = True
        self.tree.delete(*self.tree.get_children())
        start = self.page * PAGE
        self.visible = {}
        for i, (key, r) in enumerate(self.matches[start:start + PAGE], start):
            d = self.p.docs[key]
            short = lambda t: t.replace('\n', ' ⏎ ')[:160]
            iid = f'r{i}'
            self.visible[iid] = (key, r)
            self.tree.insert('', 'end', iid=iid, values=(label_for(d), r['id'], r['status'], short(r['eng']), short(d.effective(r))))
            if keep == (key, r['id']):
                self.tree.selection_set(iid)
                self.tree.see(iid)
        self.pageinfo.set(f'{(start + 1 if self.matches else 0)}–{min(start + PAGE, len(self.matches))} de {len(self.matches):,} | {self.scope_total:,} na categoria'.replace(',', '.'))
        if not self.matches:
            self.msg.set('Nenhum resultado neste filtro. Escolha Status > Todos para consultar registros preservados.')
        self.filling = False

    def change_page(self, delta):
        if not self.p or not self.maybe_apply():
            return
        self.clear_editor()
        self.doc = self.p.docs[self.scope[0]] if len(self.scope) == 1 else None
        self.page = max(0, min(self.page + delta, max(0, (len(self.matches) - 1) // PAGE)))
        self.draw_page()

    def select_row(self, event=None):
        """Associa a seleção visual ao arquivo original e ao registro correto."""
        if self.filling or not self.p:
            return
        sel = self.tree.selection()
        if not sel or sel[0] not in self.visible:
            return
        key, r = self.visible[sel[0]]
        if self.row is r and self.doc is self.p.docs[key]:
            return
        old = (self.doc.key, self.row['id']) if self.doc and self.row else None
        if not self.maybe_apply():
            if old:
                for iid, (k, v) in self.visible.items():
                    if (k, v['id']) == old:
                        self.tree.selection_set(iid)
                        break
            return
        self.doc = self.p.docs[key]
        self.edit_row(r)
        for iid, (k, v) in self.visible.items():
            if k == key and v is r:
                self.tree.selection_set(iid)
                break

    def edit_row(self, r):
        """Preenche as referências e o editor a partir do registro selecionado."""
        self.row = r
        self.loaded = self.doc.effective(r)
        self.filling = True
        self.set_text(self.jp, r['jpn'])
        self.set_text(self.en, r['eng'])
        self.set_text(self.pt, self.loaded, self.doc.editable(r, self.unlock.get()))
        self.filling = False
        self.idinfo.set(r['id'] + ' | ' + r['status'])
        self.update_details()

    def text_changed(self, e=None):
        if self.pt.edit_modified():
            self.pt.edit_modified(False)
        if not self.filling:
            self.update_details()

    def update_details(self):
        if not self.row:
            return
        d = self.doc
        v = self.pt.get('1.0', 'end-1c')
        missing = ''.join(sorted(set(v) - d.glyphs - {'\n', '\r', '\t'})) if d.glyphs else 'Fonte não suportada'
        ww = d.line_widths(v)
        self.details.set(Path(d.key).name + ' | ' + ('EDITÁVEL' if d.editable(self.row, self.unlock.get()) else 'PROTEGIDO') + f' | {len(v)} caracteres | {len(ww)} linha(s) | largura bruta: ' + ', '.join(map(str, ww)) + f" | glifos ausentes: {missing or 'nenhum'} | comandos: {len(TOKEN.findall(v))}" + (' | alteração não aplicada' if v != self.loaded else ''))

    def apply(self):
        """Aplica a edição somente em memória após validação do documento."""
        if not self.row:
            return True
        r = self.row
        d = self.doc
        v = self.pt.get('1.0', 'end-1c')
        if v == self.loaded:
            return True

        def action():
            if d.update(r, v, self.unlock.get()):
                self.dirty = True
            self.edit_row(r)
            self.update_summary()
            self.refresh_list(r['id'])
            self.msg.set('Edição aplicada. Salve o projeto para manter as alterações.')
            return True
        return bool(self.run(action))

    def wrap(self):
        if not self.row or not self.doc.editable(self.row, self.unlock.get()):
            return
        if self.doc.challenge or self.doc.key.casefold().endswith('_idlist.txt') or self.row['id'].startswith('NAME_'):
            mb.showinfo('Layout', 'Este registro deve permanecer em uma linha.')
            return

        def action():
            v = self.pt.get('1.0', 'end-1c')
            missing = set(v) - self.doc.glyphs - {'\n', '\r', '\t'}
            if missing:
                raise ValueError('Glifos ausentes: ' + ''.join(sorted(missing)))
            v = protected_wrap(v, self.doc.widths)
            self.set_text(self.pt, v, True)
            self.update_details()
        self.run(action)

    def confirm_review(self):
        if not self.row or not self.doc.editable(self.row, self.unlock.get()) or (not self.maybe_apply()):
            return
        r = self.row
        if self.doc.effective(r) != r['eng']:
            mb.showinfo('Conferência', 'O registro já possui texto traduzido.')
            return
        r['ptbr'] = r['eng']
        r['status'] = 'CONFERIDO_SEM_ALTERACAO'
        r['acao'] = 'TRADUZIR'
        r['revisao'] = 'Conferido manualmente'
        self.dirty = True
        self.edit_row(r)
        self.update_summary()
        self.refresh_list(r['id'])

    def copy(self, t):
        if self.row and self.doc.editable(self.row, self.unlock.get()):
            self.set_text(self.pt, t.get('1.0', 'end-1c'), True)
            self.update_details()

    def reset(self):
        if not self.row:
            return
        if not mb.askyesno('Restaurar inglês', 'Remover a tradução deste registro e restaurar o EN original?'):
            return

        def action():
            if self.doc.reset(self.row, self.unlock.get()):
                self.dirty = True
            self.edit_row(self.row)
            self.update_summary()
            self.refresh_list(self.row['id'])
        self.run(action)

    def show_record_audit(self):
        if not self.row:
            return
        d = self.doc
        v = self.pt.get('1.0', 'end-1c')
        w = d.line_widths(v)
        mb.showinfo('Validação do registro', f'Larguras brutas: {w}\nGlifos ausentes: ' + (''.join(sorted(set(v) - d.glyphs - {'\n', '\r', '\t'})) or 'nenhum') + '\nO limite de 1540/3 linhas é provisório para história e tutoriais. A largura real da caixa e os ícones precisam de teste no jogo.')

    def after_import(self, count):
        """Atualiza a interface após a importação validada de CSV ou arquivo."""
        self.dirty |= bool(count)
        self.clear_editor()
        self.refresh_list()
        self.update_summary()
        self.msg.set(f'{count} registros atualizados. Nenhuma referência original substituída.')
        mb.showinfo('Importação concluída', f'{count} registros atualizados. Células vazias não apagam traduções; quebras equivalentes são preservadas.')

    def import_csv(self):
        if not self.require(True) or not self.maybe_apply():
            return
        p = fd.askopenfilename(filetypes=[('CSV UTF-8', '*.csv')])
        if p:
            self.run(lambda: self.after_import(self.p.import_csvs([(Path(p).name, Path(p).read_bytes())], self.doc.key, self.unlock.get())))

    def import_folder(self):
        if not self.require() or not self.maybe_apply():
            return
        p = fd.askdirectory(title='Pasta de CSVs exportados')
        if p:

            def action():
                root = Path(p)
                base = root / 'CSV' if (root / 'CSV').is_dir() else root
                items = [(x.relative_to(base).as_posix(), x.read_bytes()) for x in base.rglob('*.csv') if not x.name.upper().startswith(('CLASSIFICACAO', 'AUDITORIA', 'GLOSSARIO'))]
                if not items:
                    raise ValueError('Nenhum CSV encontrado.')
                self.after_import(self.p.import_csvs(items, unlock=self.unlock.get()))
            self.run(action)

    def import_zip(self):
        if not self.require() or not self.maybe_apply():
            return
        p = fd.askopenfilename(filetypes=[('ZIP de CSVs / projeto V076', '*.zip *.bbcfproj')])
        if p:

            def action():
                with zipfile.ZipFile(p) as z:
                    names = [n for n in z.namelist() if n.startswith('CSV/') and n.lower().endswith('.csv')]
                    if not names:
                        names = [n for n in z.namelist() if n.lower().endswith('.csv') and (not Path(n).name.upper().startswith(('CLASSIFICACAO', 'AUDITORIA', 'GLOSSARIO')))]
                    if not names:
                        raise ValueError('Nenhum CSV encontrado no ZIP.')
                    self.after_import(self.p.import_csvs([(n, z.read(n)) for n in names], unlock=self.unlock.get()))
            self.run(action)

    def import_pac(self):
        if not self.require(True) or not self.maybe_apply():
            return
        ext = Path(self.doc.key).suffix
        p = fd.askopenfilename(filetypes=[('Arquivo traduzido', '*' + ext)])
        if p:
            self.run(lambda: self.after_import(self.p.import_pac(self.doc.key, Path(p).read_bytes(), self.unlock.get())))

    def output(self, title, ext, name, fn):
        p = fd.asksaveasfilename(title=title, defaultextension=ext, initialfile=name, filetypes=[(ext.upper(), '*' + ext)])
        if not p:
            return

        def action():
            path = Path(p).resolve()
            if path == SEED.resolve() or (self.path and path == self.path.resolve()):
                raise ValueError('Não sobrescreva o projeto-base.')
            fn(path)
            self.msg.set('Exportado: ' + str(path))
            mb.showinfo('Exportação concluída', str(path))
        self.run(action)

    def export_csv(self):
        if self.require(True) and self.maybe_apply():
            self.output('Exportar CSV atual', '.csv', Path(self.doc.key).with_suffix('.csv').name, lambda p: self.p.export_csv(p, self.doc.key))

    def export_csv_zip(self):
        if self.require() and self.maybe_apply():
            self.output('Exportar todos os CSVs', '.zip', 'BBCF_CSV.zip', lambda p: self.p.export_csv(p))

    def export_pac(self):
        if self.require(True) and self.maybe_apply():
            self.output('Exportar arquivo atual (escolha uma pasta separada)', Path(self.doc.key).suffix, Path(self.doc.key).name, lambda p: self.p.export_pac(p, self.doc.key))

    def export_patch(self):
        """Cria ZIP de arquivos modificados para instalação manual."""
        if self.require() and self.maybe_apply():
            self.output('Exportar somente arquivos alterados', '.zip', 'BBCF_MOD_MANUAL.zip', self.p.export_patch)

    def export_installer(self):
        """Cria ZIP com scripts de instalação e restauração."""
        if self.require() and self.maybe_apply():
            self.output('Criar instalador Windows (ZIP)', '.zip', 'BBCF_MOD_INSTALADOR.zip', lambda p: self.p.export_mod(p, True))

    def export_inventory(self):
        """Exporta diagnóstico sem incluir os diálogos do jogo."""
        if not self.require():
            return
        from collections import Counter
        data = {'versao': VERSION, 'arquivos_textuais': len(self.p.docs), 'registros': sum((len(d.rows) for d in self.p.docs.values())), 'categorias': {g: {'arquivos': len(ks), 'registros': sum((len(self.p.docs[k].rows) for k in ks))} for g, ks in self.groups.items()}, 'inventario': self.p.inventory}
        path = fd.asksaveasfilename(title='Salvar diagnóstico (sem diálogos)', defaultextension='.json', initialfile='BBCF_DIAGNOSTICO_LEITURA.json', filetypes=[('JSON', '*.json')])
        if path:

            def action():
                self.p.guard_export(path)
                Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
                self.msg.set('Diagnóstico salvo.')
            self.run(action)

    def show_inventory(self):
        if not self.require():
            return
        from collections import Counter
        inv = self.p.inventory
        if not inv:
            mb.showinfo('Inventário', 'Projeto antigo. Releia a pasta original para gerar o inventário.')
            return
        counts = Counter((x['estado'] for x in inv))
        lines = [f'{n}: {c}' for n, c in sorted(counts.items())] + ['']
        lines += [f"{x['estado']} | {x['registros']} | {x['arquivo']} | {x['detalhes']}" for x in inv]
        self.report('Inventário da leitura', '\n'.join(lines))

    def report(self, title, text):
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry('850x560')
        fr = ttk.Frame(win, padding=8)
        fr.pack(fill='both', expand=True)
        s = ttk.Scrollbar(fr)
        t = tk.Text(fr, wrap='word', yscrollcommand=s.set)
        s.config(command=t.yview)
        s.pack(side='right', fill='y')
        t.pack(fill='both', expand=True)
        t.insert('1.0', text)
        t.config(state='disabled')

    def generate_ptbr(self):
        if not self.require():
            return
        if not mb.askyesno('Gerar fontes PT-BR', 'Gerar somente letras e acentos PT-BR ausentes? As fontes serão incluídas no próximo mod ZIP. Nenhum arquivo instalado será alterado.'):
            return
        def action():
            result=self.p.generate_ptbr()
            self.dirty=True
            self.update_summary()
            self.refresh_list()
            self.report('Fontes PT-BR', '\n'.join(k+' | '+v for k,v in result) or 'Nenhuma fonte precisa de glifos adicionais.')
        self.run(action)

    def audit(self):
        if not self.require():
            return

        def action():
            lines = ['Auditoria das fontes embutidas nos PACs carregados (não cobre fontes externas).', '']
            for d in self.p.docs.values():
                missing = d.missing_alphabet()
                missing_text = set()
                for r in d.rows:
                    if r['ptbr']:
                        missing_text.update(set(r['ptbr']) - d.glyphs - {'\r', '\n', '\t'})
                lines.append(f"{d.key}\n  {len(d.glyphs)} glifos mapeados | alfabeto: {missing or 'COMPLETO'} | glifos ausentes nos textos PT-BR: {''.join(sorted(missing_text)) or '0'}")
            self.report('Auditoria de glifos', '\n'.join(lines))
        self.run(action)

    def glossary(self):
        if not self.require():
            return
        if not self.p.glossary:
            mb.showinfo('Glossário', 'Este projeto não tem glossário incorporado.')
            return
        if mb.askyesno('Glossário', 'O glossário da V076 contém termos narrativos e pode revelar spoilers. Abrir mesmo assim?'):
            self.report('Glossário do projeto', '\n\n'.join((n + '\n' + b.decode('utf-8-sig', errors='replace') for n, b in sorted(self.p.glossary.items()))))

    def about(self):
        mb.showinfo('Gerenciador BBCF ' + VERSION, 'Edição local, sem rede ou serviços externos.\nReferências JP/EN somente leitura.\nCSV UTF-8 com BOM; exportação validada.\nTextos ATF e IDLIST. Fontes PT-BR opcionais; demais recursos permanecem intactos.\nNunca aplique um patch sem backup.\nBase V076: caminhos HISTORIA são etiquetas, não uma instalação confirmada.')

def main():
    """Ponto de entrada gráfico e opções de auditoria/exportação na linha de comando."""
    parser = argparse.ArgumentParser(description='Gerenciador BBCF')
    parser.add_argument('project', nargs='?')
    parser.add_argument('--audit', action='store_true')
    parser.add_argument('--export-patch')
    a = parser.parse_args()
    if a.audit or a.export_patch:
        if not a.project:
            parser.error('Informe o projeto .bbcfproj')
        p = Project.load(a.project)
        if a.audit:
            print(json.dumps({'pac': len(p.docs), 'status': p.stats(), 'fontes_incompletas': [d.key for d in p.docs.values() if d.missing_alphabet()]}, ensure_ascii=False, indent=2))
        if a.export_patch:
            p.export_patch(a.export_patch)
        return
    root = tk.Tk()
    app = App(root)
    if a.project:
        root.after(120, lambda: app.run(lambda: app.load(a.project)))
    root.mainloop()
if __name__ == '__main__':
    main()
