const fs = require('node:fs')
const {execFileSync} = require('node:child_process')
process.chdir(__dirname)
fs.mkdirSync('assets',{recursive:true})
const diagrams = [...fs.readFileSync('../docs/ARCHITECTURE.md','utf8').matchAll(/```mermaid\n([\s\S]*?)```/g)]
if(diagrams.length!==2) throw Error('Expected two architecture diagrams')
fs.writeFileSync('assets/config.json',JSON.stringify({layout:'dagre',theme:'base',themeVariables:{
  primaryColor:'#f4eff9',primaryTextColor:'#2b0f45',primaryBorderColor:'#5b2a86',lineColor:'#5b2a86',
  edgeLabelBackground:'#fff2e7',fontFamily:'Arial',fontSize:'22px'
},flowchart:{nodeSpacing:18,rankSpacing:14,padding:5,wrappingWidth:580,curve:'linear'}}))
for(const [i,match] of diagrams.entries()){
  const base='assets/'+['flow','retrieval'][i]
  fs.writeFileSync(base+'.mmd',match[1])
  execFileSync('node_modules/.bin/mmdc',['-i',base+'.mmd','-o',base+'.png','-c','assets/config.json','--size','1800','-s','2'],{
    env:{...process.env,PUPPETEER_EXECUTABLE_PATH:process.env.PUPPETEER_EXECUTABLE_PATH||'/usr/bin/google-chrome'},stdio:'inherit'})
}
