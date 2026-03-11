#!/usr/bin/env python3
"""ringbuf - Ring buffer / circular queue implementation. Zero deps."""
import sys,json
class RingBuffer:
    def __init__(self,size):self.buf=[None]*size;self.size=size;self.head=0;self.count=0
    def push(self,val):self.buf[self.head]=val;self.head=(self.head+1)%self.size;self.count=min(self.count+1,self.size)
    def items(self):
        start=(self.head-self.count)%self.size
        return [self.buf[(start+i)%self.size] for i in range(self.count)]
    def __repr__(self):return f'RingBuffer({self.items()})'
def main():
    size=int(sys.argv[1]) if len(sys.argv)>1 else 10
    rb=RingBuffer(size)
    print(f'Ring buffer (size={size}). Commands: push <val>, show, quit')
    for line in sys.stdin:
        cmd=line.strip().split()
        if not cmd:continue
        if cmd[0]=='push':rb.push(cmd[1]);print(f'  [{rb.count}/{rb.size}]')
        elif cmd[0]=='show':print(f'  {rb.items()}')
        elif cmd[0] in('quit','exit'):break
if __name__=='__main__':main()
