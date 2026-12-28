'use strict';
/* Photo-textured 3D buildings and trees, drawn into the MapLibre scene.
   Every surface that faces up takes its colour from the aerial photo at that exact spot. */
class MeshLayer{
  constructor(tile){this.id='mesh';this.type='custom';this.renderingMode='3d';this.tile=tile;this.t=new Map();this.busy=0;this.show={bld:1,tree:1};this.minz=14.7}
  onAdd(map,gl){
    this.map=map;this.gl=gl;
    const common=`#version 300 es
precision highp float;precision highp int;`;
    const light=`vec3 sun=normalize(vec3(.55,.5,.95));
vec3 nrm(vec3 w){vec3 n=normalize(cross(dFdx(w),dFdy(w)));return n.z<0.?-n:n;}`;
    this.pb=this.prog(common+`
in vec2 p;in vec3 q;in float c;uniform mat4 m;uniform float s;out vec3 w;out vec2 uv;out vec2 hu;flat out vec3 col;flat out float roof;
void main(){int k=int(c+.5);roof=k==0?1.:0.;col=vec3(float((k>>11)&31)/31.,float((k>>5)&63)/63.,float(k&31)/31.);
uv=p/8192.;hu=q.yz*.1;w=vec3(uv*s,q.x*.1);gl_Position=m*vec4(uv,q.x*.1,1.);}`,common+light+`
in vec3 w;in vec2 uv;in vec2 hu;flat in vec3 col;flat in float roof;uniform sampler2D t;out vec4 o;
void main(){vec3 n=nrm(w);float d=max(dot(n,sun),0.);
if(roof>.5){vec3 c=texture(t,uv).rgb;o=vec4(c*(.80+.27*d),1.);return;}
vec3 e=cross(dFdx(w),dFdy(w));if(e.z<0.)e=-e;float side=abs(dot(normalize(vec3(e.xy,0.)+1e-6),sun));
vec3 c=mix(col,texture(t,uv).rgb,.22)*(.50+.42*side);
c*=.72+.28*smoothstep(-.2,2.2,hu.x);
vec2 g=vec2(mod(hu.y,3.4),mod(hu.x,3.0)),f=fwidth(hu.yx);float a=step(0.,hu.x)*smoothstep(1.1,.25,max(f.x,f.y));
vec2 r=smoothstep(vec2(.95,.95),vec2(1.02,1.02),g)*smoothstep(vec2(2.45,2.2),vec2(2.38,2.13),g);
c=mix(c,vec3(.16,.22,.27)+.12*g.y/3.,r.x*r.y*a*.8);o=vec4(c,1.);}`,['p','q','c']);
    // trees: camera-facing cards cut from the painted foliage sheet, tinted by the photo under each crown
    this.pt=this.prog(common+`
in vec2 v;in vec3 i;in vec2 hr;uniform mat4 m;uniform float s;uniform vec4 cam;uniform float grow;out vec2 uv;out float k;flat out vec2 pu;flat out float shade;
float h(float n){return fract(sin(n)*43758.5453);}
void main(){float id=mod(i.x*.37+i.y*.73,97.),palm=mod(hr.y,2.),H=hr.x*.25*grow*(palm>.5?1.12:1.02),R=hr.y*.1*grow;
float c=palm>.5?4.+floor(h(id)*2.):hr.x*.25>hr.y*.1*3.75&&h(id+1.)>.45?6.:floor(h(id)*5.);if(c==4.&&palm<.5)c=7.;
float bot=palm>.5||c==6.?.0:.17,flip=h(id+3.)>.5?1.:-1.;
uv=vec2((mod(c,4.)+.5+v.x*.496*flip)/4.,(floor(c/4.)+1.-mix(bot+.004,.996,v.y))/2.);k=v.y;shade=.9+.2*h(id+9.);
vec2 b=i.xy/8192.;pu=b;vec2 g=cam.xy*v.x*R*(palm>.5?1.8:c==6.?2.0:1.12)+vec2(cam.y,-cam.x)*v.y*H*cam.z;
gl_Position=m*vec4(b+g/s,i.z*.1-.3+v.y*H*cam.w,1.);}`,common+`
in vec2 uv;in float k;flat in vec2 pu;flat in float shade;uniform sampler2D t;uniform sampler2D leaf;out vec4 o;
void main(){vec4 f=texture(leaf,uv,-.7);float a=clamp((f.a-.42)/max(fwidth(f.a),.02)+.5,0.,1.);if(a<.35)discard;
vec3 p=textureLod(t,pu,3.).rgb;float g=dot(p,vec3(.3,.59,.11));vec3 q=clamp(p/max(g,.06),.55,1.5);
vec3 l=mix(vec3(dot(f.rgb,vec3(.3,.59,.11))),f.rgb,.72);o=vec4(l*mix(vec3(1.),q,.5)*mix(.66,1.28,smoothstep(.08,.55,g))*shade*(.76+.27*k),a);}`,['v','i','hr']);
    for(const u of['cam','grow','leaf'])this.pt[u]=gl.getUniformLocation(this.pt.p,u);
    this.nv=6;this.crown=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,this.crown);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,0,1,0,1,1,-1,0,1,1,-1,1]),gl.STATIC_DRAW);gl.bindBuffer(gl.ARRAY_BUFFER,null);
    fetch('trees.webp').then(r=>r.blob()).then(b=>createImageBitmap(b,{premultiplyAlpha:'none'})).then(im=>{const old=gl.getParameter(gl.TEXTURE_BINDING_2D),x=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,x);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,im);gl.generateMipmap(gl.TEXTURE_2D);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAX_LEVEL,6);gl.bindTexture(gl.TEXTURE_2D,old);this.leaf=x;map.triggerRepaint()}).catch(e=>console.warn('trees',e));
  }
  prog(v,f,at){
    const gl=this.gl,p=gl.createProgram();
    for(const[t,s]of[[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))console.error('shader',gl.getShaderInfoLog(o));gl.attachShader(p,o)}
    at.forEach((n,i)=>gl.bindAttribLocation(p,i,n));gl.linkProgram(p);
    if(!gl.getProgramParameter(p,gl.LINK_STATUS))console.error('link',gl.getProgramInfoLog(p));
    return{p,m:gl.getUniformLocation(p,'m'),s:gl.getUniformLocation(p,'s'),t:gl.getUniformLocation(p,'t')};
  }
  want(){
    const z=this.map.getZoom();if(z<this.minz)return[];
    const b=this.map.getBounds(),n=65536,X=l=>(l+180)/360*n,Y=a=>(1-Math.asinh(Math.tan(a*Math.PI/180))/Math.PI)/2*n;
    const c=this.map.getCenter(),cx=X(c.lng),cy=Y(c.lat),B=this.map.getBearing()*Math.PI/180,f=Math.min(1.3,this.map.getPitch()/60)*Math.min(1.2,2**(16-z));
    const ax=cx+Math.sin(B)*f,ay=cy-Math.cos(B)*f,o=[],R=2.6;       // look a little ahead of the centre when tilted
    for(let x=Math.max(Math.floor(X(b.getWest())),Math.floor(ax-R));x<=Math.min(X(b.getEast()),ax+R);x++)
      for(let y=Math.max(Math.floor(Y(b.getNorth())),Math.floor(ay-R));y<=Math.min(Y(b.getSouth()),ay+R);y++)o.push([Math.hypot(x+.5-ax,y+.5-ay),x,y]);
    return o.sort((a,b)=>a[0]-b[0]).slice(0,z>16.5?9:14);
  }
  async load(k,x,y){
    this.busy++;const e={x,y,at:performance.now()};this.t.set(k,e);
    try{
      const raw=await this.tile(`m/16/${x}/${y}`,true);if(!raw){e.empty=1;return}
      const cv=await this.photo(x,y);if(this.t.get(k)!==e)return;
      const gl=this.gl,h=new Uint32Array(raw,0,2);e.nb=h[0];e.nt=h[1];e.s=40075016.7/65536*Math.cos(Math.atan(Math.sinh(Math.PI*(1-2*(y+.5)/65536))));
      const old=gl.getParameter(gl.TEXTURE_BINDING_2D);
      e.tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,e.tex);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,false);
      gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,cv);gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);for(const w of[gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,w,gl.CLAMP_TO_EDGE);gl.bindTexture(gl.TEXTURE_2D,old);
      cv.width=cv.height=0;
      gl.bindVertexArray(null);
      const mk=(off,len,set)=>{const v=gl.createVertexArray(),b=gl.createBuffer();gl.bindVertexArray(v);gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Uint8Array(raw,off,len),gl.STATIC_DRAW);set();gl.bindVertexArray(null);gl.bindBuffer(gl.ARRAY_BUFFER,null);return[v,b]};
      if(e.nb)e.b=mk(8,e.nb*12,()=>{gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.SHORT,false,12,0);gl.enableVertexAttribArray(1);gl.vertexAttribPointer(1,3,gl.SHORT,false,12,4);gl.enableVertexAttribArray(2);gl.vertexAttribPointer(2,1,gl.UNSIGNED_SHORT,false,12,10)});
      if(e.nt)e.tr=mk(8+e.nb*12,e.nt*8,()=>{gl.enableVertexAttribArray(1);gl.vertexAttribPointer(1,3,gl.SHORT,false,8,0);gl.vertexAttribDivisor(1,1);gl.enableVertexAttribArray(2);gl.vertexAttribPointer(2,2,gl.UNSIGNED_BYTE,false,8,6);gl.vertexAttribDivisor(2,1);gl.bindBuffer(gl.ARRAY_BUFFER,this.crown);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.FLOAT,false,8,0)});
      e.ok=1;
    }catch(err){console.warn('mesh',err);e.empty=1}
    finally{this.busy--;this.map.triggerRepaint()}
  }
  async photo(x,y){ // 1024 px picture of this tile, from the sharpest photos saved
    const c=document.createElement('canvas');c.width=c.height=1024;const g=c.getContext('2d');g.imageSmoothingQuality='high';
    const draw=async(z,d)=>{const n=2**(z-16),w=1024/n;await Promise.all(Array.from({length:n*n},async(_,i)=>{const X=x*n+i%n,Y=y*n+(i/n|0),b=await this.tile(`s/${z}/${X}/${Y}`);if(!b)return;const im=await createImageBitmap(new Blob([b],{type:'image/webp'}));g.drawImage(im,(i%n)*w,(i/n|0)*w,w,w);im.close()}))};
    await draw(16);await draw(17);await draw(18);return c;
  }
  drop(k){const e=this.t.get(k),gl=this.gl;this.t.delete(k);if(e.tex)gl.deleteTexture(e.tex);for(const a of[e.b,e.tr])if(a){gl.deleteVertexArray(a[0]);gl.deleteBuffer(a[1])}}
  render(gl,args){
    const w=this.want(),keep=new Set();
    for(const[,x,y]of w){const k=x+'/'+y;keep.add(k);if(!this.t.has(k)&&this.busy<2&&!this.hold)this.load(k,x,y)}
    if(this.t.size>20)for(const k of[...this.t.keys()]){if(this.t.size<=16)break;const e=this.t.get(k);if(!keep.has(k)&&(e.ok||e.empty))this.drop(k)}
    this.ready=w.every(([,x,y])=>{const e=this.t.get(x+'/'+y);return e&&(e.ok||e.empty)});
    if(!w.length)return;
    const M=args.defaultProjectionData.mainMatrix,n=65536;
    gl.enable(gl.DEPTH_TEST);gl.depthMask(true);gl.depthFunc(gl.LEQUAL);gl.disable(gl.CULL_FACE);gl.disable(gl.BLEND);gl.disable(gl.STENCIL_TEST);gl.activeTexture(gl.TEXTURE0);
    const m=new Float32Array(16),set=(P,e)=>{ // tile-local matrix, multiplied in double precision so nothing jitters
      const s=1/n,tx=e.x/n,ty=e.y/n,mz=1/(e.s*n);
      for(let i=0;i<4;i++){m[i]=M[i]*s;m[4+i]=M[4+i]*s;m[8+i]=M[8+i]*mz;m[12+i]=M[i]*tx+M[4+i]*ty+M[12+i]}
      gl.uniformMatrix4fv(P.m,false,m);gl.uniform1f(P.s,e.s);gl.bindTexture(gl.TEXTURE_2D,e.tex);
    };
    if(this.show.bld){gl.useProgram(this.pb.p);gl.uniform1i(this.pb.t,0);for(const[,x,y]of w){const e=this.t.get(x+'/'+y);if(!e?.ok||!e.b)continue;set(this.pb,e);gl.bindVertexArray(e.b[0]);gl.drawArrays(gl.TRIANGLES,0,e.nb)}}
    // seen from straight above, the photo itself shows the trees best, so the cards shrink away as the view flattens
    const pd=this.map.getPitch(),gr=Math.min(1,Math.max(0,(pd-20)/16));
    if(this.show.tree&&this.leaf&&gr>.02){gl.useProgram(this.pt.p);gl.uniform1i(this.pt.t,0);gl.uniform1i(this.pt.leaf,1);gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,this.leaf);gl.activeTexture(gl.TEXTURE0);
      const B=this.map.getBearing()*Math.PI/180,L=.7*Math.cos(pd*Math.PI/180);gl.uniform4f(this.pt.cam,Math.cos(B),Math.sin(B),L,Math.sqrt(1-L*L));gl.uniform1f(this.pt.grow,gr);gl.enable(gl.SAMPLE_ALPHA_TO_COVERAGE);
      w.forEach(([d,x,y])=>{const e=this.t.get(x+'/'+y);if(!e?.ok||!e.tr)return;set(this.pt,e);gl.bindVertexArray(e.tr[0]);gl.drawArraysInstanced(gl.TRIANGLES,0,this.nv,e.nt)});gl.disable(gl.SAMPLE_ALPHA_TO_COVERAGE)}
    gl.bindVertexArray(null);
  }
}
