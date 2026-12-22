import * as T from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {Reflector} from 'three/addons/objects/Reflector.js';
import * as OT from 'three/addons/libs/opentype.module.js';
const W=1080,H=1920,CY=0x46e1eb,OR=0xf59a32,GOLD=0xffb83d;
const TL=await (await fetch('timeline.json')).json();           // [{id,start,end,voice}]
await Promise.all(['Hin','Hin6','Blk'].map(f=>document.fonts.load(`60px ${f}`,'कA')));
// ---------- helpers ----------
const cl=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),P=(t,a,d)=>cl((t-a)/d);
const eo=x=>1-(1-x)**3,eio=x=>x<.5?4*x*x*x:1-(-2*x+2)**3/2,ei=x=>x*x*x;
const back=x=>x<=0?0:x>=1?1:1+2.4*(x-1)**3+1.4*(x-1)**2;
const lerp=(a,b,k)=>a+(b-a)*k;
const drop=(t,a,h,d=.42)=>{const x=(t-a)/d;if(x<0)return h;if(x<1)return h*(1-x*x);const y=(t-a-d);return y<.24?.18*Math.sin(Math.PI*y/.24):y<.36?.04*Math.sin(Math.PI*(y-.24)/.12):0};
const r=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});r.setSize(W,H);
r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap;r.toneMapping=T.NeutralToneMapping;r.toneMappingExposure=1.0;r.setClearColor(0,0);
const S=new T.Scene(),cam=new T.PerspectiveCamera(30,W/H,.1,120);
// studio env: softboxes
{const e=new T.Scene();e.background=new T.Color(0xc9ced6);
 const box=(c,i,w,h,x,y,z)=>{const m=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({color:new T.Color(c).multiplyScalar(i),side:2}));m.position.set(x,y,z);m.lookAt(0,0,0);e.add(m)};
 box(0xffffff,5,8,5,0,9,3);box(0xffffff,3,3,9,-9,3,4);box(0xfff2e2,2.4,3,9,9,2,2);box(0x26344f,1,3,12,5,1,9);box(0x26344f,1,2.4,12,-4.5,1,10);box(0x8d97a8,1,30,30,0,-9,0);
 S.environment=new T.PMREMGenerator(r).fromScene(e,.02).texture;S.environmentIntensity=.62}
