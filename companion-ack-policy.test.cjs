'use strict';
const {test}=require('node:test'),a=require('node:assert/strict'),{deadline,admitsSmall,newAttempt,applyAck}=require('./companion-ack-policy.cjs');
const cs=0x1234,ack=(lens,overrides={})=>({stream:71,message:0,lens,size:1,checksum:cs,nack:false,...overrides});
test('companion deadline extends on actual write or ACK progress',()=>{
 a.deepEqual([[1000,1000,0],[1000,1000,2500],[1000,6200,2500],[1000,1000,900]].map(x=>deadline(...x)),[4000,5500,6700,4000]);
 a.throws(()=>deadline(-1,0,0));
});
test('small private message admission extends only the private window',()=>{
 const privateMsg={sid:240,size:512},stock={sid:1,size:1};
 const full=Array.from({length:3},()=>privateMsg);
 a.equal(admitsSmall(full,privateMsg),true);
 a.equal(admitsSmall(Array(7).fill(privateMsg),privateMsg),true);
 a.equal(admitsSmall(Array(8).fill(privateMsg),privateMsg),false);
 a.equal(admitsSmall(full,{sid:240,size:513}),false);
 a.equal(admitsSmall([stock,...full],privateMsg),false);
 a.equal(admitsSmall(full,stock),false);
});
test('logical lens ACK masks, message id zero, CRC and NACK semantics',()=>{
 let s=newAttempt(3,71,1,cs);
 const step=(input,expected)=>{const r=applyAck(s,input);s=r.state;a.deepEqual([r.accepted,s.mask,s.retry,r.complete],expected)};
 step(ack(1,{stream:70}),[false,0,false,false]);
 step(ack(1,{message:1}),[false,0,false,false]);
 step(ack(1,{size:2}),[false,0,false,false]);
 step(ack(1,{checksum:0}),[false,0,false,false]);
 step(ack(2),[false,2,false,false]);
 step(ack(2),[false,2,false,false]);
 step(ack(1),[true,3,false,true]);
 step(ack(1,{nack:true,size:0,checksum:0}),[false,3,true,true]);
 step(ack(2),[false,3,true,true]);
 const single=applyAck(newAttempt(2,71,1,cs),ack(2));a.equal(single.accepted,true);
});
