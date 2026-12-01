import re,sys
img=open(sys.argv[1],'rb').read(); DSB=0x342c0
lst=open(sys.argv[2]).read().splitlines()
for s in sys.argv[3:]:
    i=img.find(s.encode(),DSB)
    while i>0 and img[i-1]!=0: i-=1
    off=i-DSB
    pat=re.compile(r'\b0x%x\b'%off)
    hits=[l for l in lst if pat.search(l)]
    print(f"{s!r} DS:{off:#06x} -> {len(hits)} refs"); [print("   ",h[:80]) for h in hits[:6]]