const canv=(w,h,f)=>{const c=document.createElement('canvas');c.width=w;c.height=h;f(c.getContext('2d'),w,h);const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;return t};
const key=new T.SpotLight(0xfffaf2,430,60,.42,.7,1.7);key.position.set(6,13,11);key.castShadow=true;key.shadow.mapSize.set(2048,2048);key.shadow.bias=-.0004;key.shadow.normalBias=.03;key.shadow.radius=7;key.shadow.camera.near=6;key.shadow.camera.far=32;S.add(key,key.target);
const rimL=new T.SpotLight(0xffffff,150,50,.7,.8,1.7);rimL.position.set(-9,7,-7);S.add(rimL,rimL.target);
const rimR=new T.SpotLight(0xffe3c4,120,50,.7,.8,1.7);rimR.position.set(9,5,-7);S.add(rimR,rimR.target);
// floor
const floor=new T.Mesh(new T.PlaneGeometry(60,60),new T.ShadowMaterial({color:0x1a2540,opacity:.1}));floor.rotation.x=-Math.PI/2;floor.receiveShadow=true;S.add(floor);
const blob=new T.Mesh(new T.PlaneGeometry(1,1),new T.MeshBasicMaterial({map:canv(256,256,g=>{const q=g.createRadialGradient(128,128,8,128,128,126);q.addColorStop(0,'rgba(24,34,60,.42)');q.addColorStop(.5,'rgba(24,34,60,.17)');q.addColorStop(1,'rgba(24,34,60,0)');g.fillStyle=q;g.fillRect(0,0,256,256)}),transparent:true,depthWrite:false,toneMapped:false}));blob.rotation.x=-Math.PI/2;blob.position.y=-.01;S.add(blob);
// materials
const pm=(o)=>new T.MeshPhysicalMaterial(o);
const cc={clearcoat:.8,clearcoatRoughness:.15};
const mGold=pm({color:0xffb21f,metalness:.4,roughness:.26,emissive:0x5a3000,emissiveIntensity:.35,...cc}),mNv=pm({color:0x13233f,metalness:.1,roughness:.35,...cc}),mRd=pm({color:0xee4218,metalness:.05,roughness:.35,...cc}),mBl=pm({color:0x1f4fd6,metalness:.05,roughness:.35,...cc}),mW=pm({color:0xf4f5f7,roughness:.35,...cc}),mSteel=pm({color:0xaeb8c4,metalness:.9,roughness:.25}),mUN=pm({color:0x3f8ede,roughness:.4,...cc});
const M=(g,m,x=0,y=0,z=0)=>{const o=new T.Mesh(g,m);o.position.set(x,y,z);o.castShadow=o.receiveShadow=true;return o};
const RB=(w,h,d,rr=.08)=>new RoundedBoxGeometry(w,h,d,4,rr);
const IM=u=>new Promise(k=>{const i=new Image();i.onload=()=>k(i);i.src=u});
const FL={};for(const c of ['in','us','ca','eu'])FL[c]=await IM(`assets/${c}.png`);
// 3D text
const font=(OT.default||OT).parse(await (await fetch('assets/InterDisplay-Black.otf')).arrayBuffer());
function txt(s,size,depth,mat,mat2){const p=font.getPath(s,0,0,size,{letterSpacing:-.01});const sp=new T.ShapePath();
 for(const c of p.commands){if(c.type=='M')sp.moveTo(c.x,-c.y);else if(c.type=='L')sp.lineTo(c.x,-c.y);else if(c.type=='C')sp.bezierCurveTo(c.x1,-c.y1,c.x2,-c.y2,c.x,-c.y);else if(c.type=='Q')sp.quadraticCurveTo(c.x1,-c.y1,c.x,-c.y)}
 // orientation-robust hole detection
 const subs=sp.subPaths.filter(q=>q.curves.length).map(q=>({q,pts:q.getPoints(6)}));const inside=(pt,poly)=>{let k=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){const a=poly[i],b=poly[j];if((a.y>pt.y)!=(b.y>pt.y)&&pt.x<(b.x-a.x)*(pt.y-a.y)/(b.y-a.y)+a.x)k=!k}return k};
 const sh=[];for(const a of subs)a.n=subs.filter(b=>b!==a&&inside(a.pts[0],b.pts)).length;
 for(const a of subs)if(a.n%2==0){const s2=new T.Shape();s2.curves=a.q.curves;for(const b of subs)if(b.n==a.n+1&&inside(b.pts[0],a.pts)){const h=new T.Path();h.curves=b.q.curves;s2.holes.push(h)}sh.push(s2)}
 const g=new T.ExtrudeGeometry(sh,{depth,bevelEnabled:true,bevelThickness:size*.035,bevelSize:size*.022,bevelSegments:3,curveSegments:8});g.computeBoundingBox();const b=g.boundingBox;g.translate(-(b.max.x+b.min.x)/2,-b.min.y,-depth/2);
 const o=M(g,mat2?[mat,mat2]:mat);o.userData.w=b.max.x-b.min.x;o.userData.h=b.max.y-b.min.y;return o}
const starShape=(R,q)=>{const s=new T.Shape();for(let i=0;i<10;i++){const a=Math.PI/2+i*Math.PI/5,k=i%2?R*.4:R;s[i?'lineTo':'moveTo'](Math.cos(a)*k,Math.sin(a)*k)}s.closePath();return new T.ExtrudeGeometry(s,{depth:q,bevelEnabled:true,bevelSize:.02,bevelThickness:.03,bevelSegments:2})};
const set=(px,py,pz,lx,ly,lz,f=30)=>{cam.fov=f;cam.position.set(px,py,pz);cam.lookAt(lx,ly,lz);cam.updateProjectionMatrix()};
const fit=(a,b,an,el=1.6,z0=0,x=0,s=0,k=1)=>{const vh=(b-a)/.385*k,d=vh*1.866,ly=(a+b)/2-vh*.036+s;set(x+Math.sin(an)*d,ly+el,Math.cos(an)*d+z0,x,ly,0)};
const shake=(t,hits)=>{let s=0;for(const h of hits){const x=t-h;if(x>0&&x<.4)s+=Math.exp(-x*11)*Math.sin(x*75)*.13}return s};
