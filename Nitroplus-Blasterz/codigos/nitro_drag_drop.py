"""Exporta um ZIP local com arquivos completos modificados e estrutura data/.

Não instala, não gera modloader nem distribui os originais junto do editor.
Reutiliza os validadores TDF/BMF e de texturas; formatos experimentais
continuam sujeitos às mesmas limitações.
"""
from collections import defaultdict
from pathlib import Path, PurePosixPath
import tempfile
import zipfile

import nitro_core as core
import nitro_textures as textures


def export_zip(destination, *, text_source=None, en=None, jp=None,
               translations=None, erasures=None, texture_source=None,
               edits=None, hashes=None):
    """Gera exclusivamente arquivos cujos bytes mudaram, sem sobrescrever ZIP."""
    dest = Path(destination).resolve()
    if dest.suffix.lower() != '.zip':
        raise ValueError('O destino precisa terminar em .zip.')
    if dest.exists():
        raise FileExistsError('Escolha um ZIP novo; nada foi sobrescrito.')
    edits, hashes = edits or {}, hashes or {}
    if edits and texture_source is None:
        raise ValueError('Selecione a pasta data original das texturas.')
    for source in (text_source, texture_source):
        if source is not None and dest.is_relative_to(Path(source).resolve()):
            raise ValueError('Escolha um destino fora das pastas de origem.')
    if not dest.parent.is_dir():
        raise ValueError('A pasta de destino não existe.')

    # O ZIP só é criado depois que todos os arquivos tiverem sido validados.
    payloads = {}
    seen = set()
    warnings = []
    def add(relative, raw, rebuilt):
        rel = PurePosixPath(relative)
        if rel.is_absolute() or not rel.parts or '..' in rel.parts or '\\' in relative or ':' in relative:
            raise ValueError('Caminho inválido: ' + relative)
        if raw == rebuilt:
            return
        arc = 'data/' + rel.as_posix()
        if arc.casefold() in seen:
            raise ValueError('Conflito de saída entre arquivos: ' + arc)
        seen.add(arc.casefold())
        payloads[arc] = rebuilt

    if text_source is not None:
        if en is None or jp is None:
            raise ValueError('Carregue os originais de texto.')
        # Gera TDF e ambas as fontes usando a rotina já validada.
        with tempfile.TemporaryDirectory(prefix='nitro_drag_') as tmp:
            target = Path(tmp) / 'gerados'
            manifest = core.create_outputs(text_source, target, en, jp,
                                           translations or {}, erasures or set(),
                                           make_fonts=True)
            warnings.extend(manifest['avisos'])
            base, _, _ = core.load_backup_sources(text_source)
            for name in manifest['arquivos_gerados']:
                raw = core.read_known(base / name, name)
                add(name, raw, (target / name).read_bytes())

    if edits:
        root = Path(texture_source).resolve()
        # Não permita prefixar data/ duas vezes quando a raiz for a do jogo.
        if (root / 'data').is_dir() and root.name.casefold() != 'data':
            raise ValueError('Selecione a subpasta data para exportar as texturas.')
        groups = defaultdict(dict)
        for (rel, key), data in edits.items():
            groups[rel][key] = data
        for rel, changes in groups.items():
            raw = textures.source_path(root, rel).read_bytes()
            if textures.sha(raw) != hashes.get(rel):
                raise ValueError('Original mudou: ' + rel)
            add(rel, raw, textures.rebuild(raw, changes))

    if not payloads:
        raise ValueError('Nenhum arquivo modificado para exportar.')
    created = False
    try:
        # Modo exclusivo evita substituir ZIP existente, mesmo em caso de corrida.
        with dest.open('xb') as output:
            created = True
            with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                for name, data in sorted(payloads.items()):
                    z.writestr(name, data)
        with zipfile.ZipFile(dest) as z:
            if z.testzip() is not None or set(z.namelist()) != set(payloads):
                raise IOError('Falha de integridade do ZIP.')
            for name, data in payloads.items():
                if core.sha(z.read(name)) != core.sha(data):
                    raise IOError('Falha de verificação: ' + name)
    except Exception:
        if created:
            dest.unlink(missing_ok=True)
        raise
    return {'arquivos': sorted(payloads), 'avisos': warnings, 'saida': str(dest)}
