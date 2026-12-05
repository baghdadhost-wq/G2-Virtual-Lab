// External GPL reference is fetched into CI temp storage, never bundled.
// Compare independent implementation against pinned upstream synthetic vectors.
const {test}=require('node:test'),a=require('node:assert/strict'),path=require('node:path'),{SceneScreen}=require('./scene.cjs'),{unpack}=require('./scene-replay.cjs');
const E=require(path.resolve(process.env.FACECLAW_REFERENCE));
const b=(...x)=>Uint8Array.from(x),w=n=>[n&255,n>>8],seq=(...c)=>[...w(c.length),...c.flatMap(x=>[...w(x.length),...x])],draw=(...c)=>b(26,...seq(...c)),list=(...c)=>b(2,...seq(...c)),upload=(id,d)=>b(21,1,0,...w(id),...w(d.length),0,0,0,0,...w(d.length),...d);
for(const right of [false,true])test('reference pixel comparison '+(right?'right':'left'),()=>{
 const s=new SceneScreen(16,8,undefined,right),l=new E.Lens(right);l.resize(16,8);
 const img=b(0,2,1,0x9f);s.builtin=()=>({image:{w:2,h:1,pixels:b(9,15)},x:1,y:0,advance:3});l.builtin=()=>({image:img,x:1,y:0,advance:3});
 const commands=[draw([9,0,2],[3,0,0,0,0,0,15,1,65]),b(28),upload(1,img),upload(2,list([4,2,2,1,0,255,3,1,10,50,1,15])),b(27,2,0),b(28)];
 for(const c of commands){s.apply(c);l.apply(c,100);a.deepEqual(s.staged,unpack(l.screen,16,8));if(c[0]===28)for(const t of [0,5,10,20])a.deepEqual(s.renderAt(t),unpack(l.display(100+t).pixels,16,8),'pixel mismatch t='+t)}
});
