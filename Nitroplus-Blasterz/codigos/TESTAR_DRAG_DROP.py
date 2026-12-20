"""Valida exportação local sem acesso ao jogo ou aos arquivos proprietários."""
import io
from pathlib import Path
import tempfile
from unittest.mock import patch
import zipfile
from PIL import Image
import nitro_core as core
import nitro_drag_drop as drag
import nitro_textures as textures

def png(color):
    buf = io.BytesIO()
    Image.new('RGBA', (16, 16), color).save(buf, format='PNG')
    return buf.getvalue()

def reject(fn, error):
    try:
        fn()
    except error:
        return
    raise AssertionError('Operação inválida foi aceita.')

def test():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        original = root / 'backup'
        original.mkdir()
        data = root / 'data'
        (data / 'nested').mkdir(parents=True)
        old, new = png('blue'), png('red')
        image = data / 'nested' / 'resource'
        image.write_bytes(old)
        edits = {('nested/resource', 'image:0'): new}
        hashes = {'nested/resource': textures.sha(old)}
        text_names = (core.EN_NAME, core.FONT03_NAME, core.FONT04_NAME)
        for name in text_names:
            (original / name).write_bytes(b'synthetic-original')
        # A geração TDF/BMF real é a rotina preexistente. Simular somente seu
        # contrato de retorno, pois os hashes proprietários não acompanham o teste.
        def fake_generate(base, target, *args, **kwargs):
            target.mkdir()
            for name in text_names:
                (target / name).write_bytes(b'changed' if name != core.FONT04_NAME else b'synthetic-original')
            return {'avisos': [], 'arquivos_gerados': {n: '' for n in text_names}}
        out = root / 'mod.zip'
        with patch.object(core, 'create_outputs', fake_generate), \
             patch.object(core, 'load_backup_sources', return_value=(original, [], [])), \
             patch.object(core, 'read_known', side_effect=lambda p,n: p.read_bytes()):
            result = drag.export_zip(out, text_source=original, en=[], jp=[],
                translations={(1,0):'PT'}, texture_source=data, edits=edits, hashes=hashes)
        assert set(result['arquivos']) == {'data/'+core.EN_NAME, 'data/'+core.FONT03_NAME, 'data/nested/resource'}
        with zipfile.ZipFile(out) as z:
            assert z.testzip() is None
            assert z.read('data/nested/resource') == new
        assert image.read_bytes() == old
        assert (original/core.EN_NAME).read_bytes() == b'synthetic-original'
        preserved = out.read_bytes()
        reject(lambda: drag.export_zip(out, texture_source=data, edits=edits, hashes=hashes), FileExistsError)
        assert out.read_bytes() == preserved
        empty = root/'empty.zip'
        reject(lambda: drag.export_zip(empty, texture_source=data, edits={('nested/resource','image:0'):old}, hashes=hashes), ValueError)
        assert not empty.exists()
        reject(lambda: drag.export_zip(empty, texture_source=data, edits=edits, hashes={}), ValueError)
        assert not empty.exists()
        reject(lambda: drag.export_zip(data/'unsafe.zip', texture_source=data, edits=edits, hashes=hashes), ValueError)
        reject(lambda: drag.export_zip(empty, texture_source=data, edits={('../outside','image:0'):new}, hashes={'../outside':'x'}), ValueError)
        assert not empty.exists()
        texture_only = root/'textures.zip'
        assert drag.export_zip(texture_only, texture_source=data, edits=edits, hashes=hashes)['arquivos'] == ['data/nested/resource']
    print('OK: ZIP combinado, texturas, caminhos, bytes alterados, integridade, proteção de origem e destino.')

if __name__ == '__main__':
    test()
