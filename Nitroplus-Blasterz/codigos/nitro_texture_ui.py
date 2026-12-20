# Interface de catálogo e edição de imagens: seleção explícita, prévias e tarefas de leitura.
"""Texture tab; catalog without writing images, explicit selection and staging."""
from pathlib import Path
import threading, queue, hashlib, io
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import nitro_textures as nt
import nitro_sprite_probe as probe
import nitro_atlas as atlas

class TextureTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent,padding=8)
        self.source=None; self.rows=[]; self.selected_rel=None; self.raw=None; self.assets=[]; self.paired=[]; self.pair_status=''
        self.edits={}; self.hashes={}; self.dirty=False; self.project_path=None
        self.photo=None; self.play_id=None; self.busy=False; self.stop=threading.Event(); self.events=queue.Queue()
        self.folder=tk.StringVar(value='Nenhuma pasta de recursos selecionada')
        self.query=tk.StringVar(); self.kind=tk.StringVar(value='Todos'); self.status=tk.StringVar(value='Catalogue sem extrair imagens. Escolha o que deseja ver ou exportar.')
        self.details=tk.StringVar(value='Selecione um arquivo.'); self.preview_info=tk.StringVar(value=''); self.fps=tk.StringVar(value='12'); self.mode=tk.StringVar(value='Editado se existir')
        self._layout(); self.query.trace_add('write',lambda *a:self.refresh()); self.kind.trace_add('write',lambda *a:self.refresh()); self.after(100,self.poll)
    def _layout(self):
        top=ttk.Frame(self); top.pack(fill='x',pady=(0,4))
        self.browse=ttk.Button(top,text='Pasta do jogo / data',command=self.choose); self.browse.pack(side='left')
        ttk.Button(top,text='Cancelar leitura',command=self.stop.set).pack(side='left',padx=4)
        ttk.Label(top,textvariable=self.folder).pack(side='left',fill='x',expand=True,padx=6)
        bar=ttk.Frame(self); bar.pack(fill='x',pady=(0,4))
        for name,cmd in [('Abrir projeto',self.load_project),('Salvar projeto',self.save_project),('Gerar arquivos modificados',self.build),('Desfazer todas',self.clear_edits)]:
            ttk.Button(bar,text=name,command=cmd).pack(side='left',padx=(0,4))
        ttk.Label(bar,text='Projetos .nttex | Sem instalar no jogo').pack(side='right')
        ttk.Label(self,textvariable=self.status,wraplength=900).pack(side='bottom',fill='x',pady=(4,0))
        panes=ttk.Panedwindow(self,orient='horizontal'); panes.pack(fill='both',expand=True)
        left=ttk.Frame(panes); right=ttk.Frame(panes); panes.add(left,weight=3); panes.add(right,weight=4)
        filt=ttk.Frame(left); filt.pack(fill='x')
        ttk.Entry(filt,textvariable=self.query,width=22).pack(side='left',fill='x',expand=True)
        ttk.Combobox(filt,textvariable=self.kind,state='readonly',values=['Todos','Imagens reconhecidas','Quadros indexados','Atlas indexado','Imagem padrao','Imagem localizada','Controle / paletas','DXT candidato','Candidatos a sprites','Desconhecido','Audio','Modificados'],width=23).pack(side='left',padx=(4,0))
        self.files=self._tree(left,('tipo','n','dim','mb'),[('tipo','Tipo',105),('n','N',40),('dim','Px',83),('mb','MiB',52)],tree=True,select='browse',height=7)
        self.files.bind('<<TreeviewSelect>>',self.select_file)
        self.files.bind('<Double-1>',self.open_internal)
        fbar=ttk.Frame(left); fbar.pack(fill='x',pady=3)
        ttk.Button(fbar,text='Abrir por dentro',command=self.open_internal).pack(side='left')
        ttk.Button(fbar,text='Buscar imagens',command=self.deep_scan).pack(side='left',padx=3)
        ttk.Button(fbar,text='Coletar amostras',command=self.collect_probe).pack(side='left',padx=3)
        ttk.Button(left,text='Associar paletas / atlas',command=self.choose_pair).pack(anchor='w',pady=(0,2))
        ttk.Button(fbar,text='Copiar nome',command=self.copy_rel).pack(side='right')
        ttk.Label(left,textvariable=self.details,wraplength=400).pack(fill='x',pady=1)
        self.frames=self._tree(left,('tipo','id','estado'),[('tipo','Recurso',125),('id','ID original',70),('estado','Estado',95)],tree=False,select='extended',height=4)
        self.frames.bind('<<TreeviewSelect>>',self.select_frame)
        actions=ttk.Frame(left); actions.pack(fill='x',pady=(4,0))
        ttk.Button(actions,text='Exportar selecao',command=lambda:self.export(False)).pack(side='left',padx=(0,3))
        ttk.Button(actions,text='Exportar este arquivo',command=lambda:self.export(True)).pack(side='left',padx=(0,3))
        previewtop=ttk.Frame(right); previewtop.pack(fill='x')
        ttk.Label(previewtop,text='PREVIA DO RECURSO',font=('Segoe UI',10,'bold')).pack(side='left')
        sel=ttk.Combobox(previewtop,textvariable=self.mode,state='readonly',values=['Editado se existir','Original'],width=18);sel.pack(side='right');sel.bind('<<ComboboxSelected>>',lambda e:self.show_preview())
        self.canvas=tk.Canvas(right,bg='#28303b',highlightthickness=0,width=300,height=130); self.canvas.pack(fill='both',expand=True,pady=4)
        self.canvas.bind('<Configure>',lambda e:self.draw_preview())
        ttk.Label(right,textvariable=self.preview_info,wraplength=500).pack(fill='x')
        anim=ttk.Frame(right);anim.pack(fill='x',pady=3)
        ttk.Button(anim,text='Anterior',command=lambda:self.step(-1)).pack(side='left')
        ttk.Button(anim,text='Proximo',command=lambda:self.step(1)).pack(side='left',padx=3)
        self.play=ttk.Button(anim,text='Reproduzir',command=self.toggle_play); self.play.pack(side='left')
        ttk.Label(anim,text='FPS da previa:').pack(side='left',padx=(5,0));ttk.Spinbox(anim,from_=1,to=60,textvariable=self.fps,width=4).pack(side='left')
        edit=ttk.Frame(right); edit.pack(fill='x',pady=3)
        ttk.Button(edit,text='Importar substituicao',command=self.replace).pack(side='left',padx=(0,3))
        ttk.Button(edit,text='Desfazer quadro',command=self.undo).pack(side='left')
        edit2=ttk.Frame(right);edit2.pack(fill='x',pady=3)
        ttk.Button(edit2,text='Copiar imagem de outro quadro',command=self.copy_frame).pack(side='left',padx=(0,3))
        ttk.Button(edit2,text='Trocar dois quadros',command=self.swap).pack(side='left')
        ttk.Label(right,text='IDs e tempos originais preservados. FPS apenas da previa. HD de maior resolucao: rascunho, sem gerar para o jogo.',wraplength=500,foreground='#555555').pack(fill='x',pady=3)
        self.current_image=None
    def _tree(self,parent,cols,spec,tree,select,height):
        host=ttk.Frame(parent);host.pack(fill='both',expand=True,pady=(3,0))
        t=ttk.Treeview(host,columns=cols,show='tree headings' if tree else 'headings',selectmode=select,height=height)
        if tree: t.heading('#0',text='Arquivo');t.column('#0',width=150,minwidth=80)
        for key,name,w in spec:t.heading(key,text=name);t.column(key,width=w,minwidth=38,stretch=(key=='tipo'))
        sy=ttk.Scrollbar(host,orient='vertical',command=t.yview); sx=ttk.Scrollbar(host,orient='horizontal',command=t.xview);t.configure(yscrollcommand=sy.set,xscrollcommand=sx.set)
        sy.pack(side='right',fill='y');sx.pack(side='bottom',fill='x');t.pack(fill='both',expand=True);return t
    def ready(self):
        if self.busy: messagebox.showwarning('Em processamento','Aguarde a operacao atual terminar.',parent=self); return False
        return True
    def can_discard(self):
        return not self.dirty or messagebox.askyesno('Alteracoes de texturas','Descartar alteracoes de texturas nao salvas?',parent=self)
    def choose(self):
        if not self.ready() or not self.can_discard():return
        p=filedialog.askdirectory(parent=self,title='Selecione a pasta que contem os recursos (data)')
        if not p:return
        self.stop_play();self.source=Path(p).resolve()
        if (self.source / "data").is_dir() and self.source.name.casefold() != "data":
            self.source = self.source / "data"
        self.folder.set(str(self.source));self.rows=[];self.edits={};self.hashes={};self.dirty=False;self.project_path=None;self.clear_file();self.refresh()
        self.busy=True;self.stop.clear();self.status.set('Catalogando cabecalhos; nenhuma imagem sera gravada...')
        def work():
            try: self.events.put(('catalog',nt.catalog(self.source,self.stop,lambda n:self.events.put(('progress',f'{n} arquivos catalogados (sem extracao)')))))
            except Exception as exc:self.events.put(('error',str(exc)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=='progress':self.status.set(value)
                elif kind=='catalog':
                    self.busy=False;self.rows=value;self.refresh();self.status.set(f'{len(value)} arquivos catalogados. '+('Leitura interrompida.' if self.stop.is_set() else 'Nenhuma imagem exportada.'))
                elif kind=='done':self.busy=False;self.status.set(str(value));messagebox.showinfo('Concluido',str(value),parent=self)
                elif kind=='error':self.busy=False;self.status.set('Operacao interrompida: '+value);messagebox.showerror('Erro',value,parent=self)
        except queue.Empty:pass
        self.after(100,self.poll)
    def refresh(self):
        chosen=self.selected_rel; self.files.delete(*self.files.get_children()); q=self.query.get().casefold(); k=self.kind.get(); mods={r for r,_ in self.edits}
        for r in self.rows:
            rel=r['rel']; typ=r['kind']
            if q not in rel.casefold():continue
            if k=='Modificados' and rel not in mods:continue
            if k=='Imagens reconhecidas' and typ not in ('Quadros indexados','Atlas indexado','Imagem padrao','Imagem localizada'):continue
            if k=='Candidatos a sprites' and typ not in (*probe.KINDS,atlas.KIND):continue
            if k not in ('Todos','Modificados','Imagens reconhecidas','Candidatos a sprites') and k!=typ:continue
            self.files.insert('','end',iid=rel,text=('* ' if rel in mods else '')+rel,values=(typ,r['count'],r['dims'],f"{r['size']/1048576:.2f}"))
        if chosen and self.files.exists(chosen):self.files.selection_set(chosen);self.files.see(chosen)
        elif chosen:self.clear_file()
    def clear_file(self):
        self.stop_play();self.selected_rel=None;self.raw=None;self.assets=[];self.paired=[];self.pair_status='';self.frames.delete(*self.frames.get_children());self.details.set('Selecione um arquivo.');self.current_image=None;self.preview_info.set('');self.draw_preview()
    def select_file(self,event=None):
        sel=self.files.selection()
        if not sel or not self.source or self.busy:return
        rel=sel[0]
        if rel==self.selected_rel:return
        self.clear_file()
        try:
            self.selected_rel=rel; p=nt.source_path(self.source,rel)
            if p.stat().st_size>512*1024*1024:
                self.details.set('Arquivo acima de 512 MiB: apenas catalogado.');return
            self.raw=p.read_bytes();self.load_assets()
            self.update_frames();self.details.set(f'{len(self.assets)} recursos reconhecidos | {p.name} | {len(self.raw):,} bytes'.replace(',','.'))
            if self.pair_status:self.status.set(self.pair_status)
            elif not self.assets:self.status.set('Use Abrir por dentro para navegar em secoes e arquivos internos, ou Buscar imagens.')
        except Exception as exc:messagebox.showerror('Leitura',str(exc),parent=self)
    def open_internal(self,event=None):
        if event is not None and not self.files.identify_row(event.y):return
        if not self.ready() or not self.source:return
        self.select_file()
        if self.raw is None:return
        self.stop_play()
        from nitro_container_ui import InternalBrowser
        InternalBrowser(self,self.raw,self.selected_rel,self.source,self.paired)
    def deep_scan(self):
        if not self.ready() or self.raw is None:return
        self.stop_play()
        try:
            self.load_assets(deep=True);self.update_frames();self.details.set(f'{len(self.assets)} recursos reconhecidos | {self.selected_rel}')
            if self.assets:
                for r in self.rows:
                    if r['rel']==self.selected_rel and r['kind'] in ('Desconhecido','DXT candidato',*probe.KINDS):r['kind']='Imagem localizada';r['count']=len(self.assets)
                self.refresh()
            self.status.set(self.pair_status or 'Investigacao concluida. Formatos proprietarios ainda sem decodificador permanecem desconhecidos.')
        except Exception as exc:messagebox.showerror('Investigacao',str(exc),parent=self)
    def load_assets(self,deep=False):
        self.paired,self.pair_status=atlas.resolve(self.raw,self.selected_rel,self.rows,lambda rel:nt.source_path(self.source,rel).read_bytes())
        self.assets=self.paired+nt.assets(self.raw,deep=deep)
    def choose_pair(self):
        if not self.ready() or self.raw is None:return
        is_atlas=bool(atlas.directory(self.raw));is_control=bool(atlas.regions(self.raw))
        if not (is_atlas or is_control):
            messagebox.showinfo('Associacao','Selecione um atlas ou arquivo de controle / paletas reconhecido.',parent=self);return
        path=filedialog.askopenfilename(parent=self,initialdir=self.source,title='Selecione o arquivo de paletas' if is_atlas else 'Selecione o atlas de pixels')
        if not path:return
        try:
            p=Path(path).resolve()
            if not p.is_relative_to(self.source):raise ValueError('Escolha um arquivo dentro da pasta de recursos.')
            if p.stat().st_size>atlas.MAX_BYTES:raise ValueError('Parceiro acima do limite de 128 MiB.')
            other=p.read_bytes();rel=p.relative_to(self.source).as_posix()
            paired=atlas.paired_assets(self.raw,other,True,rel,True) if is_atlas else atlas.paired_assets(other,self.raw,False,rel,True)
            if not paired:raise ValueError('Nenhum ID e retangulo compativel entre esses arquivos.')
            self.paired=paired;self.assets=paired+nt.assets(self.raw);self.pair_status='Parceiro manual: '+rel;self.update_frames();self.status.set(self.pair_status)
        except Exception as exc:messagebox.showerror('Associacao',str(exc),parent=self)
    def collect_probe(self):
        if not self.ready():return
        if not self.source or not self.rows:
            messagebox.showinfo('Amostras','Selecione e catalogue a pasta do jogo primeiro.',parent=self);return
        if not messagebox.askyesno('Amostras de sprites','Coletar ate 8 arquivos originais selecionados pelo catalogo para pesquisa de sprites?\nNenhuma imagem sera extraida e o jogo nao sera alterado. Salve o ZIP fora do jogo.',parent=self):return
        dest=filedialog.asksaveasfilename(parent=self,defaultextension='.zip',filetypes=[('ZIP','*.zip')],initialfile='NITRO_AMOSTRAS_SPRITES.zip')
        if not dest:return
        self.stop_play();self.busy=True;root=self.source;rows=list(self.rows)
        def work():
            try:
                report=probe.collect(root,rows,dest,lambda n,total:self.events.put(('progress',f'Coletando amostras: {n}/{total}')))
                self.events.put(('done',f"{len(report['files'])} amostras copiadas; {len(report['missing'])} ausentes ou ignoradas.\n{dest}\nEnvie este ZIP para investigacao dos formatos."))
            except Exception as exc:self.events.put(('error',str(exc)))
        threading.Thread(target=work,daemon=True).start()
    def copy_rel(self):
        if self.selected_rel:self.clipboard_clear();self.clipboard_append(self.selected_rel);self.status.set('Nome copiado.')
    def update_frames(self,selected=None):
        selection=selected or self.frames.selection();self.frames.delete(*self.frames.get_children())
        for a in self.assets:
            k=a['key'];changed=(self.selected_rel,k) in self.edits
            self.frames.insert('','end',iid=k,values=(k+' | '+a['kind'],a.get('frame_id','-'),'Editado' if changed else ('Leitura' if a.get('readonly') else 'Original')))
        for k in selection:
            if self.frames.exists(k):self.frames.selection_add(k)
        if not self.frames.selection() and self.assets:self.frames.selection_set(self.assets[0]['key'])
        self.show_preview()
    def selected(self):
        s=self.frames.selection();return next((a for a in self.assets if s and a['key']==s[0]),None)
    def data_for(self,a,edited=True):
        k=(self.selected_rel,a['key']);return self.edits[k] if edited and k in self.edits else nt.original_bytes(self.raw,a)
    def select_frame(self,event=None):
        self.show_preview()
    def show_preview(self):
        a=self.selected();self.current_image=None
        if a and self.raw is not None:
            try:
                edited=(self.selected_rel,a['key']) in self.edits and self.mode.get()!='Original'; im=nt.open_image(self.data_for(a,edited));self.current_image=im.convert('RGBA');suffix=' | HD / dimensao alterada: apenas rascunho' if im.size!=(a['w'],a['h']) else ''
                self.preview_info.set(f"{a['key']} | {im.width} x {im.height} | {'Editado' if edited else 'Original'}{suffix}"+((' | '+a.get('note','')) if a.get('readonly') else ''))
            except Exception as exc:self.preview_info.set('Previa indisponivel: '+str(exc))
        else:self.preview_info.set('Nenhum recurso selecionado.')
        self.draw_preview()
    def draw_preview(self):
        self.canvas.delete('all');self.photo=None
        if self.current_image is None:
            self.canvas.create_text(max(10,self.canvas.winfo_width()//2),max(10,self.canvas.winfo_height()//2),text='Selecione uma imagem',fill='#e4e7eb');return
        from PIL import Image, ImageTk
        im=self.current_image.copy();w=max(16,self.canvas.winfo_width()-12);h=max(16,self.canvas.winfo_height()-12);im.thumbnail((w,h),Image.Resampling.LANCZOS)
        bg=Image.new('RGBA',im.size,(188,188,188,255));from PIL import ImageDraw
        d=ImageDraw.Draw(bg)
        for y in range(0,im.height,12):
            for x in range(0,im.width,12):
                if ((x//12)+(y//12))%2:d.rectangle((x,y,x+11,y+11),fill=(228,228,228,255))
        bg.alpha_composite(im);self.photo=ImageTk.PhotoImage(bg);self.canvas.create_image(self.canvas.winfo_width()//2,self.canvas.winfo_height()//2,image=self.photo)
    def step(self,delta):
        if not self.assets:return
        a=self.selected(); idx=self.assets.index(a) if a else 0; k=self.assets[(idx+delta)%len(self.assets)]['key'];self.frames.selection_set(k);self.frames.see(k);self.show_preview()
    def toggle_play(self):
        if self.play_id is not None:self.stop_play();return
        if self.busy:return
        if len(self.assets)<2 or any(a['kind']!='Quadro' for a in self.assets):return
        self.play.configure(text='Pausar');self._tick()
    def _tick(self):
        try:fps=max(1,min(60,int(self.fps.get())))
        except ValueError:fps=12
        self.step(1);self.play_id=self.after(max(16,1000//fps),self._tick)
    def stop_play(self):
        if self.play_id is not None:self.after_cancel(self.play_id);self.play_id=None
        if hasattr(self,'play'):self.play.configure(text='Reproduzir')
    def stage(self,a,data):
        if a.get('readonly'):raise ValueError('Atlas e regioes: somente leitura nesta versao.')
        if a['key'].startswith('palette:'):raise ValueError('Paleta candidata: apenas visualizacao/exportacao.')
        rel=self.selected_rel; self.hashes.setdefault(rel,nt.sha(self.raw));self.edits[(rel,a['key'])]=data;self.dirty=True
    def replace(self):
        if not self.ready():return
        self.stop_play();a=self.selected()
        if not a:return
        if a.get('readonly'):
            messagebox.showinfo('Somente leitura','A reinsercao de atlas ainda nao foi validada.',parent=self);return
        p=filedialog.askopenfilename(parent=self,title='Escolha a nova imagem',filetypes=[('Imagens','*.png *.dds *.bmp *.jpg *.jpeg *.webp'),('Todos','*')]);
        if not p:return
        try:
            data,size=nt.replacement_file(p)
            if size!=(a['w'],a['h']) and not messagebox.askyesno('Resolucao diferente','Guardar como rascunho HD? Ainda nao sera possivel gerar arquivo compativel com o jogo.',parent=self):return
            self.stage(a,data);self.update_frames();self.refresh();self.status.set(f'{len(self.edits)} recursos editados. Salve o projeto ou gere arquivos experimentais.')
        except Exception as exc:messagebox.showerror('Importacao',str(exc),parent=self)
    def undo(self):
        if not self.ready():return
        for k in self.frames.selection():self.edits.pop((self.selected_rel,k),None)
        self.dirty=True;self.update_frames();self.refresh();self.status.set(f'{len(self.edits)} recursos editados.')
    def clear_edits(self):
        if not self.ready() or not self.edits:return
        if messagebox.askyesno('Desfazer tudo','Remover todas as substituicoes do projeto atual?',parent=self):self.edits.clear();self.hashes.clear();self.dirty=True;self.update_frames();self.refresh()
    def copy_frame(self):
        if not self.ready():return
        self.stop_play();a=self.selected()
        if not a or a['kind']!='Quadro':return
        i=simpledialog.askinteger('Copiar quadro','Indice do quadro de origem (0 a '+str(len(self.assets)-1)+'):',parent=self,minvalue=0,maxvalue=len(self.assets)-1)
        if i is None:return
        try:self.stage(a,self.data_for(self.assets[i]));self.update_frames();self.refresh();self.status.set('Imagem copiada. O ID e tempo do quadro de destino permanecem originais.')
        except Exception as exc:messagebox.showerror('Quadro',str(exc),parent=self)
    def swap(self):
        if not self.ready():return
        self.stop_play();s=self.frames.selection();a=[a for a in self.assets if a['key'] in s]
        if len(a)!=2 or any(x['kind']!='Quadro' for x in a):messagebox.showinfo('Trocar quadros','Selecione exatamente dois quadros com Ctrl ou Shift.',parent=self);return
        try:
            d1,d2=[self.data_for(x) for x in a];self.stage(a[0],d2);self.stage(a[1],d1);self.update_frames();self.refresh();self.status.set('Imagens dos dois quadros trocadas; tempos e IDs mantidos.')
        except Exception as exc:messagebox.showerror('Quadros',str(exc),parent=self)
    def export(self,all_frames):
        if not self.ready() or self.raw is None:return
        self.stop_play();chosen=self.assets if all_frames else [a for a in self.assets if a['key'] in self.frames.selection()]
        if not chosen:return
        p=filedialog.askdirectory(parent=self,title='Escolha a pasta de exportacao');
        if not p:return
        target=Path(p).resolve()
        if target==self.source or target.is_relative_to(self.source):messagebox.showerror('Pasta','Escolha uma pasta fora dos recursos originais.',parent=self);return
        raw=self.raw;rel=self.selected_rel;edits=dict(self.edits);edited=self.mode.get()!='Original';self.busy=True
        def work():
            try:
                stem=Path(rel).name[:65]+'_'+hashlib.sha256(rel.encode()).hexdigest()[:8];out=None
                for i in range(1,100000):
                    out=target/f'{stem}_{i:03d}'
                    try:out.mkdir();break
                    except FileExistsError:continue
                else:raise ValueError('Muitas exportacoes.')
                for i,a in enumerate(chosen):
                    k=(rel,a['key']);data=edits[k] if edited and k in edits else nt.original_bytes(raw,a);name=a['key'].replace(':','_')
                    (out/(name+'.png')).write_bytes(nt.png_bytes(data))
                    if a.get('ext')=='dds' and data.startswith(b'DDS '):(out/(name+'.dds')).write_bytes(data)
                    if a.get('ext')=='bmp' and data.startswith(b'BM'):(out/(name+'.bmp')).write_bytes(data)
                    self.events.put(('progress',f'Exportando {i+1}/{len(chosen)}'))
                self.events.put(('done',f'{len(chosen)} recursos exportados em:\n{out}'))
            except Exception as exc:self.events.put(('error',str(exc)))
        threading.Thread(target=work,daemon=True).start()
    def save_project(self):
        if not self.ready() or not self.edits:return
        p=filedialog.asksaveasfilename(parent=self,defaultextension='.nttex',filetypes=[('Projeto de texturas','*.nttex')],initialfile=self.project_path.name if self.project_path else 'texturas.nttex')
        if not p:return
        try:nt.write_project(p,self.edits,self.hashes);self.project_path=Path(p);self.dirty=False;self.status.set('Projeto de texturas salvo: '+p)
        except Exception as exc:messagebox.showerror('Projeto',str(exc),parent=self)
    def load_project(self):
        if not self.ready() or not self.can_discard():return
        if not self.source:messagebox.showinfo('Originais','Selecione primeiro a pasta de recursos originais.',parent=self);return
        p=filedialog.askopenfilename(parent=self,filetypes=[('Projeto de texturas','*.nttex')]);
        if not p:return
        try:self.edits,self.hashes=nt.read_project(p,self.source);self.project_path=Path(p);self.dirty=False;self.update_frames();self.refresh();self.status.set(f'Projeto carregado: {len(self.edits)} substituicoes.')
        except Exception as exc:messagebox.showerror('Projeto',str(exc),parent=self)
    def build(self):
        if not self.ready() or not self.edits:return
        p=filedialog.askdirectory(parent=self,title='Pasta de saida fora do jogo');
        if not p:return
        if not messagebox.askyesno('Geracao experimental','Gerar apenas os arquivos alterados, em pasta separada?\nQuadros indexados serao limitados a 256 cores; dimensoes maiores nao sao aceitas. A validacao binaria nao garante funcionamento no jogo.',parent=self):return
        edits=dict(self.edits);hashes=dict(self.hashes);self.busy=True;self.stop_play()
        def work():
            try:
                out=nt.build_files(self.source,p,edits,hashes,lambda r:self.events.put(('progress','Reconstruindo '+r)))
                self.events.put(('done','Arquivos experimentais verificados em:\n'+str(out)+'\nNada foi instalado no jogo.'))
            except Exception as exc:self.events.put(('error',str(exc)))
        threading.Thread(target=work,daemon=True).start()
