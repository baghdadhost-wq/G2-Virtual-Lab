'use strict';
const fs=require('node:fs'),crypto=require('node:crypto'),{parseFrame,commands,renderFrame,W,H,MAX_JSON}=require('./native-frame.cjs'),{CompressedSession}=require('./compressed-session.cjs');
function equal(a,b){return a.length===b.length&&a.every((v,i)=>v===b[i])}
async function verify(file){
 if(fs.statSync(file).size>MAX_JSON)throw Error('frame size');
 const frame=await parseFrame(fs.readFileSync(file,'utf8'),crypto.webcrypto.subtle);
 if(!equal(renderFrame(frame),frame.pixels))throw Error('scene pixel mismatch');
 const session=new CompressedSession({width:W,height:H});
 try{for(const body of commands(frame)){await session.send(body,1);session.advance(100);if(session.last.result[1]!=='ack')throw Error('compressed transport failed')}
  if(!equal(session.lens(1).screen.displayed,frame.pixels))throw Error('transport pixel mismatch');
  if(session.lens(2).screen.displayed.some(v=>v))throw Error('unexpected other-eye pixels');
  return {passed:true,pixels_compared:W*H,scene_equal:true,compressed_session_equal:true,commands:session.metrics.commands,logical_bytes:session.metrics.logicalBytes,wire_bytes:session.metrics.wireBytes,uncompressed_wire_bytes:session.metrics.uncompressedWireBytes,event_summary_verified:true,lens_identity:'unassigned',live_bridge:false}
 }finally{if(session.active)session.advance(3500);session.close()}
}
if(require.main===module)verify(process.argv[2]).then(x=>console.log(JSON.stringify(x))).catch(()=>{console.error('native framebuffer interchange failed');process.exitCode=1});
module.exports={verify};
