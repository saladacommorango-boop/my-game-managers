#!/usr/bin/env python3
# Decodificação binária, identificação de PNG/DDS/BMP e controles, paletas e quadros indexados.
"""Format detectors and decoders from the local Nitroplus extractor V002."""
import argparse
import csv
import hashlib
import json
import mmap
import os
import queue
import struct
import threading
import zlib
from pathlib import Path

VERSION = 'V002'
PNG = b'\x89PNG\r\n\x1a\n'
MAX_IMAGE = 512 * 1024 * 1024

def u32(data, off):
    return struct.unpack_from('<I', data, off)[0]

def chunk(kind, payload):
    return struct.pack('>I', len(payload)) + kind + payload + struct.pack('>I', zlib.crc32(kind + payload) & 0xffffffff)

def palette_png(raw):
    # 16x16 swatches, each 16x16 pixels. Preserve the fourth channel as alpha.
    rows = []
    for y in range(16):
        row = b''.join(raw[(y*16+x)*4:(y*16+x+1)*4]*16 for x in range(16))
        rows.extend([b'\0' + row]*16)
    return PNG + chunk(b'IHDR', struct.pack('>IIBBBBB',256,256,8,6,0,0,0)) + chunk(b'IDAT', zlib.compress(b''.join(rows))) + chunk(b'IEND', b'')


def frame_container(data):
    """Identify the verified indexed-frame format using its complete directory.

    Header fields 2/3 and the word following the table are preserved but
    their semantics have not yet been established. No filename dependency.
    """
    if len(data) < 24:
        return None
    w,h,field2,field3,n = struct.unpack_from('<5I',data,0)
    if not (1<=w<=8192 and 1<=h<=8192 and 2<=w*h<=32*1024*1024
            and w*h%2==0 and 1<=n<=100000):
        return None
    palette_start=24+12*n
    data_start=palette_start+1024*n
    if data_start>=len(data): return None
    entries=[]
    end=data_start
    for i in range(n):
        frame_id,off,size=struct.unpack_from('<III',data,20+12*i)
        if off!=end or size<4 or size%2 or off+size>len(data):
            return None
        if i and frame_id<entries[-1]['frame_id']: return None
        entries.append({'index':i,'frame_id':frame_id,'offset':off,'size':size,
                        'palette_offset':palette_start+1024*i})
        end=off+size
    if end!=len(data): return None
    return {'width':w,'height':h,'field2':field2,'field3':field3,
            'table_end_field':u32(data,20+12*n),'entries':entries}


