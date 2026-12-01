# Load MEMOEXP.EXE, apply relocations at base 0, enumerate code segments, linear-disassemble each.
import sys,os
OUT=sys.argv[1] if len(sys.argv)>1 else 'build'; os.makedirs(OUT,exist_ok=True)
import struct,capstone,collections
d=open('motorola/memoexp/MEMOEXP.EXE','rb').read()
nrel=struct.unpack_from('<H',d,6)[0]; relo=struct.unpack_from('<H',d,0x18)[0]; H=struct.unpack_from('<H',d,8)[0]*16
img=bytearray(d[H:])
DG=0x342c
segs=set()
for i in range(nrel):
    o,s=struct.unpack_from('<HH',d,relo+4*i)
    v=struct.unpack_from('<H',img,s*16+o)[0]
    segs.add(v)
cs=sorted(x for x in segs if x<DG)
print("segments:",len(cs), [hex(x) for x in cs][:80])
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_16); md.skipdata=True
out=open(OUT+'/memoexp.lst','w')
bounds=cs+[DG]
for a,b in zip(bounds,bounds[1:]):
    code=bytes(img[a*16:b*16])
    for ins in md.disasm(code,0):
        out.write(f"{a:04x}:{ins.address:04x}  {ins.bytes.hex():14s} {ins.mnemonic} {ins.op_str}\n")
out.close()
open(OUT+'/image.bin','wb').write(img)
