'use strict';
const el=id=>document.getElementById(id), board=el('canvas');
const materials=[
 ['靛墨','Ink block','<path fill="#284758" d="M-61-42l81-8 33 19-4 70-102 6-11-36z"/>'
 +Array.from({length:18},(_,i)=>'<path d="M'+(-54+i*6)+' '+(-31+i%4*2)+'q-4 17 -2 '+(30+i%5*7)+'" stroke="#e2ddc9" stroke-width="'+(i%3+1)+'" fill="none"/>').join('')],
 ['撕纸','Torn ochre','<path fill="#c69039" d="M-64 28l8-17 9-4 1-10 12-5 4-12 15-6 6-10 13 2 12-9 13 3 8-7 17 3-9 25-2 18-8 9 1 12-16 2-9 8-15-2-12 7-17-3-10 4z"/><path fill="#ecd49c" d="m-64 28 9 3 10-4 17 3 12-7 15 2 9-8 16-2-1-4-16 3-9 7-15-2-12 7-16-3-11 5z"/>'],
 ['叶拓','Leaf rubbing','<path fill="#496249" d="M-57 43Q-59-25 49-46Q47 27-57 43Z"/><g stroke="#dfd8af" fill="none"><path d="M-63 49Q-11 7 45-41" stroke-width="3"/>'
 +Array.from({length:7},(_,i)=>'<path d="M'+(-48+i*13)+' '+(35-i*10.6)+'q-4-10 0-'+(13+Math.sin(i/2)*13)+'m0 '+(13+Math.sin(i/2)*13)+'q10 1 20-3"/>').join('')+'</g>'],
 ['弧印','Clay arc','<g fill="none" stroke="#a54a37">'+Array.from({length:6},(_,i)=>'<path stroke-width="'+(4+i%2)+'" d="M'+(-62+i*8)+' 37Q'+(-56+i*7)+' '+(-64+i*7)+' 58 '+(-32+i*7)+'"/>').join('')+'</g>']
];
let pieces=[],selected=-1,pending=-1,opened=false,framed=false,history=[];
const paper='<rect width="640" height="480" fill="#faf5e6"/>';
let fold=null;
function mark(p,attributes){
 const flip=p.flipped?' scale(-1 1)':'';
 return '<g '+attributes+' opacity="'+(p.ink??1)+'" transform="translate('+p.x+' '+p.y+') rotate('+p.r+') scale('+p.s+')'+flip+'">'+materials[p.kind][2]+'</g>';
}
function reflected(){
 const source=pieces[selected];
 return {...source,x:2*fold.line-source.x,r:-source.r,flipped:!source.flipped,ink:fold.light ? 0.45 : 1};
}
function proof(){
 if(!fold)return '';
 return '<g pointer-events="none" data-proof=""><g opacity=".65">'+mark(reflected(),'')+'</g><path d="M'+fold.line+' 0v480" fill="none" stroke="#655a49" stroke-width="2" stroke-dasharray="5 5"/></g>';
}
function artwork(){return paper+pieces.map((p,i)=>mark(p,'data-piece="'+i+'"')).join('')+(framed?'<rect x="5" y="5" width="630" height="470" fill="none" stroke="#313730" stroke-width="10"/><rect x="15" y="15" width="610" height="450" fill="none" stroke="#bb955a" stroke-width="2"/>':'')}
function remember(){history.push(JSON.stringify([pieces,selected,framed]))}
function render(){
 const p=pieces[selected];board.innerHTML=artwork()+proof()+(!fold&&!framed&&pending<0&&p?'<rect pointer-events="none" transform="translate('+p.x+' '+p.y+') rotate('+p.r+') scale('+p.s+')" x="-66" y="-52" width="132" height="104" fill="none" stroke="#766951" stroke-dasharray="4 5"/>':'');
 el('hint').hidden=pieces.length>0;el('hint').innerHTML=opened?'轻点纸面，放下第一件材料。<small>Tap the sheet to place your first piece.</small>':'拆开纸封，开始拼贴。<small>Open the packet to start your collage.</small>';
 el('center').disabled=pending<0||framed;el('cycle').disabled=!pieces.length||framed;el('undo').disabled=!history.length;el('frame').disabled=!pieces.length;el('frame').innerHTML=framed?'继续编辑<small>Edit collage</small>':'装框<small>Frame</small>';el('save').hidden=!framed;el('adjust').hidden=!p||framed||pending>=0;
 [...el('material-tray').children].forEach((b,i)=>{b.disabled=framed;b.setAttribute('aria-pressed',Number(b.dataset.material)===pending)});
 el('status').textContent=framed?'已装框 / Framed':pending>=0?materials[pending][0]+' · 点纸面或居中 / Tap sheet or centre':p?'已选 / Selected · '+materials[p.kind].slice(0,2).join(' / '):'';
 el('fold').hidden=!p||framed||pending>=0||!!fold;
 el('fold-tools').hidden=!fold;
 if(fold){
  el('adjust').hidden=true;
  for(const id of ['cycle','undo','frame'])el(id).disabled=true;
  for(const button of el('material-tray').children)button.disabled=true;
  el('fold-left').disabled=fold.line<=fold.min;
  el('fold-right').disabled=fold.line>=fold.max;
  el('ink').setAttribute('aria-pressed',String(fold.light));
  el('status').textContent='试印 · 折线 / Proof · Fold '+Math.round(fold.line/640*100)+'%';
 }
}
el('fold').onclick=()=>{
 const x=pieces[selected].x;
 fold={line:x+(x<320?64:-64),min:x/2,max:(640+x)/2,light:false};
 render();el('press').focus();
};
function shiftFold(step){
 fold.line=Math.max(fold.min,Math.min(fold.max,fold.line+step));
 render();
}
el('fold-left').onclick=()=>shiftFold(-16);
el('fold-right').onclick=()=>shiftFold(16);
el('ink').onclick=()=>{fold.light=!fold.light;render()};
function endProof(){fold=null;render();el('fold').focus({preventScroll:true})}
el('lift').onclick=endProof;
el('press').onclick=()=>{remember();pieces.push(reflected());selected=pieces.length-1;endProof()};
document.addEventListener('keydown',e=>{if(fold&&e.key==='Escape'){e.preventDefault();endProof()}});
el('open-box').onclick=()=>{opened=true;el('open-box').hidden=true;const order=materials.map((_,i)=>i);for(let i=order.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[order[i],order[j]]=[order[j],order[i]]}order.forEach(i=>{const [zh,en,art]=materials[i];const b=document.createElement('button');b.dataset.material=String(i);b.innerHTML='<svg aria-hidden="true" viewBox="-82 -55 164 110">'+art+'</svg>'+zh+'<small>'+en+'</small>';b.onclick=()=>{pending=i;render();board.focus({preventScroll:true})};el('material-tray').append(b)});pending=order[0];render();board.focus({preventScroll:true})};
function place(x,y){if(pending<0||framed)return;remember();pieces.push({kind:pending,x,y,r:0,s:1});selected=pieces.length-1;pending=-1;render()}
board.onclick=e=>{if(framed||fold)return;if(pending>=0){const pt=new DOMPoint(e.clientX,e.clientY).matrixTransform(board.getScreenCTM().inverse());place(Math.round(pt.x),Math.round(pt.y))}else{const g=e.target.closest('[data-piece]');if(g){selected=Number(g.dataset.piece);render()}}};
el('center').onclick=()=>place(320,240);el('cycle').onclick=()=>{pending=-1;selected=(selected+1)%pieces.length;render()};
function change(key,delta){const p=pieces[selected];if(!p||framed||pending>=0)return;const ranges={x:[0,640],y:[0,480],r:[-Infinity,Infinity],s:[.3,3]};const [lo,hi]=ranges[key],v=Math.max(lo,Math.min(hi,Math.round((p[key]+delta)*10)/10));if(v!==p[key]){remember();p[key]=v;render()}}
const controls=[['←','左 / Left','x',-8],['↑','上 / Up','y',-8],['↓','下 / Down','y',8],['→','右 / Right','x',8],['↶','左转 / Rotate left','r',-15],['↷','右转 / Rotate right','r',15],['−','缩小 / Smaller','s',-.1],['＋','放大 / Larger','s',.1]];
controls.forEach(([symbol,label,key,v],i)=>{const b=document.createElement('button');b.textContent=symbol;b.title=label;b.setAttribute('aria-label',label);b.onclick=()=>change(key,v);el(i<4?'moves':'shape').append(b)});
board.onkeydown=e=>{if(fold)return;const i=['ArrowLeft','ArrowUp','ArrowDown','ArrowRight'].indexOf(e.key);if(i>=0){e.preventDefault();change(...controls[i].slice(2))}else if(e.key==='Enter'||e.key===' '){e.preventDefault();place(320,240)}};
el('undo').onclick=()=>{if(history.length){[pieces,selected,framed]=JSON.parse(history.pop());pending=pieces.length?-1:Number(el('material-tray').firstElementChild?.dataset.material??0);render()}};
el('frame').onclick=()=>{remember();framed=!framed;pending=-1;render()};
el('save').onclick=async()=>{const url=URL.createObjectURL(new Blob(['<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1200" viewBox="0 0 640 480">'+artwork()+'</svg>'],{type:'image/svg+xml'}));try{const img=new Image();img.src=url;await img.decode();const c=document.createElement('canvas');c.width=1600;c.height=1200;c.getContext('2d').drawImage(img,0,0);const blob=await new Promise(resolve=>c.toBlob(resolve,'image/png'));const link=document.createElement('a');link.href=URL.createObjectURL(blob);link.download=(
'paper-collage.png' /* check-links:ignore: local canvas download */
);document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(link.href),60000)}catch{el('status').textContent='导出失败，请重试 / Export failed. Try again.'}finally{URL.revokeObjectURL(url)}};
render();