def decode_frame(raw,pixel_count):
    """16-bit LE tokens, flags MSB first, 12-bit word distance, 4-bit length."""
    if len(raw)%2: raise ValueError('Quadro com tamanho impar.')
    words=struct.unpack('<%dH'%(len(raw)//2),raw)
    out=bytearray(); p=0
    while p<len(words):
        flags=words[p]; p+=1
        if p==len(words): raise ValueError('Grupo de tokens vazio.')
        for bit in range(15,-1,-1):
            if p==len(words): break
            value=words[p]; p+=1
            if flags & (1<<bit):
                distance=2*((value&0xfff)+1)
                length=2*((value>>12)+2)
                if distance>len(out) or len(out)+length>pixel_count:
                    raise ValueError('Referencia LZ invalida ou tamanho excedido.')
                # A backreference may overlap itself. Repeat only the existing
                # suffix when it is shorter than the requested length.
                if length<=distance:
                    pos=len(out)-distance
                    out.extend(out[pos:pos+length])
                else:
                    pattern=out[-distance:]
                    out.extend((pattern*((length+distance-1)//distance))[:length])
            else:
                if len(out)+2>pixel_count: raise ValueError('Tamanho excedido.')
                out.extend(value.to_bytes(2,'little'))
    if len(out)!=pixel_count:
        raise ValueError(f'Tamanho descomprimido inesperado: {len(out)} / {pixel_count}.')
    return bytes(out)


def frame_png(indices,palette,w,h):
    """Lossless indexed PNG, original alpha and BGRA -> RGB palette order."""
    colors=bytearray(); alpha=bytearray()
    for i in range(0,1024,4):
        b,g,r,a=palette[i:i+4]
        colors.extend((r,g,b)); alpha.append(a)
    scan=b''.join(b'\0'+indices[y*w:(y+1)*w] for y in range(h))
    return (PNG+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,3,0,0,0))
            +chunk(b'PLTE',bytes(colors))+chunk(b'tRNS',bytes(alpha))
            +chunk(b'IDAT',zlib.compress(scan,3))+chunk(b'IEND',b''))


def control_sections(data):
    """Conservative recognition of the specific 8-section sample layout."""
    if len(data) < 48 or u32(data,0) != 100 or u32(data,4) != 1:
        return None
    offsets = list(struct.unpack_from('<8I',data,16))
    if offsets[0] != 48 or offsets != sorted(set(offsets)) or offsets[-1]+8 > len(data):
        return None
    ends = offsets[1:] + [len(data)]
    sections = []
    for i,(a,b) in enumerate(zip(offsets,ends)):
        if b-a < 8 or u32(data,a) != 100:
            return None
        sections.append({'section': i, 'offset': a, 'size': b-a, 'count_field':u32(data,a+4)})
    n = sections[0]['count_field']
    if not (1 <= n <= 1024 and sections[0]['size'] == 8+1024*n):
        return None
    return sections

def png_extent(data,p):
    pos = p + len(PNG); dims = None; idat = False
    while pos+12 <= len(data) and pos-p <= MAX_IMAGE:
        n = struct.unpack_from('>I',data,pos)[0]
        end = pos+12+n
        if end>len(data) or end-p>MAX_IMAGE:
            return None
        kind = data[pos+4:pos+8]
        expected = struct.unpack_from('>I',data,end-4)[0]
        if zlib.crc32(data[pos+4:end-4]) & 0xffffffff != expected:
            return None
        if pos == p+8:
            if kind != b'IHDR' or n != 13:
                return None
            dims = struct.unpack_from('>II',data,pos+8)
            if not all(0 < x <= 65536 for x in dims):
                return None
        if kind==b'IDAT': idat = True
        if kind==b'IEND':
            return (end-p,*dims,'PNG') if n==0 and dims and idat else None
        pos = end
    return None

def dds_extent(data,p):
    # Only simple 2D textures with known block-compressed formats. No DX10,
    # cubemap, volume, uncompressed pitch ambiguity, or guessed lengths.
    if p+128>len(data) or u32(data,p+4)!=124 or u32(data,p+76)!=32:
        return None
    h,w = u32(data,p+12),u32(data,p+16)
    mip = max(1,u32(data,p+28)); caps2 = u32(data,p+112)
    flags = u32(data,p+80); fmt = data[p+84:p+88]
    block = {b'DXT1':8,b'DXT2':16,b'DXT3':16,b'DXT4':16,b'DXT5':16,b'ATI1':8,b'ATI2':16,b'BC4U':8,b'BC4S':8,b'BC5U':16,b'BC5S':16}.get(fmt)
    if not (flags & 4 and block and 0<w<=32768 and 0<h<=32768 and caps2==0 and u32(data,p+24)<=1 and mip<=max(w,h).bit_length()):
        return None
    length = 128
    for i in range(mip):
        length += ((max(1,w>>i)+3)//4)*((max(1,h>>i)+3)//4)*block
    if length>MAX_IMAGE or p+length>len(data): return None
    return (length,w,h,fmt.decode('ascii'))

def bmp_extent(data,p):
    # Only conventional, uncompressed BMP with a self-contained pixel array.
    if p+54>len(data): return None
    size, reserved, pixels, dib = struct.unpack_from('<4I',data,p+2)
    if reserved or dib!=40 or not 54<=pixels<size<=MAX_IMAGE or p+size>len(data): return None
    w,h,planes,bpp,comp = struct.unpack_from('<iiHHI',data,p+18)
    if not (0<w<=32768 and 0<abs(h)<=32768 and planes==1 and bpp in (24,32) and comp==0): return None
    row = ((w*bpp+31)//32)*4
    if pixels+row*abs(h)>size: return None
    return (size,w,abs(h),f'BMP{bpp}')

def images(data):
    for sig,ext,fn in [(PNG,'png',png_extent),(b'DDS ','dds',dds_extent),(b'BM','bmp',bmp_extent)]:
        start=0
        while True:
            p=data.find(sig,start)
            if p<0: break
            result=fn(data,p)
            if result:
                size,w,h,fmt=result
                yield p,size,w,h,fmt,ext
                start=p+size
            else: start=p+1
