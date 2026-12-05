'use strict';
const {test}=require('node:test'),a=require('node:assert/strict'),{AckWindow}=require('./ack-window.cjs'),{makeAck,crc}=require('./protocol.cjs');
const body=Uint8Array.of(28);
function ack(t,side,nack=false){return makeAck({...t,lens:side,nack})}
function batch(primary,older,side){
 const base=ack(primary,side),p=new Uint8Array(19+older.length*7);p.set(base.subarray(0,17));p[3]=p.length-8;
 const put=(i,n)=>{p[i]=n&255;p[i+1]=n>>>8};
 older.forEach((t,i)=>{let j=17+i*7;p[j]=t.stream;put(j+1,t.message);put(j+3,t.size);put(j+5,t.checksum)});
 put(p.length-2,crc(p.subarray(8,p.length-2)));return p;
}
const receive=(w,t,side,nack=false)=>w.receive(ack(t,side,nack),{side,epoch:t.epochs[side]});
test('four outstanding records and batched ACK recover prior successes independently per lens',()=>{
 const w=new AckWindow(),ts=Array.from({length:4},()=>w.submit(body));
 a.throws(()=>w.submit(body),/window full/);
 a.equal(w.receive(batch(ts[3],ts.slice(0,3),2),{side:2,epoch:1}),4);
 a.equal(w.status().lenses[2].pending,0);a.equal(w.status().lenses[1].pending,4);
 a.equal(w.receive(batch(ts[3],ts.slice(0,3),1),{side:1,epoch:1}),4);
 a.equal(w.status().active.length,0);a.equal(w.status().history.length,4);
});
test('wrong lens, CRC and identity cannot acknowledge another transaction',()=>{
 const w=new AckWindow(),t=w.submit(body);let p=ack(t,1);p[18]^=1;
 a.equal(w.receive(p,{side:1,epoch:1}),0);a.equal(w.receive(ack(t,2),{side:1,epoch:1}),0);
 a.equal(w.receive(makeAck({...t,size:t.size+1,lens:1}),{side:1,epoch:1}),0);
 a.equal(receive(w,t,1),1);a.equal(receive(w,t,1),0);a.equal(w.status().lenses[2].pending,1);
});
test('NACK invalidates that lane without falsely failing or acknowledging the other',()=>{
 const w=new AckWindow(),x=w.submit(body),y=w.submit(body);a.equal(receive(w,x,1,true),1);
 a.equal(w.status().lenses[1].ready,false);a.equal(w.status().active[1].result[1],'unknown');
 a.throws(()=>w.submit(body,1),/rebuild/);a.equal(receive(w,x,2),1);a.equal(receive(w,y,2),1);
 a.deepEqual(w.status().history.map(t=>t.result),[{1:'nack',2:'ack'},{1:'unknown',2:'ack'}]);
});
test('timeout poisons outstanding lane, and stale epochs cannot ACK rebuilt lane',()=>{
 const w=new AckWindow({timeout:20}),x=w.submit(body,1);w.advance(10);const y=w.submit(body,1);w.advance(20);
 a.deepEqual(w.status().history.map(t=>t.result[1]),['unknown','unknown']);
 w.disconnect(1);w.rebuild(1);const z=w.submit(body,1);
 a.equal(w.receive(ack(z,1),{side:1,epoch:x.epochs[1]}),0);a.equal(receive(w,z,1),1);a.equal(receive(w,y,1),0);
});
test('paired submit is atomic under a full lane and leaves independent lane available',()=>{
 const w=new AckWindow({limit:1}),x=w.submit(body,1);a.throws(()=>w.submit(body,3),/window full/);
 a.equal(w.status().lenses[2].pending,0);const y=w.submit(body,2);a.equal(y.id,x.id+1);a.equal(receive(w,y,2),1);
});
test('wire identity wrap requires explicit virtual rebuild, history is bounded',()=>{
 const w=new AckWindow();for(let i=0;i<70;i++){const t=w.submit(body,1);receive(w,t,1)}
 a.equal(w.status().history.length,64);w.serial=65536;a.throws(()=>w.submit(body,1),/identity reuse/);
 w.rebuild(1);const t=w.submit(body,1);a.equal(t.message,1);a.equal(receive(w,t,1),1);
});
