const {chromium}=require('playwright'),fs=require('fs');const [,,mode,arg]=process.argv;const D=__dirname;
(async()=>{const b=await chromium.launch({args:['--allow-file-access-from-files']});const V=mode[0]=='v',vp=V?{width:1080,height:1920}:{width:1920,height:1080};
const ouvrir=async()=>{const p=await b.newPage({viewport:vp});p.on('pageerror',e=>console.log('ERR',e.message));await p.goto('file://'+D+'/film.html'+(V?'?v':''));await p.waitForFunction('window.pret');for(const f of ['700 40px "Space Grotesk"','600 40px "DM Sans"'])if(!await p.evaluate(f=>document.fonts.check(f),f))console.log('police absente');return p};
if(arg){const p=await ouvrir();for(const t of arg.split(',')){await p.evaluate(t=>seek(t),+t);await p.screenshot({path:`${D}/e_${mode}_${t}.jpg`,type:'jpeg',quality:80})}}
else{const N=844,d=D+'/f_'+mode;fs.rmSync(d,{recursive:true,force:true});fs.mkdirSync(d);await Promise.all([0,1,2,3].map(async k=>{const p=await ouvrir();for(let i=k;i<N;i+=4){await p.evaluate(t=>seek(t),i/30);await p.screenshot({path:`${d}/${String(i).padStart(4,'0')}.jpg`,type:'jpeg',quality:94})}}))}
await b.close()})()
