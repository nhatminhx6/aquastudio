"""Swift 6.4 with -O can declare an async frame smaller than the code uses, which corrupts the heap.

Compares, for every async function in a binary, the declared frame size with the highest frame offset
its machine code touches. Usage: python3 -I tests/async_frames.py path/to/binary
"""
import re,struct,subprocess,sys

WIDTH={'x':8,'d':8,'w':4,'s':4,'q':16,'h':2,'b':1}

def check(path):
    run=lambda *a:subprocess.run(a,capture_output=True,text=True,check=True).stdout
    symbols={}
    for line in run('nm','-arch','arm64',path).splitlines():
        parts=line.split()
        if len(parts)==3: symbols[parts[2]]=int(parts[0],16)
    data=open(path,'rb').read()
    segments=[(int(a,16),int(s,16),int(o)) for a,s,o in re.findall(
        r'sectname \S+\n\s+segname \S+\n\s+addr (0x\w+)\n\s+size (0x\w+)\n\s+offset (\d+)',run('otool','-arch','arm64','-l',path))]
    def word(address):
        for start,size,offset in segments:
            if start<=address<start+size: return struct.unpack_from('<I',data,offset+address-start)[0]
        raise SystemExit(f'cannot read {address:#x}')
    declared={name[:-2]:word(address+4) for name,address in symbols.items() if name.endswith('Tu')}
    used={};current=None
    for line in run('otool','-arch','arm64','-tv',path).splitlines():
        if line.endswith(':') and not line.startswith('0'):
            name=line[:-1]
            current=re.sub(r'T[YQ]\d*_$','',name) if re.search(r'T[YQ]\d*_$',name) else name
            continue
        if current not in declared: continue
        # x22 holds the frame at entry and after each resume until it is reloaded from memory.
        for op,regs,offset in re.findall(r'\t(str|stur|ldr|ldur|stp|ldp)\t(.+?), \[x22, #(0x[0-9a-f]+)\]',line):
            first=regs.split(',')[0].strip()
            end=int(offset,16)+WIDTH.get(first[0],8)*(2 if op.endswith('p') else 1)
            used[current]=max(used.get(current,0),end)
    return [(name,declared[name],end) for name,end in used.items() if end>declared[name]],len(declared)

if __name__=='__main__':
    bad,total=check(sys.argv[1])
    if not total: raise SystemExit('FAIL no async functions found; the check cannot see this binary')
    for name,size,end in bad:
        print(f'FAIL {name}: frame {size:#x}, code uses {end:#x}')
    print(f'{total} async functions, {len(bad)} overflow')
    raise SystemExit(bool(bad))
