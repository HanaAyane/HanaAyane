// Run with Node.js. No third-party packages or network access.
const fs = require('node:fs')
const path = require('node:path')
const file = rel => path.resolve(__dirname, '..', rel)
const note = JSON.parse(fs.readFileSync(file('journal.json'), 'utf8'))
const escape = text => text.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
if (!/^\d{4}-\d\d-\d\d$/.test(note.date) || new Date(note.date).toISOString().slice(0,10)!==note.date) throw Error('日期应为 YYYY-MM-DD')
for (const key of ['line1', 'line2']) {
  const text = note[key]
  if (typeof text !== 'string' || !text.trim() || Array.from(text).length > 14 || /[\x00-\x1f]/.test(text)) throw Error(key + ' 需要 1 至 14 个字符')
}
const outputs = ['light','dark'].map(theme=>{
  const name=file('assets/readme/'+theme+'/journal.svg')
  let src=fs.readFileSync(name,'utf8')
  const title='最近在做 · '+note.date
  src=src.replace(/<title>[^<]*<\/title>/,()=>'<title>'+title+'</title>')
  for (const key of ['date','line1','line2']) {
    const data = key==='date'? note.date.replaceAll('-', ' . ') : escape(note[key])
    const tag = new RegExp('(<text[^>]*data-entry="'+key+'"[^>]*>)[^<]*(</text>)')
    if(!tag.test(src))throw Error('Missing field '+key)
    src=src.replace(tag,(_,open,close)=>open+data+close)
  }
  return {name,src}
})
for(const {name,src} of outputs) fs.writeFileSync(name,src)
console.log('Updated both journal SVGs.')
