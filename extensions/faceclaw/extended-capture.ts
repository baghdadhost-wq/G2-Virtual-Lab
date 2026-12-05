// SPDX-License-Identifier: GPL-3.0-only
// Independent companion screenshot helper. No hardware readback or native code execution.
export type ExportCrop = {x:number; y:number; width:number; height:number};
export function cropForPng(pixels:Uint8Array,width:number,height:number,crop:ExportCrop):Uint8Array {
  const validSize=(n:number)=>Number.isSafeInteger(n)&&n>0&&n<=2048;
  if(!validSize(width)||!validSize(height)||pixels.length!==width*height||
     !validSize(crop.width)||!validSize(crop.height)||
     !Number.isSafeInteger(crop.x)||!Number.isSafeInteger(crop.y)||
     Math.abs(crop.x)>4096||Math.abs(crop.y)>4096||
     crop.width*crop.height>1048576) throw new Error("Invalid screenshot geometry");
  const out=new Uint8Array(crop.width*crop.height);
  const l=Math.max(0,crop.x),r=Math.min(width,crop.x+crop.width);
  if(r<=l)return out;
  for(let y=Math.max(0,crop.y);y<Math.min(height,crop.y+crop.height);y++){
    out.set(pixels.subarray(y*width+l,y*width+r),(y-crop.y)*crop.width+l-crop.x);
  }
  return out;
}
export function captureCompanionPng(allowed:boolean, save:()=>string):string {
  if(!allowed)return "";
  return save();
}
