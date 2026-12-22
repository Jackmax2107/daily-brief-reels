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
const r=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});r.setSize(W,H);
r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap;r.toneMapping=T.ACESFilmicToneMapping;r.toneMappingExposure=1.05;
const S=new T.Scene(),cam=new T.PerspectiveCamera(30,W/H,.1,120);
// studio env: softboxes
{const e=new T.Scene();e.background=new T.Color(0x05080e);
 const box=(c,i,w,h,x,y,z)=>{const m=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({color:new T.Color(c).multiplyScalar(i),side:2}));m.position.set(x,y,z);m.lookAt(0,0,0);e.add(m)};
 box(0xffffff,9,7,3,0,8,3);box(0x9fdcff,7,2,8,-8,2,3);box(0xffd9a8,6,2,8,8,2,2);box(0x3a8cff,4,10,2,0,3,-9);box(0xffffff,5,1,6,-4,3,8);box(0x203850,1.4,20,20,0,-9,0);
 S.environment=new T.PMREMGenerator(r).fromScene(e,.02).texture;S.environmentIntensity=.75}
const canv=(w,h,f)=>{const c=document.createElement('canvas');c.width=w;c.height=h;f(c.getContext('2d'),w,h);const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;t.anisotropy=8;return t};
S.background=canv(540,960,(g,w,h)=>{g.fillStyle='#03060d';g.fillRect(0,0,w,h);let q=g.createRadialGradient(w/2,h*.4,10,w/2,h*.4,h*.52);q.addColorStop(0,'#21507e');q.addColorStop(.35,'#122f50');q.addColorStop(.7,'#081527');q.addColorStop(1,'#03060d');g.fillStyle=q;g.fillRect(0,0,w,h);
 const im=g.getImageData(0,0,w,h);for(let i=0;i<im.data.length;i+=4){const n=(Math.random()-.5)*3;for(let k=0;k<3;k++)im.data[i+k]+=n}g.putImageData(im,0,0)});
