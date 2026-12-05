'use strict';
const {test}=require('node:test'),a=require('node:assert/strict'),path=require('node:path'),{Session}=require('./session.cjs'),{cases,schema}=require('./fixtures/arabic-order.json');
const word=n=>[n&255,n>>8],b=(...v)=>Uint8Array.from(v);
const signature=cp=>[(cp>>12)&15,(cp>>8)&15,(cp>>4)&15,cp&15];
function render(text,side){
 const s=new Session({width:96,height:4});
 // Synthetic glyph signatures encode each BMP codepoint into four pixels; not an Arabic font.
 for(const lens of [1,2])s.lens(lens).screen.builtin=cp=>({image:{w:4,h:1,pixels:b(...signature(cp))},x:0,y:0,advance:4});
 const bytes=Buffer.from(text,'utf8'),call=[3,0,0,0,0,0,15,bytes.length,...bytes];
 for(const command of [b(26,1,0,...word(call.length),...call),b(28)]){s.send(command,side);s.advance(30);a.equal(s.last.result[side],'ack')}
 a.ok(s.lens(side===1?2:1).screen.displayed.every(v=>v===0));
 return [...s.lens(side).screen.displayed.slice(0,[...text].length*4)];
}
test('Arabic fixture schema and synthetic UTF-8 draw order through both lenses',()=>{
 a.equal(schema,'g2-lab-rtl-contract/1');
 for(const c of cases){const expected=[...c.visual].flatMap(x=>signature(x.codePointAt(0)));for(const side of [1,2])a.deepEqual(render(c.visual,side),expected,c.id)}
});
test('compiled Faceclaw RTL output matches independent contract and pixels',{skip:!process.env.FACECLAW_RTL_MODULE},()=>{
 const rtl=require(path.resolve(process.env.FACECLAW_RTL_MODULE));
 for(const c of cases){const actual=rtl.toVisualOrder(c.shape?rtl.shapeArabic(c.input):c.input);a.equal(actual,c.visual,c.id);const expected=[...c.visual].flatMap(x=>signature(x.codePointAt(0)));for(const side of [1,2])a.deepEqual(render(actual,side),expected,c.id)}
});

test('compiled Faceclaw wrap respects combining clusters',{skip:!process.env.FACECLAW_WRAP_MODULE},()=>{
 const {wrapText}=require(path.resolve(process.env.FACECLAW_WRAP_MODULE));
 const contract=require('./fixtures/arabic-wrap.json');a.equal(contract.schema,'g2-lab-wrap-contract/1');
 for(const c of contract.cases){const width=cp=>/\p{M}/u.test(String.fromCodePoint(cp))?c.advance:1;
  const font={measureText:t=>Array.from(t).reduce((n,x)=>n+width(x.codePointAt(0)),0),getGlyph:cp=>({dwidthX:width(cp)})};
  a.deepEqual(wrapText(font,c.text,c.width),c.lines,c.id);
  for(const line of c.lines)a.ok(!/^\p{M}/u.test(line),'detached mark '+c.id);
 }
});
