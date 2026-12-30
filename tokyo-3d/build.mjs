// 使い方: node build.mjs   （three・earcut・esbuild の入った node_modules が、このフォルダか NODE_PATH に必要）
import fs from 'fs';import path from 'path';import {createRequire} from 'module';
const here=path.dirname(new URL(import.meta.url).pathname),mods=process.env.NODE_PATH||path.join(here,'node_modules');
const esbuild=createRequire(path.join(mods,'x.js'))('esbuild');
const r=await esbuild.build({entryPoints:[path.join(here,'src/main.js')],bundle:true,minify:true,write:false,format:'iife',target:'es2022',nodePaths:[mods],legalComments:'inline'});
const js=r.outputFiles[0].text.replace(/<\/script/g,'<\\/script'),data=fs.readFileSync(path.join(here,'data/tokyo.bin.gz')).toString('base64');
const h=fs.readFileSync(path.join(here,'src/app.html'),'utf8').replace('/*DATA*/',()=>data).replace('/*APP*/',()=>js);fs.writeFileSync(path.join(here,'index.html'),h);console.log('index.html',(h.length/1e6).toFixed(1),'MB');
