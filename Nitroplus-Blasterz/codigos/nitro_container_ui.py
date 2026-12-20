# Janela de exploração interna: expande nós, apresenta metadados e exporta somente a seleção.
"""Internal file browser. Nothing is extracted until the user selects Export."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import threading, queue
import nitro_container as nc
import nitro_textures as nt

MAX_NODES=30000
MAX_EXTRA_BUFFERS=256*1024*1024

class InternalBrowser(tk.Toplevel):
    def __init__(self,parent,raw,rel,game_root,paired=None):
        super().__init__(parent)
        self.title('Explorador de conteudo interno - V1.17')
        self.geometry('1050x610');self.minsize(760,480)
        self.game_root=Path(game_root).resolve(); self.rel=rel; self.paired=paired or []
        self.nodes={};self.loaded=set();self.pending=set();self.events=queue.Queue();self.next_id=0
        self.buffers={id(raw):len(raw)};self.root_buffer=id(raw);self.closed=False
        self.preview=None;self.photo=None;self.poll_id=None;self.searching=set()
        self.status=tk.StringVar(value='Abra as setas para navegar. Nenhum recurso sera gravado automaticamente.')
        self._layout();self.root_id=self.add_node('',nc.root(raw,Path(rel).name))
        self.tree.selection_set(self.root_id);self.tree.focus(self.root_id);self.tree.item(self.root_id,open=True)
        self.load_children(self.root_id);self.poll();self.protocol('WM_DELETE_WINDOW',self.close)
    def _layout(self):
        top=ttk.Frame(self,padding=(8,6));top.pack(fill='x')
        ttk.Label(top,text='Conteudo interno | '+self.rel,wraplength=960).pack(anchor='w')
        bar=ttk.Frame(self,padding=(8,0));bar.pack(fill='x')
        for label,fn in [('Abrir selecionado',self.open_selected),('Buscar imagens na regiao',self.search_selected),('Exportar imagem PNG',lambda:self.export(True)),('Exportar dados brutos',lambda:self.export(False))]:
            ttk.Button(bar,text=label,command=fn).pack(side='left',padx=(0,5))
        ttk.Label(self,textvariable=self.status,wraplength=950,padding=8).pack(side='bottom',fill='x')
        panes=ttk.Panedwindow(self,orient='horizontal');panes.pack(fill='both',expand=True,padx=8,pady=6)
        left=ttk.Frame(panes);right=ttk.Frame(panes);panes.add(left,weight=5);panes.add(right,weight=4)
        self.tree=ttk.Treeview(left,columns=('kind','offset','size'),show='tree headings',selectmode='browse')
        self.tree.heading('#0',text='Arquivo / secao / registro');self.tree.column('#0',width=220,minwidth=120)
        for key,label,w in [('kind','Tipo',140),('offset','Offset (hex)',85),('size','Bytes',90)]:
            self.tree.heading(key,text=label);self.tree.column(key,width=w,minwidth=65,stretch=False)
        ys=ttk.Scrollbar(left,orient='vertical',command=self.tree.yview);xs=ttk.Scrollbar(left,orient='horizontal',command=self.tree.xview)
        self.tree.configure(yscrollcommand=ys.set,xscrollcommand=xs.set);ys.pack(side='right',fill='y');xs.pack(side='bottom',fill='x');self.tree.pack(fill='both',expand=True)
        self.tree.bind('<<TreeviewOpen>>',lambda e:self.load_children(self.tree.focus()))
        self.tree.bind('<<TreeviewSelect>>',lambda e:self.show_selected())
        self.tree.bind('<Return>',lambda e:self.open_selected())
        self.tabs=ttk.Notebook(right);self.tabs.pack(fill='both',expand=True)
        p=ttk.Frame(self.tabs);m=ttk.Frame(self.tabs);self.tabs.add(p,text='Previa');self.tabs.add(m,text='Dados / hexadecimal')
        self.canvas=tk.Canvas(p,bg='#28303b',highlightthickness=0);self.canvas.pack(fill='both',expand=True);self.canvas.bind('<Configure>',lambda e:self.draw())
        self.info=tk.Text(m,wrap='none',font=('Consolas',10),height=10,width=40);sy=ttk.Scrollbar(m,orient='vertical',command=self.info.yview);sx=ttk.Scrollbar(m,orient='horizontal',command=self.info.xview);self.info.configure(yscrollcommand=sy.set,xscrollcommand=sx.set,state='disabled');sy.pack(side='right',fill='y');sx.pack(side='bottom',fill='x');self.info.pack(fill='both',expand=True)
        ttk.Label(right,text='Somente leitura. Entradas candidatas nao confirmam um formato. Offset relativo ao fluxo indicado.',wraplength=420).pack(fill='x',pady=4)
    def add_node(self,parent,node):
        if len(self.nodes)>=MAX_NODES:raise ValueError('Limite de 30.000 itens nesta janela.')
        if id(node.buffer) not in self.buffers:
            if sum(v for k,v in self.buffers.items() if k!=self.root_buffer)+len(node.buffer)>MAX_EXTRA_BUFFERS:raise ValueError('Limite de 256 MiB de buffers internos; reabra a janela para explorar outra regiao.')
            self.buffers[id(node.buffer)]=len(node.buffer)
        self.next_id+=1;key='n'+str(self.next_id);self.nodes[key]=node
        self.tree.insert(parent,'end',iid=key,text=node.name,values=(node.kind,'-' if node.archive_member>=0 else f'{node.start:X}','-' if node.archive_member>=0 else f'{node.size:,}'))
        if node.expandable:self.tree.insert(key,'end',iid=key+'_dummy',text='Abrir para ler...')
        return key
    def selected(self):
        sel=self.tree.selection();return sel[0] if sel and sel[0] in self.nodes else None
    def open_selected(self):
        key=self.selected()
        if key:self.tree.item(key,open=True);self.load_children(key)
    def load_children(self,key):
        if key not in self.nodes or key in self.loaded or key in self.pending:return
        node=self.nodes[key]
        if not node.expandable:return
        self.pending.add(key);self.status.set('Lendo estrutura interna de '+node.name+'...')
        def work():
            try:self.events.put(('expand',key,(nc.paired_children(node,self.paired) if key==self.root_id else [])+nc.expand(node)))
            except Exception as exc:self.events.put(('error',key,str(exc)))
        threading.Thread(target=work,daemon=True).start()
    def search_selected(self):
        key=self.selected()
        if not key or key in self.pending or key in self.searching:return
        node=self.nodes[key]
        if node.archive_member>=0:
            self.open_selected();self.status.set('Abra primeiro o conteudo descomprimido da entrada ZIP.');return
        if node.asset or node.depth>=nc.MAX_DEPTH:return
        self.searching.add(key);self.status.set('Procurando PNG, DDS e BMP validos nesta regiao...')
        def work():
            try:self.events.put(('search',key,nc.image_children(node,node.bytes())))
            except Exception as exc:self.events.put(('error',key,str(exc)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        if self.closed:return
        try:
            while True:
                kind,key,value=self.events.get_nowait();self.pending.discard(key);self.searching.discard(key)
                dummy=key+'_dummy'
                if self.tree.exists(dummy) and kind!='search':self.tree.delete(dummy)
                if kind=='error':self.status.set('Leitura interrompida: '+value);continue
                if kind=='expand':self.loaded.add(key)
                existing={(self.nodes[c].start,self.nodes[c].size,self.nodes[c].kind,self.nodes[c].archive_member) for c in self.tree.get_children(key) if c in self.nodes}
                count=0
                try:
                    for node in value:
                        sig=(node.start,node.size,node.kind,node.archive_member)
                        if kind=='search' and sig in existing:continue
                        self.add_node(key,node);existing.add(sig);count+=1
                except ValueError as exc:self.status.set(str(exc));continue
                if kind=='search':self.tree.item(key,open=True)
                if key==self.root_id and kind=='expand' and self.selected()==key:
                    first=next((c for c in self.tree.get_children(key) if c in self.nodes and self.nodes[c].asset),None)
                    if first:self.tree.selection_set(first);self.tree.focus(first);self.tree.see(first)
                self.status.set(f'{count} novos itens internos. '+('Formato nao identificado nesta regiao; dados brutos disponiveis.' if not value and kind=='expand' else 'Nenhum arquivo exportado.'))
        except queue.Empty:pass
        self.poll_id=self.after(80,self.poll)
    def show_selected(self):
        self.preview=None;self.photo=None;key=self.selected()
        self.info.configure(state='normal');self.info.delete('1.0','end')
        if key:
            node=self.nodes[key];text=nc.metadata(node)
            if node.asset:
                try:
                    self.preview=nt.open_image(nc.preview_bytes(node)).convert('RGBA');self.tabs.select(0)
                except Exception as exc:text+='\n\nPrevia indisponivel: '+str(exc);self.tabs.select(1)
            else:self.tabs.select(1)
            self.info.insert('1.0',text)
        self.info.configure(state='disabled');self.draw()
    def draw(self):
        self.canvas.delete('all');self.photo=None
        w=max(16,self.canvas.winfo_width());h=max(16,self.canvas.winfo_height())
        if self.preview is None:
            self.canvas.create_text(w//2,h//2,text='Selecione uma imagem decodificada',fill='white',width=max(100,w-20));return
        from PIL import Image,ImageTk,ImageDraw
        im=self.preview.copy();im.thumbnail((max(1,w-12),max(1,h-12)),Image.Resampling.LANCZOS);bg=Image.new('RGBA',im.size,(190,190,190,255));d=ImageDraw.Draw(bg)
        for y in range(0,im.height,12):
            for x in range(0,im.width,12):
                if (x//12+y//12)%2:d.rectangle((x,y,x+11,y+11),fill=(225,225,225,255))
        bg.alpha_composite(im);self.photo=ImageTk.PhotoImage(bg);self.canvas.create_image(w//2,h//2,image=self.photo)
    def export(self,image):
        key=self.selected()
        if not key:return
        node=self.nodes[key]
        if image and not node.asset:
            messagebox.showinfo('Exportacao','Selecione uma imagem decodificada.',parent=self);return
        p=filedialog.asksaveasfilename(parent=self,defaultextension='.png' if image else '.bin',initialfile=f'recurso_{node.start:08X}'+('.png' if image else '.bin'),filetypes=[('PNG','*.png')] if image else [('Dados binarios','*.bin'),('Todos','*')]);
        if not p:return
        try:
            target=Path(p).resolve()
            if target.is_relative_to(self.game_root):raise ValueError('Salve fora da pasta do jogo.')
            data=nt.png_bytes(nc.preview_bytes(node)) if image else node.bytes();target.write_bytes(data);self.status.set(f'Exportado: {target} ({len(data):,} bytes)')
        except Exception as exc:messagebox.showerror('Exportacao',str(exc),parent=self)
    def close(self):
        self.closed=True
        if self.poll_id is not None:self.after_cancel(self.poll_id)
        self.destroy()