const key=new T.SpotLight(0xfff1dd,560,60,.42,.7,1.7);key.position.set(6,13,11);key.castShadow=true;key.shadow.mapSize.set(2048,2048);key.shadow.bias=-.0004;key.shadow.normalBias=.03;key.shadow.radius=7;key.shadow.camera.near=6;key.shadow.camera.far=32;S.add(key,key.target);
const rimL=new T.SpotLight(0x39c8ff,600,50,.7,.8,1.7);rimL.position.set(-9,7,-7);S.add(rimL,rimL.target);
const rimR=new T.SpotLight(0xff9a3c,260,50,.7,.8,1.7);rimR.position.set(9,5,-7);S.add(rimR,rimR.target);
// floor
const fa=canv(512,512,(g)=>{const q=g.createRadialGradient(256,256,20,256,256,256);q.addColorStop(0,'#fff');q.addColorStop(.45,'#999');q.addColorStop(1,'#000');g.fillStyle=q;g.fillRect(0,0,512,512)});
const floor=new T.Mesh(new T.CircleGeometry(17,64),new T.MeshStandardMaterial({color:0x0c1c30,roughness:.42,metalness:.2,alphaMap:fa,transparent:true}));floor.rotation.x=-Math.PI/2;floor.receiveShadow=true;S.add(floor);
const refl=new Reflector(new T.CircleGeometry(17,64),{textureWidth:540,textureHeight:960,clipBias:.001,multisample:0,shader:{name:'R',uniforms:{color:{value:null},tDiffuse:{value:null},textureMatrix:{value:null}},
 vertexShader:`uniform mat4 textureMatrix;varying vec4 u;varying vec2 v;void main(){v=uv;u=textureMatrix*vec4(position,1.);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
 fragmentShader:`uniform sampler2D tDiffuse;varying vec4 u;varying vec2 v;void main(){vec2 p=u.xy/u.w;vec3 c=vec3(0.);float n=0.;for(int i=-2;i<=2;i++)for(int j=-2;j<=2;j++){float w=1.-.12*float(i*i+j*j)*.5;c+=w*texture2D(tDiffuse,p+vec2(float(i)*.0032,float(j)*.0026)).rgb;n+=w;}c/=n;float f=smoothstep(.5,.08,length(v-.5));vec3 b=vec3(.012,.03,.06);gl_FragColor=vec4(max(c-b,0.)*.34*f,1.);
 #include <tonemapping_fragment>
 #include <colorspace_fragment>
 }`}});
refl.material.transparent=true;refl.material.blending=T.AdditiveBlending;refl.material.depthWrite=false;refl.rotation.x=-Math.PI/2;refl.position.y=.004;refl.renderOrder=2;S.add(refl);
// dust
const dustN=70,dp=new Float32Array(dustN*3);let sd=7;const rnd=()=>(sd=(sd*16807)%2147483647)/2147483647;for(let i=0;i<dustN;i++){dp[i*3]=(rnd()-.5)*14;dp[i*3+1]=rnd()*9;dp[i*3+2]=(rnd()-.5)*10}
const dg=new T.BufferGeometry();dg.setAttribute('position',new T.BufferAttribute(dp,3));
const dust=new T.Points(dg,new T.PointsMaterial({size:.06,map:canv(32,32,g=>{const q=g.createRadialGradient(16,16,0,16,16,16);q.addColorStop(0,'#fff');q.addColorStop(1,'rgba(255,255,255,0)');g.fillStyle=q;g.fillRect(0,0,32,32)}),transparent:true,opacity:.45,color:0x9fe0ff,depthWrite:false,blending:T.AdditiveBlending}));S.add(dust);
// materials
const pm=(o)=>new T.MeshPhysicalMaterial(o);
const mGold=pm({color:0xffa91f,metalness:.62,roughness:.24,clearcoat:.6,envMapIntensity:1.5,emissive:0x7a3c00,emissiveIntensity:.35}),mCy=pm({color:0x18b9cc,metalness:.25,roughness:.25,clearcoat:1}),mOr=pm({color:0xf5861f,metalness:.25,roughness:.25,clearcoat:1}),mW=pm({color:0xdfe5ec,metalness:.05,roughness:.25,clearcoat:1}),mSteel=pm({color:0xc9d3dc,metalness:1,roughness:.22}),mDark=pm({color:0x121c2a,metalness:.6,roughness:.35,clearcoat:.6}),mPed=pm({color:0x15263c,metalness:.4,roughness:.3,clearcoat:.8});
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
// container
function container(code,name,base,ink){const L=4.3,Hh=1.8,D=1.75,G=new T.Group();
 const tex=canv(1720,720,(g,w,h)=>{g.fillStyle=base;g.fillRect(0,0,w,h);
  g.shadowColor='rgba(0,0,0,.25)';g.shadowBlur=12;g.drawImage(FL[code],110,150,500,375);g.shadowBlur=0;g.strokeStyle='rgba(255,255,255,.9)';g.lineWidth=8;g.strokeRect(110,150,500,375);
  g.fillStyle=ink;let z=300;g.font=`${z}px Blk`;while(g.measureText(name).width>920){z-=6;g.font=`${z}px Blk`}g.textBaseline='middle';g.fillText(name,690,330);g.font='46px Blk';g.globalAlpha=.8;g.fillText('DB 2026 12   45G1',694,330+z*.62+24);g.globalAlpha=1;
  for(let i=0;i<260;i++){g.fillStyle=`rgba(0,0,0,${Math.random()*.05})`;g.fillRect(Math.random()*w,Math.random()*h,Math.random()*50,2+Math.random()*4)}});
 const wave=x=>{const u=((x/.215)%1+1)%1;return u<.3?0:u<.5?(u-.3)/.2:u<.8?1:(1-u)/.2};
 const side=(w,h,mat)=>{let g=new T.PlaneGeometry(w,h,Math.round(w/.0215),1);const p=g.attributes.position;for(let i=0;i<p.count;i++)p.setZ(i,-.055*wave(p.getX(i)+w/2));g=g.toNonIndexed();g.computeVertexNormals();return M(g,mat)};
 const mt=new T.MeshStandardMaterial({map:tex,metalness:.25,roughness:.42}),mp=new T.MeshStandardMaterial({color:base,metalness:.3,roughness:.42}),fr=new T.MeshStandardMaterial({color:new T.Color(base).multiplyScalar(.62),metalness:.4,roughness:.4});
 const f=side(L-.2,Hh-.2,mt);f.position.z=D/2-.02;const bk=side(L-.2,Hh-.2,mt);bk.position.z=-D/2+.02;bk.rotation.y=Math.PI;
 const e1=side(D-.2,Hh-.2,mp);e1.position.x=L/2-.02;e1.rotation.y=Math.PI/2;const e2=side(D-.2,Hh-.2,mp);e2.position.x=-L/2+.02;e2.rotation.y=-Math.PI/2;
 const top=side(L-.2,D-.2,mp);top.position.y=Hh/2-.03;top.rotation.x=-Math.PI/2;G.add(f,bk,e1,e2,top,M(new T.BoxGeometry(L-.25,.06,D-.25),fr,0,-Hh/2+.06,0));
 for(const y of [-1,1])for(const z of [-1,1])G.add(M(new T.BoxGeometry(L,.12,.12),fr,0,y*(Hh/2-.06),z*(D/2-.06)));
 for(const y of [-1,1])for(const x of [-1,1])G.add(M(new T.BoxGeometry(.12,.12,D),fr,x*(L/2-.06),y*(Hh/2-.06),0));
 for(const x of [-1,1])for(const z of [-1,1]){G.add(M(new T.BoxGeometry(.13,Hh,.13),fr,x*(L/2-.065),0,z*(D/2-.065)));for(const y of [-1,1])G.add(M(RB(.22,.18,.2,.03),mSteel,x*(L/2-.1),y*(Hh/2-.08),z*(D/2-.09)))}
 for(const z of [-.45,-.15,.15,.45])G.add(M(new T.CylinderGeometry(.025,.025,Hh-.2,10),mSteel,L/2+.03,0,z));
 G.userData.h=Hh;const o=new T.Group();G.position.y=Hh/2;o.add(G);return o}
const CON={ca:()=>container('ca','CANADA','#c4202b','#ffffff'),us:()=>container('us','USA','#c9d1da','#16306b'),eu:()=>container('eu','EU','#1b4bb5','#ffd24a')};
const earthT=await new T.TextureLoader().loadAsync('assets/earth4k.jpg');earthT.colorSpace=T.SRGBColorSpace;earthT.anisotropy=8;
const mEarth=pm({map:earthT,roughness:.45,clearcoat:.7,clearcoatRoughness:.2,envMapIntensity:.8});
const halo=(R,c)=>{const m=new T.Mesh(new T.SphereGeometry(R,48,32),new T.ShaderMaterial({transparent:true,side:T.BackSide,depthWrite:false,blending:T.AdditiveBlending,uniforms:{c:{value:new T.Color(c)}},vertexShader:'varying vec3 n,p;void main(){n=normalize(normalMatrix*normal);vec4 q=modelViewMatrix*vec4(position,1.);p=normalize(q.xyz);gl_Position=projectionMatrix*q;}',fragmentShader:'uniform vec3 c;varying vec3 n,p;void main(){float f=pow(clamp(dot(n,p),0.,1.)*1.6,3.5);gl_FragColor=vec4(c*f*.75,1.);}'}));return m};
const starShape=(R,q)=>{const s=new T.Shape();for(let i=0;i<10;i++){const a=Math.PI/2+i*Math.PI/5,k=i%2?R*.4:R;s[i?'lineTo':'moveTo'](Math.cos(a)*k,Math.sin(a)*k)}s.closePath();return new T.ExtrudeGeometry(s,{depth:q,bevelEnabled:true,bevelSize:.02,bevelThickness:.03,bevelSegments:2})};
const set=(px,py,pz,lx,ly,lz,f=30)=>{cam.fov=f;cam.position.set(px,py,pz);cam.lookAt(lx,ly,lz);cam.updateProjectionMatrix()};
const fit=(a,b,an,el=1.6,z0=0,x=0,s=0,k=1)=>{const vh=(b-a)/.47*k,d=vh*1.866,ly=(a+b)/2-vh*.027+s;set(x+Math.sin(an)*d,ly+el,Math.cos(an)*d+z0,x,ly,0)};
const shake=(t,hits)=>{let s=0;for(const h of hits){const x=t-h;if(x>0&&x<.4)s+=Math.exp(-x*11)*Math.sin(x*75)*.13}return s};
// ---------- scenes ----------
const sc={};
sc.hook=(()=>{const g=new T.Group(),c=[CON.ca(),CON.us(),CON.eu()];g.add(...c);const a=txt('25%',1.2,.4,mCy),b=txt('50%',1.2,.4,mOr);a.position.set(-1.5,-3,2.6);b.position.set(1.5,-3,2.6);g.add(a,b);
 const T0=[-.36,.75,1.45];return{g,f(t){c.forEach((o,i)=>{o.visible=t>T0[i];o.position.y=i*1.82+drop(t,T0[i],8);o.rotation.y=[.0,-.05,.04][i];o.position.x=[0,.12,-.08][i]});
  const q=back(P(t,6.05,.5)),w=back(P(t,6.75,.5));a.position.y=lerp(-2.2,.02,q);b.position.y=lerp(-2.2,.02,w);a.visible=q>0;b.visible=w>0;a.rotation.y=.16+Math.sin(t*2)*.05;b.rotation.y=-.16+Math.sin(t*2+1)*.05;
  const k=eio(P(t,0,2.2)),k2=eio(P(t,5.2,1.2)),an=lerp(-.72,-.26,k)+t*.05,sk=shake(t,T0.map(x=>x+.42));fit(lerp(0,-.75,k2),lerp(3.0,5.55,k),an,lerp(.4,1.9,k),0,0,sk)}}})();
sc.brand=(()=>{const g=new T.Group(),e=M(new T.SphereGeometry(2,96,64),mEarth,0,3.7,-1.6),h=halo(2.35,0x2f9dff);h.position.copy(e.position);const a=txt('THE DAILY',1.0,.3,mW),b=txt('BRIEF',1.72,.42,mGold);g.add(e,h,a,b);b.position.set(0,.02,1.2);a.position.set(0,1.75,1.0);const ring=M(new T.TorusGeometry(2.75,.03,12,120),mGold,0,3.7,-1.6);ring.rotation.x=1.35;g.add(ring);
 return{g,f(t){e.rotation.y=-2.95+t*.35;ring.rotation.z=t;ring.rotation.y=.25;const s=back(P(t,0,.45));e.scale.setScalar(.6+.4*s);a.rotation.x=(1-eo(P(t,.08,.45)))*-1.6;b.rotation.x=(1-eo(P(t,.2,.45)))*-1.6;const an=lerp(-.5,.12,eo(P(t,0,2.8)));fit(-.1,5.8,an,.6)}}})();
sc.ans=(()=>{const g=new T.Group();const pts=[[0,0],[1.0,0],[1.06,.05],[1.06,.12],[1,.17],[1,.95],[1.07,1.0],[1.07,1.08],[1,1.13],[1,2.0],[1.07,2.05],[1.07,2.13],[1,2.18],[1,2.95],[1.06,3.0],[1.06,3.08],[1,3.12],[.95,3.05],[0,3.05]].map(p=>new T.Vector2(...p));
 const tx=canv(2048,1000,(c,w,h)=>{c.fillStyle='#0e2f52';c.fillRect(0,0,w,h);for(const o of [0,1024]){c.fillStyle='#f59a32';c.fillRect(o,340,1024,320);c.fillStyle='#fff';c.textAlign='center';c.textBaseline='middle';c.font='176px Blk';c.fillText('BRENT',o+512,512);c.font='74px Blk';c.fillStyle='#9fe6f2';c.fillText('CRUDE OIL',o+512,190);c.fillText('159 LITRES',o+512,820)}});
 const lg=new T.LatheGeometry(pts,96);{const u=lg.attributes.uv,q=lg.attributes.position;for(let i=0;i<u.count;i++)u.setY(i,cl(q.getY(i)/3.1))}const b=M(lg,pm({map:tx,metalness:.35,roughness:.3,clearcoat:.8}));const B=new T.Group();b.position.y=-1.1;B.add(b);const cap=M(new T.CylinderGeometry(.18,.18,.12,24),mSteel,.5,2.0,0);B.add(cap);
 const wg=new T.CircleGeometry(3.6,64,0,Math.PI*2);const rg=new T.RingGeometry(.01,2.75,96,30);const sea=M(rg,pm({color:0x0a5f8f,metalness:.1,roughness:.12,clearcoat:1,envMapIntensity:1.6}));sea.rotation.x=-Math.PI/2;sea.position.y=.55;const wall=M(new T.CylinderGeometry(2.76,2.76,.6,96,1,true),pm({color:0x0a4a74,roughness:.15,metalness:.1,clearcoat:1}),0,.3,0);g.add(B,sea,wall);const p0=rg.attributes.position.array.slice();
 return{g,f(t){const p=rg.attributes.position;const wv=(x,y)=>.10*Math.sin(x*1.7+t*2.6)+.07*Math.sin(y*2.3-t*2.1+x)+.04*Math.sin((x+y)*4+t*3.4);for(let i=0;i<p.count;i++){const x=p0[i*3],y=p0[i*3+1],rr=Math.hypot(x,y);p.setZ(i,wv(x,y)*cl((2.75-rr)/.5)+(0))}p.needsUpdate=true;rg.computeVertexNormals();
  const y=drop(t,-.15,5,.5);B.position.y=1.15+y+wv(0,0)*1.3;B.rotation.set(.06*Math.sin(t*2.2),lerp(-2.4,-1.45,eo(P(t,0,1.6)))+0,.09*Math.sin(t*1.8+1));const an=.25-.12*t;fit(-.1,4.25,an,2.3)}}})();
sc.deals=(()=>{const g=new T.Group(),D=6.6,it=[['ca','12',CON.ca],['us','14',CON.us],['eu','16',CON.eu]].map(([c,n,f],i)=>{const o=new T.Group();o.position.x=i*D;const ped=M(new T.CylinderGeometry(2.2,2.32,.45,96),mPed,0,.225,0);const ring=M(new T.TorusGeometry(2.22,.035,12,128),new T.MeshBasicMaterial({color:[0xff5a4a,CY,GOLD][i]}),0,.45,0);ring.rotation.x=Math.PI/2;ring.castShadow=false;const k=f();k.scale.setScalar(.86);k.position.y=.45;const d=txt(n,2.1,.5,mGold);d.position.set(-.55,2.03,.1);const m=txt('DEC',.62,.25,mW);m.position.set(1.42,2.03,.1);o.add(ped,ring,k,d,m);g.add(o);return{o,k,d,m}});
 const A=[0,2.0,3.2];return{g,f(t){const x=D*(eio(P(t,1.75,.5))+eio(P(t,2.95,.5)));it.forEach((q,i)=>{const s=t-A[i]+.1;q.k.rotation.y=lerp(-1.0,-.18,eo(P(s,0,.9)))+s*.04;q.d.position.y=2.03+drop(s,.05,4,.3);q.m.position.y=2.03+drop(s,.15,4,.3);q.d.visible=q.m.visible=s>.05});
  key.position.x=6+x;key.target.position.x=x;rimL.position.x=-9+x;rimL.target.position.x=x;rimR.position.x=9+x;rimR.target.position.x=x;floor.position.x=refl.position.x=x;const an=.10-.03*t;fit(-.15,3.9,an,1.8,0,x)}}})();
sc.lock=(()=>{const g=new T.Group(),L=new T.Group();const body=M(RB(2.7,2.2,1.05,.28),pm({color:0xf59a1c,metalness:.7,roughness:.26,clearcoat:.6,envMapIntensity:1.5,emissive:0x6a3300,emissiveIntensity:.3}),0,1.1,0);const pl=M(RB(1.75,1.5,.2,.2),mDark,0,1.1,.5);const sh=new T.Group();const cv=new T.CurvePath();class U extends T.Curve{getPoint(u){const R=.82,l=1.0,tot=2*l+Math.PI*R,s=u*tot;if(s<l)return new T.Vector3(-R,s,0);if(s<l+Math.PI*R){const a=Math.PI-(s-l)/R;return new T.Vector3(Math.cos(a)*R,l+Math.sin(a)*R,0)}return new T.Vector3(R,2*l+Math.PI*R-s,0)}}
 sh.add(M(new T.TubeGeometry(new U,80,.2,24),mSteel));L.add(body,pl,sh);const dg=['3','2','1'].map(n=>{const o=txt(n,1.15,.14,new T.MeshStandardMaterial({color:CY,emissive:CY,emissiveIntensity:.9}));o.position.set(0,.68,.64);L.add(o);return o});L.position.y=1.65;g.add(L);
 const a=txt('25%',1.35,.36,mCy),b=txt('50%',1.35,.36,mOr);a.position.set(-1.6,0,1.5);b.position.set(1.6,0,1.5);g.add(a,b);
 return{g,f(t){const V=2.0;const c=ei(P(t,.75,.18));sh.position.y=lerp(2.75,1.95,c)-0;sh.rotation.y=lerp(.75,0,eo(P(t,.45,.3)));const n=Math.floor(t-V);dg.forEach((o,i)=>{o.visible=t>=V-.1&&cl(n,0,2)==i;const s=back(P(t,V+i-(i?0:.1),.25));o.scale.setScalar(Math.max(.01,s))});L.rotation.y=lerp(-.8,.0,eo(P(t,0,.9)))+Math.sin(t*1.3)*.12;const pulse=t>V?Math.max(0,.05*(1-((t-V)%1)*3)):0;L.scale.setScalar(1.15*(1+pulse));a.position.y=drop(t,.0,5,.35);b.position.y=drop(t,.12,5,.35);a.rotation.y=.14+Math.sin(t*2)*.08;b.rotation.y=-.14+Math.sin(t*2+1)*.08;fit(-.3,6.2,.0,1.2,0,0,shake(t,[.93]),lerp(1.12,1,eio(P(t,0,4.6))))}}})();
sc.reveal=(()=>{const g=new T.Group(),R=1.95,mk=(s,mt)=>{const o=new T.Group();const a=M(new T.SphereGeometry(R,72,64,s>0?Math.PI/2:-Math.PI/2,Math.PI),mt);const cp=canv(512,512,(c)=>{const gold=s>0;c.fillStyle=gold?'#d97400':'#17304c';c.fillRect(0,0,512,512);[[238,gold?'#9c4e00':'#152a42'],[190,gold?'#e07a08':'#1d3a5a'],[120,gold?'#f59d1e':'#28507a'],[60,gold?'#ffd873':'#3b6c9c']].forEach(([q,k])=>{c.fillStyle=k;c.beginPath();c.arc(256,256,q,0,7);c.fill()})});const d=M(new T.CircleGeometry(R*.998,72),new T.MeshLambertMaterial({map:cp}));d.rotation.y=s>0?-Math.PI/2:Math.PI/2;o.add(a,d);g.add(o);return o};
 const l=mk(-1,mEarth),q=mk(1,mEarth);const n=txt('50%',2.1,.55,mGold);g.add(n);const C=1.0;
 return{g,f(t){const s=back(P(t,C,.55)),y=4.25;const spin=lerp(-1.4,0,eo(P(t,0,C)));for(const[o,d]of[[l,-1],[q,1]]){o.position.set(d*lerp(0,1.0,s),y+(d>0?.18*s:-.05*s),0);o.rotation.y=spin+d*-.0+(d>0?.62:-.62)*s*1.0+Math.sin(t*1.1)*.05;o.rotation.z=-d*.10*s;o.scale.setScalar(.92)}
  n.visible=t>C+.2;n.position.set(0,drop(t,C+.2,7,.4),1.5);n.rotation.y=Math.sin(t*1.4)*.14;const sk=shake(t,[C,C+.6]);const an=lerp(-.35,.1,eio(P(t,0,5.4)));fit(lerp(2.0,-.15,eo(P(t,C-.1,.6))),6.15,an,.8,0,0,sk)}}})();
sc.gain=(()=>{const g=new T.Group();const pos=[[-1.5,3.15,-1.2],[1.5,3.15,-1.2],[-1.5,.75,1.2],[1.5,.75,1.2]];const obs=[];
 // tee
 {const s=new T.Shape();[[-.42,1.05],[-1.0,.72],[-.78,.25],[-.55,.38],[-.55,-.85],[.55,-.85],[.55,.38],[.78,.25],[1.0,.72],[.42,1.05]].forEach((p,i)=>s[i?'lineTo':'moveTo'](...p));s.quadraticCurveTo(0,.72,-.42,1.05);const o=new T.Group();const m=M(new T.ExtrudeGeometry(s,{depth:.22,bevelEnabled:true,bevelSize:.06,bevelThickness:.1,bevelSegments:6}),pm({color:0xf5861f,roughness:.65,sheen:1,sheenColor:0xffc080}),0,1.0,-.1);o.add(m);const st=txt('IN',.42,.05,mW);st.position.set(0,.85,.24);o.add(st);obs.push(o)}
 // diamond
 {const o=new T.Group(),n=10,m=pm({color:0x9fefff,metalness:.6,roughness:.05,flatShading:true,envMap:S.environment,envMapIntensity:3.2,iridescence:1,iridescenceIOR:1.6,emissive:0x0a4a66,emissiveIntensity:.5});const up=M(new T.CylinderGeometry(.5,.9,.36,n,1),m,0,1.42,0),dn=M(new T.ConeGeometry(.9,1.15,n,2),m,0,.665,0);dn.rotation.x=Math.PI;o.add(up,dn);obs.push(o)}
 // wheat
 {const o=new T.Group(),mg=pm({color:0xf2b437,roughness:.45,clearcoat:.4}),ms=pm({color:0xb98a2a,roughness:.6});const gr=new T.SphereGeometry(.13,16,12);for(let k=-2;k<=2;k++){const st=new T.Group();st.rotation.z=-k*.17;st.position.set(k*.05,.05,-Math.abs(k)*.06);const hh=1.05-Math.abs(k)*.08;st.add(M(new T.CylinderGeometry(.022,.03,hh,8),ms,0,hh/2,0));for(let i=0;i<6;i++)for(const s of [-1,1]){const e=M(gr,mg,s*.1,hh+i*.13,(i%2)*.05);e.scale.set(.62,1.15,.62);e.rotation.z=-s*.42;st.add(e)}const tp=M(gr,mg,0,hh+.82,0);tp.scale.set(.6,1.3,.6);st.add(tp);o.add(st)}const tie=M(new T.TorusGeometry(.13,.05,10,24),pm({color:0xd23b2f,roughness:.5}),0,.62,0);tie.rotation.x=1.57;o.add(tie);obs.push(o)}
 // laptop
 {const o=new T.Group();o.add(M(RB(2.0,.1,1.3,.045),mSteel,0,.06,.25));const kb=M(RB(1.7,.02,.62,.01),mDark,0,.115,.1);o.add(kb);const s=new T.Group();s.position.set(0,.1,-.4);s.rotation.x=-.22;s.add(M(RB(2.0,1.3,.08,.04),mSteel,0,.65,0));const tx=canv(800,500,(c)=>{c.fillStyle='#07182b';c.fillRect(0,0,800,500);const k=['#46e1eb','#f59a32','#ffffff','#7be08a'];sd=11;for(let i=0;i<9;i++){let x=50+(i%3)*40;for(let j=0;j<3;j++){const w=60+rnd()*150;c.fillStyle=k[(i+j)%4];c.beginPath();c.roundRect(x,44+i*47,w,20,10);c.fill();x+=w+22}}});const sm=new T.Mesh(new T.PlaneGeometry(1.86,1.16),new T.MeshBasicMaterial({map:tx}));sm.position.set(0,.65,.045);s.add(sm);o.add(s);obs.push(o)}
 const peds=pos.map(([x,y,z],i)=>{const h=y;const p=M(new T.CylinderGeometry(1.22,1.28,h,64),mPed,x,h/2,z);const rr=M(new T.TorusGeometry(1.235,.028,10,96),new T.MeshBasicMaterial({color:i%2?CY:OR}),x,h,z);rr.rotation.x=1.5708;rr.castShadow=false;g.add(p,rr);g.add(obs[i]);return p});
 const A=[1.2,1.8,2.45,3.05];const labels=['कपड़ा','जेवर','खेती','IT'];
 return{g,f(t){obs.forEach((o,i)=>{const[x,y,z]=pos[i];o.visible=t>A[i];o.position.set(x,y+.02+drop(t,A[i],5,.32),z);o.rotation.y=[Math.sin(t*1.5)*.35,t*1.3,t*.7,-.3+Math.sin(t*1.2)*.25][i];const s=[.84,.95,.74,.88][i];o.scale.setScalar(s)});const an=lerp(-.28,.16,eio(P(t,0,5.6)));fit(-.35,5.4,an,2.8)},
 labels:(t)=>pos.map(([x,y,z],i)=>t>A[i]+.25?{p:new T.Vector3(x,y-.36,z+1.28),s:labels[i],a:P(t,A[i]+.25,.2)}:null).filter(Boolean)}})();
sc.quiz=(()=>{const g=new T.Group();const D=new T.Group();const d=M(new T.CylinderGeometry(1.62,1.62,.28,96),new T.MeshLambertMaterial({color:0x0d3cc0}));d.rotation.x=Math.PI/2;const rm=M(new T.TorusGeometry(1.63,.07,16,120),mGold);D.add(d,rm);const sg=starShape(.23,.08);for(let i=0;i<12;i++){const a=i*Math.PI/6;const s=M(sg,mGold,Math.cos(a)*1.14,Math.sin(a)*1.14,.17);s.userData.i=i;D.add(s)}D.position.set(0,5.35,-.6);g.add(D);
 const op=['25','27','28','30'],mm=[mCy,mOr,mOr,mCy];const tl=op.map((s,i)=>{const o=new T.Group();o.add(M(RB(2.1,1.5,.5,.2),mPed,0,.75,0));const n=txt(s,.98,.18,mm[i]);n.position.set(0,.4,.32);o.add(n);g.add(o);o.position.set(i%2?1.2:-1.2,0,0);o.userData.y=i<2?1.72:.02;return o});
 return{g,f(t){D.rotation.y=lerp(-3.1,0,eo(P(t,0,.8)))+Math.sin(t*1.2)*.22;D.scale.setScalar(.55+.45*back(P(t,0,.4)));D.children.forEach(s=>{if(s.userData.i!=null)s.scale.setScalar(.01+.99*back(P(t,.25+s.userData.i*.04,.3)))});tl.forEach((o,i)=>{o.position.y=o.userData.y+drop(t,[.55,.68,.3,.42][i],7,.34);o.rotation.y=Math.sin(t*1.5+i)*.09});const an=.1*Math.sin(t*.5);fit(-.2,7.0,an,.8)}}})();
sc.end=(()=>{const g=new T.Group(),C=new T.Group();const f=M(new T.CylinderGeometry(1.95,1.95,.3,96),mW);f.rotation.x=1.5708;C.add(f,M(new T.TorusGeometry(2.0,.17,24,128),mGold));for(let i=0;i<12;i++){const a=i*Math.PI/6,b=i%3==0;const m=M(RB(b?.13:.07,b?.38:.22,.07,.02),mDark,Math.sin(a)*1.58,Math.cos(a)*1.58,.18);m.rotation.z=-a;C.add(m)}
 const hh=new T.Group(),mh=new T.Group();hh.add(M(RB(.16,1.0,.08,.03),mDark,0,.42,.26));mh.add(M(RB(.11,1.45,.07,.03),mOr,0,.62,.35));C.add(hh,mh,M(new T.CylinderGeometry(.14,.14,.3,32).rotateX(1.5708),mGold,0,0,.32));C.position.set(0,4.35,-.3);g.add(C);
 const B=new T.Group();const bm=pm({color:0xe3322d,roughness:.25,metalness:.15,clearcoat:1});B.add(M(RB(4.3,1.15,.55,.27),bm,0,.575,0));const ft=txt('FOLLOW',.66,.12,mW);ft.position.set(0,.34,.32);B.add(ft);B.position.set(0,.05,1.6);g.add(B);
 return{g,f(t){const k=eio(P(t,1.0,1.5));const m=lerp(13*60,19*60+30,k);mh.rotation.z=-(m%60)/60*Math.PI*2;hh.rotation.z=-(m%720)/720*Math.PI*2;C.rotation.y=lerp(-1.3,0,eo(P(t,0,.8)))+Math.sin(t*1.3)*.16;C.scale.setScalar(.5+.5*back(P(t,0,.4)));const pr=Math.max(0,Math.sin(Math.PI*P(t,.72,.28)));B.scale.set(1+.03*pr,1-.10*pr,1-.35*pr);B.position.y=.05+drop(t,-.1,4,.35);bm.color.set(t>.86?0x14a06a:0xe3322d);B.rotation.y=Math.sin(t*1.6)*.07;const an=-.12+.05*t;fit(-.2,6.5,an,.8)}}})();
for(const k in sc){sc[k].g.visible=false;S.add(sc[k].g)}
// ---------- 2D type ----------
const out=document.getElementById('out'),X=out.getContext('2d');const bl=document.createElement('canvas');bl.width=270;bl.height=480;const BX=bl.getContext('2d');const prev=document.createElement('canvas');prev.width=W;prev.height=H;const PX=prev.getContext('2d');
const dev=s=>/[\u0900-\u097f]/.test(s);
function line(s,y,z,col,t,a=0,o={}){let fz=z;const fam=dev(s)?'Hin':'Blk';X.font=`${fz}px ${fam}`;const mx=o.max||940;let w=X.measureText(s).width;if(w>mx){fz*=mx/w;X.font=`${fz}px ${fam}`;w=mx}
 const words=s.split(' '),sp=X.measureText(' ').width;let x=(W-w)/2;X.textAlign='left';X.textBaseline='alphabetic';
 words.forEach((q,i)=>{const k=eo(P(t,a+i*.07,.32)),ww=X.measureText(q).width;if(k>0){X.save();X.globalAlpha=k*(o.al||1);X.shadowColor='rgba(0,0,0,.65)';X.shadowBlur=22;X.shadowOffsetY=5;X.fillStyle=col;X.fillText(q,x,y+(1-k)*46);X.restore()}x+=ww+sp})}
const WH='#ffffff',OC='#ffab45',CC='#62ecf5';
function pill(s,y,z,t,a,bg,fg){const k=back(P(t,a,.35));if(k<=0)return;X.save();X.font=`${z}px ${dev(s)?'Hin':'Blk'}`;const w=X.measureText(s).width+z*1.3,h=z*1.62;X.translate(W/2,y);X.scale(k,k);X.shadowColor='rgba(0,0,0,.5)';X.shadowBlur=26;X.shadowOffsetY=8;X.fillStyle=bg;X.beginPath();X.roundRect(-w/2,-h/2,w,h,h/2);X.fill();X.shadowColor='transparent';X.fillStyle=fg;X.textAlign='center';X.textBaseline='middle';X.fillText(s,0,dev(s)?z*.1:z*.04);X.restore()}
function ring(cx,cy,R,t,n){if(t<0)return;const left=Math.max(0,n-Math.floor(t)),fr=t%1;X.save();X.lineWidth=11;X.strokeStyle='rgba(255,255,255,.18)';X.beginPath();X.arc(cx,cy,R,0,7);X.stroke();if(t<n){X.strokeStyle=OC;X.lineCap='round';X.beginPath();X.arc(cx,cy,R,-Math.PI/2,-Math.PI/2+Math.PI*2*(1-t/n));X.stroke()}X.font=`${R*1.05}px Blk`;X.fillStyle='#fff';X.textAlign='center';X.textBaseline='middle';X.fillText(String(left),cx,cy+4);X.restore()}
const Y1=300,Y2=434,CAP=1455;
const ov={
 hook(t){if(t<2.75){line('1 हफ़्ता',Y1,128,WH,t,-.4);line('3 बड़ी DEALS!',Y2,128,OC,t,.95)}else{line('भारत के लिए दुनिया का',Y1,92,WH,t,2.8);line('कितना बाज़ार खुला?',Y2,118,OC,t,3.5)}},
 brand(t){line('रोज़ की ख़बर, आसान भाषा में',CAP,66,WH,t,.5)},
 ans(t){line('कल के सवाल का जवाब',Y1,88,WH,t,0);line('NORTH SEA',Y2,128,OC,t,1.45);line('Brent crude का नाम यहीं के',CAP-20,58,WH,t,.5);line('oilfield से आया',CAP+58,58,CC,t,.7)},
 deals(t){const i=t<1.95?0:t<3.15?1:2,a=[0,1.95,3.15][i];const d=[['CANADA','बातचीत लगभग पूरी'],['USA','पहला चरण तय'],['EUROPEAN UNION','समझौता SIGN हो गया ✓']][i];line(d[0],Y1+40,[136,150,112][i],WH,t,a);pill(d[1],CAP-10,62,t,a+.25,i==2?'#14a06a':'#ffab45',i==2?'#fff':'#1a1206')},
 lock(t){line('LOCK करो',Y1,112,WH,t,0);line('अपना जवाब!',Y2,124,OC,t,.25);if(t>1.9)line('Comment में लिखिए: 25 या 50',CAP,60,CC,t,1.95)},
 reveal(t){line('सही जवाब',Y1,100,WH,t,0);line('लगभग 50%',Y2,132,OC,t,1.05);line('USA + EU + Canada',CAP-20,66,CC,t,1.9);line('≈ दुनिया की आधी economy',CAP+62,66,WH,t,3.2)},
 gain(t){line('आपको क्या',Y1,104,WH,t,0);line('फ़ायदा?',Y2,132,OC,t,.2);line('Export के नए मौके',CAP+30,76,WH,t,4.3);
  for(const l of sc.gain.labels(t)){const v=l.p.clone().project(cam);X.save();X.globalAlpha=l.a;X.font='56px '+(dev(l.s)?'Hin':'Blk');X.textAlign='center';X.textBaseline='middle';X.shadowColor='#000';X.shadowBlur=14;X.fillStyle='#fff';X.fillText(l.s,(v.x+1)/2*W,(1-v.y)/2*H);X.restore()}},
 quiz(t){line('European Union में',Y1,92,WH,t,0);line('कितने देश हैं?',Y2,122,OC,t,.3);line('जवाब comment में बताइए',CAP+40,64,CC,t,1.2);ring(930,585,58,t-3.0,3)},
 end(t){line('अगली reel',Y1,100,WH,t,1.0);line('आज शाम 7:30 बजे',Y2,122,OC,t,1.35);line('दिन की बड़ी ख़बरें',CAP+20,78,WH,t,2.65)}};
function render(tt,noTrans){let i=TL.findIndex(s=>tt<s.end);if(i<0)i=TL.length-1;const s=TL[i],t=tt-s.start;
 for(const k in sc)sc[k].g.visible=k==s.id;key.position.set(6,13,11);key.target.position.set(0,2,0);rimL.position.set(-9,7,-7);rimL.target.position.set(0,2,0);rimR.position.set(9,5,-7);rimR.target.position.set(0,2,0);floor.position.x=refl.position.x=0;
 sc[s.id].f(t);
 dust.position.x=floor.position.x;for(let q=0;q<dustN;q++)dg.attributes.position.setY(q,(dp[q*3+1]+0));dust.rotation.y=tt*.03;dust.position.y=(Math.sin(tt*.25)*.4);
 r.render(S,cam);
 X.globalCompositeOperation='source-over';X.globalAlpha=1;X.drawImage(r.domElement,0,0);
 // bloom
 BX.globalCompositeOperation='copy';BX.filter='brightness(.52) contrast(2.6) blur(7px)';BX.drawImage(out,0,0,270,480);BX.filter='none';X.globalCompositeOperation='lighter';X.globalAlpha=.26;X.drawImage(bl,0,0,W,H);X.globalCompositeOperation='source-over';X.globalAlpha=1;
 // legibility + vignette
 let q=X.createLinearGradient(0,0,0,560);q.addColorStop(0,'rgba(2,6,14,.82)');q.addColorStop(.7,'rgba(2,6,14,.38)');q.addColorStop(1,'rgba(2,6,14,0)');X.fillStyle=q;X.fillRect(0,0,W,560);q=X.createLinearGradient(0,1280,0,H);q.addColorStop(0,'rgba(2,6,14,0)');q.addColorStop(.35,'rgba(2,6,14,.5)');q.addColorStop(1,'rgba(2,6,14,.85)');X.fillStyle=q;X.fillRect(0,1280,W,640);
 ov[s.id](t);
 X.save();X.font='30px Blk';X.textAlign='center';X.fillStyle='rgba(255,255,255,.72)';X.fillText('THE DAILY BRIEF  •  22 DEC 2026',W/2,176);X.fillStyle=OC;const pw=300*tt/TL[TL.length-1].end;X.fillStyle='rgba(255,255,255,.18)';X.fillRect(W/2-150,196,300,5);X.fillStyle=OC;X.fillRect(W/2-150,196,pw,5);X.font='28px Blk';X.fillStyle='rgba(255,255,255,.55)';X.fillText('@thedailybrief.ayush',W/2,1572);X.restore();
 // zoom-through transition
 if(!noTrans){if(i>0&&t<.2-1e-6){const k=t/.2;X.save();X.globalAlpha=(1-k)**1.3;const z=1+.35*eo(k);X.translate(W/2,H*.45);X.scale(z,z);X.translate(-W/2,-H*.45);X.drawImage(prev,0,0);X.restore()}}
 return i}
let li=-1;
window.shot=(tt,q=.93)=>{render(tt,true);return out.toDataURL('image/jpeg',q)};
window.frame=(n)=>{const tt=n/30;let i=TL.findIndex(s=>tt<s.end);if(i<0)i=TL.length-1;
 if(i!=li){if(i>0){render(TL[i].start-1/30,true);PX.drawImage(out,0,0)}li=i}render(tt,false);return out.toDataURL('image/jpeg',.94)};
window.ready=1;
