using System;
using System.Reflection;
using Antmicro.Renode.Core;
using Antmicro.Renode.Peripherals.Bus;
using Antmicro.Renode.Peripherals.Miscellaneous;
// Test-only register interface, NOT the Apollo510 GPU register map.
namespace Antmicro.Renode.Peripherals.Miscellaneous {
 public sealed class G2GuestRasterPort : IDoubleWordPeripheral, IKnownSize {
  readonly IMachine machine;
  NemaRingConsumer gpu;
  const uint Start=0x20001000, Extent=4096;
  public G2GuestRasterPort(IMachine machine){this.machine=machine;Reset();}
  public long Size=>0x100;
  public uint Accepted{get;private set;}
  public uint Rejected{get;private set;}
  public uint RasterWrites{get;private set;}
  public uint PrefixWords{get;private set;}
  public uint Lists=>gpu.ListsConsumed;
  public uint Completed=>gpu.CompletedId;
  public uint Words=>gpu.ConsumedWords;
  public bool Pending=>gpu.InterruptPending;
  void Bounds(uint a,int n){if(a<0x20000000 || n<0 || (ulong)a+(uint)n>0x20080000)throw new InvalidOperationException("fixture bounds");}
  public void SeedPrefix(){
   var words=(uint[])typeof(NemaRingConsumer).GetMethod("InitialWords",BindingFlags.NonPublic|BindingFlags.Static).Invoke(null,null);
   var data=new byte[words.Length*4];Buffer.BlockCopy(words,0,data,0,data.Length);
   Bounds(Start,data.Length);machine.SystemBus.WriteBytes(data,Start);PrefixWords=(uint)words.Length;
  }
  public void Reset(){Accepted=Rejected=RasterWrites=PrefixWords=0;
   gpu=new NemaRingConsumer(Start,Extent,(a,n)=>{Bounds(a,n);return machine.SystemBus.ReadBytes(a,n);},
   (a,data)=>{Bounds(a,data.Length);RasterWrites++;machine.SystemBus.WriteBytes(data,a);},false,false,true);}
  public uint ReadDoubleWord(long o){switch(o){case 0:return PrefixWords;case 4:return Accepted;case 8:return Rejected;case 12:return Completed;case 16:return Pending?1u:0u;default:throw new InvalidOperationException("fixture read");}}
  public void WriteDoubleWord(long o,uint v){
   if(o==4){try{gpu.Submit(v);Accepted++;}catch(InvalidOperationException){Rejected++;}return;}
   if(o==16&&v==1){gpu.AcknowledgeInterrupt();return;}
   throw new InvalidOperationException("fixture write");
  }
 }
}
