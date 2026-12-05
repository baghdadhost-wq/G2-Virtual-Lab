using System;
using System.Linq;
using System.Reflection;
using Antmicro.Renode.Peripherals.Miscellaneous;
// Synthetic isolated ring command lifecycle. Not guest submission or panel output.
public static class G2RingLifecycle {
    static int checks;
    static void Need(bool ok,string reason){if(!ok)throw new Exception(reason);checks++;}
    static void Reject(Action action,string reason){bool denied=false;try{action();}catch(InvalidOperationException){denied=true;}Need(denied,reason);}
    public static void Run(){
        const uint ramBase=0x20000000,start=0x20001000,size=4096,list=0x20003000;
        var ram=new byte[0x8000];int writes=0;
        Func<uint,int,byte[]> read=(a,n)=>{
            if(a<ramBase || (ulong)a+(uint)n>ramBase+(uint)ram.Length)throw new InvalidOperationException("fixture read bounds");
            return ram.Skip((int)(a-ramBase)).Take(n).ToArray();
        };
        Action<uint,byte[]> write=(a,data)=>{
            if(a<ramBase || (ulong)a+(uint)data.Length>ramBase+(uint)ram.Length)throw new InvalidOperationException("fixture write bounds");
            writes++;Buffer.BlockCopy(data,0,ram,(int)(a-ramBase),data.Length);
        };
        Action<uint,uint[]> put=(a,words)=>Buffer.BlockCopy(words,0,ram,(int)(a-ramBase),words.Length*4);
        var prefix=(uint[])typeof(NemaRingConsumer).GetMethod("InitialWords",BindingFlags.NonPublic|BindingFlags.Static).Invoke(null,null);
        var gpu=new NemaRingConsumer(start,size,read,write);
        uint at=start+(uint)prefix.Length*4;
        put(start,prefix);
        // State-only list: register writes, no raster. Completion is a separate footer.
        put(list,new uint[]{0x110,0,0x114,0x00010001});
        put(at,new uint[]{0xf0,list,0x200f4,4});
        var before=(byte[])ram.Clone();
        Reject(()=>gpu.Submit((at+16)|2),"invalid flags");
        Need(gpu.Cursor==start&&gpu.ListsConsumed==0&&!gpu.InterruptPending&&writes==0&&ram.SequenceEqual(before),"rejection atomic");
        gpu.Submit((at+16)|4);
        Need(gpu.Cursor==at+16&&gpu.ListsConsumed==1&&gpu.ConsumedWords==4&&gpu.HasPendingWork,"pending list");
        Need(!gpu.InterruptPending&&gpu.CompletedId==0&&gpu.Draws==0&&writes==0,"no premature completion");
        uint footer=at+16,end=footer+32;
        put(footer,new uint[]{0x148,2,0xf8,1,0xff0000f0,end,0xff0000f4,size});
        before=(byte[])ram.Clone();
        Reject(()=>gpu.Submit(end|4),"incorrect completion id");
        Need(gpu.Cursor==footer&&gpu.HasPendingWork&&!gpu.InterruptPending&&gpu.CompletedId==0&&ram.SequenceEqual(before)&&writes==0,"bad footer atomic");
        put(footer,new uint[]{0x148,1,0xf8,1,0xff0000f0,end,0xff0000f4,size});
        gpu.Submit(end|4);
        Need(gpu.Cursor==end&&gpu.CompletedId==1&&gpu.InterruptPending&&!gpu.HasPendingWork,"real completion");
        Need(gpu.ListsConsumed==1&&gpu.ConsumedWords==4&&gpu.Draws==0&&gpu.PixelsWritten==0&&writes==0,"no fabricated raster");
        gpu.AcknowledgeInterrupt();
        Need(!gpu.InterruptPending&&gpu.CompletedId==1,"ack preserves id");
        before=(byte[])ram.Clone();
        Reject(()=>gpu.Submit(end|4),"duplicate doorbell");
        Need(gpu.Cursor==end&&gpu.CompletedId==1&&gpu.ListsConsumed==1&&ram.SequenceEqual(before),"duplicate atomic");
        gpu.Reset();
        Need(gpu.Cursor==start&&gpu.CompletedId==0&&gpu.ListsConsumed==0&&!gpu.InterruptPending&&!gpu.HasPendingWork,"reset state");
        Need(writes==0&&ram.SequenceEqual(before),"reset preserves RAM");
        gpu.Submit((at+16)|4);gpu.Submit(end|4);
        Need(gpu.CompletedId==1&&gpu.InterruptPending&&gpu.ListsConsumed==1,"fresh epoch");
        Console.WriteLine("G2_RING_LIFECYCLE "+checks);
    }
}
