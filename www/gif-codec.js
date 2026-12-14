/* Offline GIF87a/GIF89a reader and writer. No external dependencies. */
(function(root){
'use strict';
function decodeLzw(data,min,expected){
 if(min<2||min>8)throw Error('Некорректный LZW в GIF');
 const clear=1<<min,end=clear+1, prefix=new Int16Array(4096),suffix=new Uint8Array(4096),stack=new Uint8Array(4097),out=new Uint8Array(expected);
 let size=min+1,next=end+1,prev=-1,first=0,pos=0,bit=0;
 function read(){if(bit+size>data.length*8)return -1;let i=bit>>3,v=(data[i]|(data[i+1]||0)<<8|(data[i+2]||0)<<16)>>(bit&7);bit+=size;return v&((1<<size)-1)}
 while(pos<expected){let code=read();if(code<0||code===end)break;if(code===clear){size=min+1;next=end+1;prev=-1;continue}let cur=code,top=0;if(cur===next&&prev>=0){stack[top++]=first;cur=prev}else if(cur>=next)throw Error('Повреждённые данные GIF');
 while(cur>=clear){if(cur>=next||top>=4096)throw Error('Повреждённый словарь GIF');stack[top++]=suffix[cur];cur=prefix[cur]}
 first=cur;stack[top++]=first;while(top&&pos<expected)out[pos++]=stack[--top];
 if(prev>=0&&next<4096){prefix[next]=prev;suffix[next++]=first;if(next===(1<<size)&&size<12)size++}prev=code;
 }
 if(pos!==expected)throw Error('GIF содержит неполный кадр');return out;
}
function parseGif(buffer){
 const b=new Uint8Array(buffer);let p=0;const byte=()=>{if(p>=b.length)throw Error('GIF обрезан');return b[p++]};const word=()=>byte()|byte()<<8;const take=n=>{if(p+n>b.length)throw Error('GIF обрезан');let a=b.subarray(p,p+n);p+=n;return a};const text=n=>String.fromCharCode(...take(n));
 if(!['GIF87a','GIF89a'].includes(text(6)))throw Error('Неверный формат GIF');const width=word(),height=word(),flags=byte(),bg=byte();byte();if(!width||!height||width*height>16000000)throw Error('Слишком большое разрешение GIF');
 const palette=f=>take(3*(2<<(f&7)));const global=flags&128?palette(flags):null;
 function blocks(){let chunks=[],len=0,n;while((n=byte())){chunks.push(take(n));len+=n}let a=new Uint8Array(len),i=0;for(let c of chunks){a.set(c,i);i+=c.length}return a}
 const frames=[];let gce={},duration=0,loop=0,finished=false;
 while(p<b.length){let tag=byte();if(tag===59){finished=true;break}if(tag===33){let label=byte();if(label===249){if(byte()!==4)throw Error('Некорректный GIF');let f=byte(),delay=word(),transparent=byte();if(byte()!==0)throw Error('Некорректный GIF');gce={disposal:(f>>2)&7,delay:delay===0?100:Math.max(20,delay*10),transparent:f&1?transparent:-1}}else if(label===255){let n=byte(),id=text(n),a=blocks();if((id==='NETSCAPE2.0'||id==='ANIMEXTS1.0')&&a.length>=3&&a[0]===1)loop=a[1]|a[2]<<8}else {blocks();if(label===1)gce={}}continue}
 if(tag!==44)throw Error('Неизвестный блок GIF');let x=word(),y=word(),w=word(),h=word(),f=byte();if(!w||!h||w*h>16000000||x+w>width||y+h>height)throw Error('Некорректный размер кадра GIF');let colors=f&128?palette(f):global;if(!colors)throw Error('GIF без палитры');let min=byte(),data=blocks();let frame={x,y,w,h,colors,min,data,interlace:!!(f&64),disposal:0,delay:100,transparent:-1,...gce,start:duration};duration+=frame.delay;frames.push(frame);gce={};if(frames.length>10000)throw Error('GIF содержит больше 10000 кадров');
 }
 if(!finished||!frames.length)throw Error('GIF не содержит полных кадров');return {width,height,bg,global,frames,duration,loop};
}
function gifPlayer(gif){
 const canvas=document.createElement('canvas');canvas.width=gif.width;canvas.height=gif.height;const ctx=canvas.getContext('2d',{willReadFrequently:true});let index=-1,restore=null;
 function clearRect(f){ctx.clearRect(f.x,f.y,f.w,f.h);if(gif.global&&gif.bg*3+2<gif.global.length&&f.transparent!==gif.bg&&f.transparent<0){const p=gif.bg*3;ctx.fillStyle=`rgb(${gif.global[p]},${gif.global[p+1]},${gif.global[p+2]})`;ctx.fillRect(f.x,f.y,f.w,f.h)}}
 function reset(){ctx.clearRect(0,0,canvas.width,canvas.height);clearRect({...gif.frames[0],x:0,y:0,w:canvas.width,h:canvas.height});index=-1;restore=null}
 function advance(){if(index>=0){const prev=gif.frames[index];if(prev.disposal===2)clearRect(prev);else if(prev.disposal===3&&restore)ctx.putImageData(restore,prev.x,prev.y)}const f=gif.frames[++index];restore=f.disposal===3?ctx.getImageData(f.x,f.y,f.w,f.h):null;const idx=decodeLzw(f.data,f.min,f.w*f.h),image=ctx.getImageData(f.x,f.y,f.w,f.h),rgba=image.data;let i=0;
 function row(y){for(let x=0;x<f.w;x++){let v=idx[i++];if(v===f.transparent)continue;let j=(y*f.w+x)*4,k=v*3;if(k+2>=f.colors.length)throw Error('Некорректный цвет GIF');rgba[j]=f.colors[k];rgba[j+1]=f.colors[k+1];rgba[j+2]=f.colors[k+2];rgba[j+3]=255}}
 if(f.interlace){for(let [start,step] of [[0,8],[4,8],[2,4],[1,2]])for(let y=start;y<f.h;y+=step)row(y)}else for(let y=0;y<f.h;y++)row(y);ctx.putImageData(image,f.x,f.y)}
 function draw(i){if(i<index)reset();while(index<i)advance();return canvas}reset();return {canvas,draw,reset};
}
function gifEncoder(w,h,gray=false){
 if(w<1||h<1||w>65535||h>65535)throw Error('Некорректный размер GIF');let parts=[],head=[];let word=(a,n)=>a.push(n&255,n>>8&255);let str=(a,t)=>a.push(...Array.from(t,c=>c.charCodeAt(0)));str(head,'GIF89a');word(head,w);word(head,h);head.push(247,0,0);
 for(let i=0;i<256;i++)head.push(...(gray?[i,i,i]:[Math.round((i>>5)*255/7),Math.round((i>>2&7)*255/7),Math.round((i&3)*255/3)]));head.push(33,255,11);str(head,'NETSCAPE2.0');head.push(3,1,0,0,0);parts.push(Uint8Array.from(head));let total=head.length,count=0;
 return {add(data,delay){if(data.length!==w*h*4)throw Error('Некорректный кадр GIF');let a=[33,249,4,4];word(a,Math.max(2,Math.min(65535,Math.round(delay))));a.push(0,0,44,0,0,0,0);word(a,w);word(a,h);a.push(0,8);
 // Fixed nine-bit codes, clear before dictionary reaches the ten-bit boundary.
 let bytes=[],bits=0,n=0,dict=new Map(),next=258;function code(c){bits|=c<<n;n+=9;while(n>=8){bytes.push(bits&255);bits>>>=8;n-=8}}function color(i){return gray?Math.round(.2126*data[i]+.7152*data[i+1]+.0722*data[i+2]):(data[i]&224)|((data[i+1]&224)>>3)|(data[i+2]>>6)}
 code(256);let prefix=color(0);for(let i=4;i<data.length;i+=4){let v=color(i),key=prefix*256+v,found=dict.get(key);if(found!==undefined){prefix=found;continue}code(prefix);if(next<510)dict.set(key,next++);else{code(256);dict.clear();next=258}prefix=v}code(prefix);code(257);if(n)bytes.push(bits&255);
 for(let i=0;i<bytes.length;i+=255){let b=bytes.slice(i,i+255);a.push(b.length,...b)}a.push(0);total+=a.length;if(total>100*1024*1024)throw Error('GIF больше 100 МБ. Уменьшите размер, FPS или длительность.');parts.push(Uint8Array.from(a));count++},finish(){if(!count)throw Error('Нет кадров для GIF');return new Blob([...parts,Uint8Array.of(59)],{type:'image/gif'})}};
}
 root.GifCodec={parseGif,gifPlayer,gifEncoder,decodeLzw};
})(globalThis);
