import { build } from 'vite'
import react from '@vitejs/plugin-react'
import { readFile, writeFile, readdir } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const root=fileURLToPath(new URL('.',import.meta.url))
const outDir=path.join(root,'dist')
await build({configFile:false,root,mode:'continuity',envDir:false,publicDir:false,
  base:'./',plugins:[react()],build:{outDir,emptyOutDir:true,sourcemap:false,assetsInlineLimit:0}})
const files=['index.html',...(await readdir(path.join(outDir,'assets'))).sort().map(n=>'assets/'+n)]
const hash=createHash('sha256')
for(const f of files) hash.update(await readFile(path.join(outDir,f)))
const revision=hash.digest('hex').slice(0,16)
const worker=(await readFile(path.join(root,'worker.js'),'utf8')).replaceAll('\r\n','\n')
await writeFile(path.join(outDir,'offline.js'), worker.replace('__REVISION__',revision).replace('/*manifest*/[]',JSON.stringify(files)))
await writeFile(path.join(outDir,'.nojekyll'),'')
console.log('Recovery bundle',revision,files.length,'precache entries')
