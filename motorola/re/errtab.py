import sys
import struct,re
img=open(sys.argv[1]+'/image.bin','rb').read(); b=0x1393*16; DSB=0x342c0
codes=struct.unpack_from('<98H',img,b+0xe1d); tg=struct.unpack_from('<98H',img,b+0xe1d+0xc4)
lst=[l for l in open(sys.argv[1]+'/memoexp.lst').read().splitlines() if l.startswith('1393:')]
idx={int(l[5:9],16):i for i,l in enumerate(lst)}
def s(off):
    e=img.index(b'\0',DSB+off); return img[DSB+off:e].decode('latin1')
for c,t in sorted(zip(codes,tg),key=lambda x:(x[0] if x[0]<0x8000 else x[0]-0x10000)):
    i=idx.get(t); msgs=[]
    if i is None: print(c,'?'); continue
    for l in lst[i:i+40]:
        m=re.search(r'mov ax, 0x([0-9a-f]{4})$',l)
        if m and 0x5000<int(m.group(1),16)<0x7000:
            x=s(int(m.group(1),16)).strip()
            if x: msgs.append(x)
        if 'jmp 0x' in l and len(msgs)>=1: break
    sc=c if c<0x8000 else c-0x10000
    print(f"{sc:5d} @{t:04x}: "+" | ".join(msgs)[:150])
