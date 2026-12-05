'use strict';
const {test}=require('node:test'),a=require('node:assert/strict');
const {HostLink}=require('./host-link.cjs'),{encode,parseAcks}=require('./protocol.cjs'),{Encoder}=require('./compression.cjs');
const clear=v=>Uint8Array.of(26,1,0,3,0,9,0,v),present=Uint8Array.of(28);
function ready(l,side){l.connect(side);l.discover(side);l.subscribe(side)}
test('host link gates writes and preserves actual stream and logical lens ACK identity',()=>{
 const l=new HostLink(4,2);a.throws(()=>l.discover(1));a.throws(()=>l.write(1,encode(present)));
 ready(l,1);ready(l,2);
 const r=l.write(1,encode(clear(7),3,255,23));a.deepEqual(r.acks.flatMap(parseAcks).map(x=>[x.stream,x.message,x.lens,x.nack]),[[255,0,1,false],[255,0,2,false]]);
 a.deepEqual([...l.session.lens(1).screen.displayed],Array(8).fill(0));
 l.write(1,encode(present,3,0));for(const s of [1,2])a.deepEqual([...l.session.lens(s).screen.displayed],Array(8).fill(7));
 l.write(2,encode(clear(3),2,4));l.write(2,encode(present,2,5));a.deepEqual([...l.session.lens(1).screen.displayed],Array(8).fill(7));a.deepEqual([...l.session.lens(2).screen.displayed],Array(8).fill(3));
});
test('persistent compressed ingress, malformed packet, disconnect and explicit resubscribe',async()=>{
 const l=new HostLink(4,2),e=new Encoder();ready(l,1);ready(l,2);
 try{
  const p=await e.encode(clear(5),3,11,23);l.write(1,p);l.write(1,await e.encode(present,3,12,23));
  a.equal(l.session.lens(2).screen.displayed[0],5);
  const broken=(await e.encode(clear(2),3,13,23)).map(x=>x.slice());broken[0][9]^=1;a.throws(()=>l.write(1,broken));
  a.throws(()=>l.write(1,[Uint8Array.of(0)]),/invalid|incomplete|missing|bad/);
  l.disconnect(1);a.throws(()=>l.write(1,encode(present)));ready(l,1);a.equal(l.session.lens(1).screen.displayed[0],0);a.equal(l.session.lens(2).screen.displayed[0],5);
  e.close();l.write(1,await e.encode(clear(9),3,20,23));l.write(1,await e.encode(present,3,21,23));a.equal(l.session.lens(1).screen.displayed[0],9);
 }finally{e.close()}
});
test('control fixture is explicit and unsupported draw commands NACK rather than falsely succeeding',()=>{
 const l=new HostLink(4,2);ready(l,1);ready(l,2);
 a.deepEqual(l.write(1,encode(Uint8Array.of(7,127),3,8)),{fixture:'077f'});
 const n=l.write(1,encode(Uint8Array.of(99),3,9));a.ok(n.acks.flatMap(parseAcks).every(x=>x.nack));a.equal(l.stats.nacks,2);
 a.throws(()=>l.command('CONNECT 3'));a.throws(()=>l.command('WRITE 1 zzzz'));a.throws(()=>l.command('constructor 1'));
});
test('line protocol uses real child process and independent present state',()=>{
 const {spawnSync}=require('node:child_process'),path=require('node:path');
 const packet=b=>encode(b,3,8).map(x=>Buffer.from(x).toString('hex')).join(',');
 const input=['CONNECT 1','DISCOVER 1','SUBSCRIBE 1','CONNECT 2','DISCOVER 2','SUBSCRIBE 2','WRITE 1 '+packet(clear(4)),'WRITE 1 '+packet(present),'SNAP 1','STATS'].join('\n')+'\n';
 const r=spawnSync(process.execPath,[path.join(__dirname,'host-link.cjs')],{input,encoding:'utf8',timeout:5000});
 a.equal(r.status,0,r.stderr);const lines=r.stdout.trim().split('\n');a.equal(lines.length,10);a.match(lines[6],/^ACK /);a.match(lines[8],/^PIXELS 04{1}/);a.equal(lines[8].length,7+64*32*2);a.equal(JSON.parse(lines[9].slice(3)).presents,1);
});
