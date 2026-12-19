"use strict";
const ui = id => document.getElementById(id);
const stage = ui("stage");
const V = THREE.Vector3;
const scene = new THREE.Scene();
const camera = new THREE.OrthographicCamera(-1,1,1,-1,.01,100);
const renderer = new THREE.WebGLRenderer({antialias:true,alpha:true});
renderer.setPixelRatio(Math.min(devicePixelRatio,2));
stage.prepend(renderer.domElement);
const map = new THREE.TextureLoader().load(earthImage);
map.colorSpace = THREE.SRGBColorSpace;
const earth = new THREE.Mesh(new THREE.SphereGeometry(1,128,96),new THREE.MeshPhongMaterial({map,shininess:5}));
scene.add(earth,new THREE.AmbientLight(0xffffff,1.55));
const light = new THREE.DirectionalLight(0xfffaf3,2);
scene.add(light);
const glow = new THREE.Mesh(new THREE.SphereGeometry(1.035,96,64),new THREE.ShaderMaterial({
  transparent:true,depthWrite:false,side:THREE.BackSide,
  vertexShader:"varying float rim; void main(){rim=pow(1.-abs((normalMatrix*normal).z),5.);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
  fragmentShader:"varying float rim; void main(){gl_FragColor=vec4(.22,.63,1.,rim*.85);}"
}));
scene.add(glow);
const stars = Array.from({length:5500},()=>new V().randomDirection().multiplyScalar(36));
scene.add(new THREE.Points(new THREE.BufferGeometry().setFromPoints(stars),new THREE.PointsMaterial({color:0xbad7ff,size:1.55,sizeAttenuation:false})));
function line(points,color,opacity=1){
  const obj=new THREE.Line(new THREE.BufferGeometry().setFromPoints(points),
    new THREE.LineBasicMaterial({color,transparent:true,opacity}));
  scene.add(obj);
  return obj;
}
function direction(lon,lat){
  const a=lon*Math.PI/180,b=lat*Math.PI/180;
  return new V(Math.cos(a)*Math.cos(b),Math.sin(b),-Math.sin(a)*Math.cos(b));
}
const ring=Array.from({length:361},(_,i)=>direction(i,0).multiplyScalar(6.61));
line(ring,0x6799ce,.48);
function tag(){
  const el=document.createElement("div");
  el.className="tag";
  stage.append(el);
  return el;
}
function spacecraft(){
  const body=new THREE.Group();
  function box(x,y,z,w,h,d,color){
    const part=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),new THREE.MeshPhongMaterial({color}));
    part.position.set(x,y,z);
    body.add(part);
  }
  box(0,0,0,.62,.75,.7,0xd3a34f);
  box(0,0,.39,.45,.45,.15,0xcbd6e5);
  box(0,0,.50,.31,.31,.12,0x19334c);
  box(0,0,0,.09,3,.09,0xabbccc);
  for(const sign of [-1,1]){
    box(0,sign*1.14,0,.055,1.24,.74,0x9dbbd6);
    for(let i=0;i<4;i++)for(let j=0;j<2;j++)
      box(0,sign*(.69+.30*i),.18*(2*j-1),.065,.28,.33,0x2759aa);
  }
  scene.add(body);
  const beam=line([new V(),new V()],0xffc15d);
  beam.frustumCulled=false;
  const spot=new THREE.Mesh(new THREE.SphereGeometry(1,16,12),new THREE.MeshBasicMaterial({color:0xffac41}));
  scene.add(spot);
  return {body,beam,spot,label:tag()};
}
const names=["Электро-Л №5","Электро-Л №4","Электро-Л №3","Himawari-9"];
const vehicles=names.map(()=>spacecraft());
const cityLabel=tag();
// Render one marker per city. Index the visit history separately.
const events=targets42.map(([id,name,lon,lat,k,start,a,b,pass])=>({id,name,lon,lat,k,start,a,b,pass})).sort((x,y)=>x.b-y.b);
const timelines=names.map((_,k)=>events.filter(e=>e.k===k));
function completed(list,t){
  let l=0,h=list.length;
  while(l<h){const m=(l+h)>>1;if(list[m].b<=t)l=m+1;else h=m;}
  return l;
}
const cities=targets42.slice(0,40).sort((a,b)=>a[5]-b[5]).map(([id,name,lon,lat,k,start,a,b,pass],index)=>{
  const point=direction(lon,lat);
  const marker=new THREE.Mesh(new THREE.SphereGeometry(1,12,8),new THREE.MeshBasicMaterial());
  marker.position.copy(point).multiplyScalar(1.005);
  scene.add(marker);
  const button=document.createElement("button");
  button.textContent=name;
  const status=document.createElement("small");
  status.textContent=utc(a);
  button.append(status);
  button.onclick=()=>jump(index);
  ui("list").append(button);
  return {id,name,lon,lat,k,start,a,b,pass,point,marker,button,status,history:events.filter(e=>e.id===id)};
});
function utc(t){
  const seconds=39600+Math.floor(t/10);
  return [Math.floor(seconds/3600),Math.floor(seconds/60)%60,seconds%60].map(x=>String(x).padStart(2,"0")).join(":")+"."+Math.floor(t%10);
}
let tick=1,playing=true,mode="all",lon=103,lat=26,zoom=1,selected=-1;
let width,height,scale;
function resize(){
  width=stage.clientWidth;
  height=stage.clientHeight;
  renderer.setSize(width,height);
}
new ResizeObserver(resize).observe(stage);
resize();
function view(name){
  mode=name;
  zoom=1;
  for(const key of ["all","closeup","follow"])ui(key).classList.toggle("on",key===mode);
  if(name==="all"){lon=103;lat=26;}
  if(name==="closeup"){lon=84;lat=20;}
}
for(const key of ["all","closeup","follow"])ui(key).onclick=()=>view(key);
view("all");
function jump(i){
  selected=(i+cities.length)%cities.length;
  const h=cities[selected].history;
  tick=(h[completed(h,tick)]||h[0]).start;
  if(tick>limit())tick=h[0].start;
  if(mode==="closeup")view("follow");
}
ui("prev").onclick=()=>jump(selected-1);
ui("next").onclick=()=>jump(selected+1);
function play(value){
  playing=value;
  ui("play").textContent=value?"Пауза":"Пуск";
}
ui("play").onclick=()=>{if(tick>=limit())tick=0;play(!playing);};
ui("seek").oninput=e=>{tick=+e.target.value;play(false);};
for(const option of ui("speed").options){
  option.value=option.textContent;
  option.textContent+="×";
}
const canvas=renderer.domElement;
canvas.onpointerdown=e=>canvas.setPointerCapture(e.pointerId);
canvas.onpointermove=e=>{
  if(!canvas.hasPointerCapture(e.pointerId))return;
  if(mode==="follow"){
    const oldLon=lon,oldLat=lat;
    view("closeup");lon=oldLon;lat=oldLat;
  }
  lon-=e.movementX*.32/zoom;
  lat=Math.max(-88,Math.min(88,lat+e.movementY*.32/zoom));
};
canvas.onwheel=e=>{
  e.preventDefault();
  zoom=THREE.MathUtils.clamp(zoom*Math.exp(-e.deltaY*.001),.55,9);
};
function frame(t){
  let low=0,high=frames42.length-1;
  while(high-low>1){
    const mid=(low+high)>>1;
    if(frames42[mid][0]<=t)low=mid;else high=mid;
  }
  const a=frames42[low],b=frames42[high];
  const f=(t-a[0])/(b[0]-a[0]);
  return a.map((x,i)=>i>=41?(f<.5?x:b[i]):x+(b[i]-x)*f);
}
function positionLabel(el,p,text,offset){
  const screen=p.clone().project(camera);
  const proj=p.dot(camera.position.clone().normalize());
  el.hidden=Math.abs(screen.x)>.98||Math.abs(screen.y)>.96||(proj<0&&p.lengthSq()-proj*proj<1);
  el.style.left=(screen.x+1)*width/2+"px";
  el.style.top=(1-screen.y)*height/2-offset+"px";
  el.textContent=text;
}
function updateVehicle(v,k,row,active,holding){
  const base=1+10*k;
  const vector=i=>new V(row[base+i],row[base+i+2],-row[base+i+1]);
  const r=vector(0),z=vector(3).normalize(),x=vector(6).normalize();
  const y=new V().crossVectors(z,x).normalize();
  x.crossVectors(y,z);
  v.body.position.copy(r);
  v.body.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x,y,z));
  v.body.scale.setScalar(27*scale);
  positionLabel(v.label,r,names[k]+" · "+row[base+9].toFixed(1)+"%",49);
  v.beam.visible=active;
  v.spot.visible=false;
  if(!active)return;
  const hit=new THREE.Ray(r,z).intersectSphere(new THREE.Sphere(new V(),1),new V());
  const end=hit||r.clone().addScaledVector(z,12);
  v.beam.geometry.setFromPoints([r,end]);
  v.beam.material.color.setHex(holding?0x63ffe1:0xffb345);
  if(hit){
    v.spot.visible=true;
    v.spot.position.copy(hit);
    v.spot.scale.setScalar(5*scale);
  }
}
const endTick=events.at(-1).b;
const limit=()=>ui("skip").checked?events[39].b:468000;
ui("skip").onchange=()=>{ui("seek").max=limit();tick=Math.min(tick,limit());};
ui("skip").onchange();
let previous=performance.now();
function render(now){
  const elapsed=Math.min(.25,(now-previous)/1000);
  previous=now;
  if(playing){
    tick=Math.min(limit(),tick+elapsed*10*Number(ui("speed").value));

    if(tick===limit())play(false);
  }
  const live=timelines.map(list=>list[completed(list,Math.floor(tick)-1)]).filter(e=>e&&e.start<=tick);
  const city=cities.find(c=>c===cities[selected]&&live.some(e=>e.id===c.id)) ||
    cities.find(c=>c.id===live[0]?.id) || cities[selected] || cities[0];
  const active=live.length>0;
  if(selected!==cities.indexOf(city)){
    selected=cities.indexOf(city);
    city.button.scrollIntoView({block:"nearest"});
  }
  if(mode==="follow"){lon=city.lon;lat=city.lat;}
  scale=(mode==="all"?Math.max(14.3/width,8.5/height):Math.max(2.4/width,2.52/height))/zoom;
  const center=mode==="all"?new V(0,-.7,0):new V();
  camera.position.copy(direction(lon,lat)).multiplyScalar(20).add(center);
  camera.lookAt(center);
  camera.right=width*scale/2;camera.left=-camera.right;
  camera.top=height*scale/2;camera.bottom=-camera.top;
  camera.updateProjectionMatrix();camera.updateMatrixWorld();
  light.position.copy(camera.position).add(new V(-6,10,3));
  const row=frame(tick);
  vehicles.forEach((v,k)=>{
    const task=live.find(c=>c.k===k);
    updateVehicle(v,k,row,!!task,task && tick>=task.a);
  });
  let done=0;
  for(const c of cities){
    const passed=c.pass&&tick>=c.b;
    if(passed)done++;
    const current=live.some(e=>e.id===c.id);
    c.marker.material.color.setHex(current?0xffbe55:passed?0x42ebbf:0xc2dcff);
    c.marker.scale.setScalar((current?5:mode==="all"?1.8:3.3)*scale);
    c.button.classList.toggle("current",current);
    c.button.classList.toggle("passed",!!passed);
    c.status.textContent=passed?"× "+completed(c.history,tick):utc(c.a);
  }
  if(active)positionLabel(cityLabel,city.point,city.name,10);else cityLabel.hidden=true;
  ui("detail").textContent=live.length?live.slice().sort((a,b)=>a.k-b.k).map(c=>{
    const e=row[41+c.k],dist=e<0?"вне диска":e.toFixed(2)+" км";
    return names[c.k]+" · "+c.name+" · "+(tick>=c.a?"Съёмка":"Разворот")+" · "+dist;
  }).join("\n"):"Нет активных зачётных интервалов";
  ui("clock").textContent=utc(tick)+" UTC";
  ui("done").textContent=done+" / 40";
  const n=completed(events,tick);
  ui("visits").textContent=n.toLocaleString("ru-RU")+" наведений · "+(n-done).toLocaleString("ru-RU")+" повторов";
  ui("seek").value=tick;
  renderer.render(scene,camera);
  requestAnimationFrame(render);
}
requestAnimationFrame(render);
