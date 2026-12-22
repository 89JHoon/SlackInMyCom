const fs=require('fs'),assert=require('assert')
const src=fs.readFileSync(require('path').join(__dirname,'SlackInMyCom.html'),'utf8').split('<script>')[1].split('</script>')[0]
class Element{style={};setAttribute(){} scrollIntoView(){} value='';children=[];append(...nodes){this.children.push(...nodes)} add(){} replaceChildren(){this.children=[];this.value=''} querySelector(){return this} focus(){}}
const all={},document={getElementById:id=>all[id]??=new Element(),createElement:()=>new Element()},Option=class{}
let saved=null; const confirm=()=>true,localStorage={getItem:()=>saved,setItem:(k,v)=>saved=v,removeItem:()=>saved=null};eval(src+`
;(async()=>{
el('sample').onclick();assert.equal(data.size,4)
el('channel').value='개발';el('q').value='발표';render();assert(el('count').textContent.includes('1건 /'))
const m={url:'https://example.org/1',author:'A',sent:'2026-12-21',channel:'test',body:'hello'}
const file=items=>({text:async()=>JSON.stringify(items)})
const input=el('file')
input.files=[file([m]),file([{...m,body:'new'}])];await input.onchange()
assert.equal(data.size,1);assert.equal(data.get(m.url).body,'new')
input.files=[file([m,{}])];await input.onchange();assert.equal(data.get(m.url).body,'new')
el('keep').onclick();assert(saved);el('clear').onclick();assert.equal(data.size,0);el('restore').onclick();assert.equal(data.size,1);el('forget').onclick();assert.equal(saved,null);el('clear').onclick();el('sample').onclick()
el('q').value='발표';el('channels').children[2].onclick()
assert.equal(el('title').textContent,'대화 · # 개발')
assert.equal(el('list').children.length,2)
assert.equal(el('list').children[1].children[1].children[0].textContent,'수진')
data.clear()
for(let i=0;i<61;i++)data.set(i,{...m,sent:'2026-12-21T10:'+String(i).padStart(2,'0'),body:String(i)})
reset();assert.equal(el('list').children.length,51)
assert.equal(el('list').children[1].children[1].children[3].textContent,'11')
el('more').onclick()
assert.equal(el('list').children.length,62)
assert.equal(el('list').children[1].children[1].children[3].textContent,'0')
el('clear').onclick();el('sample').onclick()
function findButton(root,label){
 if(root.onclick&&root.textContent===label)return root
 for(const n of root.children){const found=findButton(n,label);if(found)return found}
}
const click=label=>findButton(el('list'),label).onclick()
click('답글 1개 보기')
assert(expanded.has('demo2'))
click('답글 1개 접기')
el('files').onclick();assert.equal(el('list').children.length,2)
click('☆ 즐겨찾기')
el('stars').onclick();assert.equal(el('list').children.length,2)
click('목록에서 제외');assert.equal(data.get('demo2').files.length,0)
el('clear').onclick()
const parent={...m,files:[{name:'회의.pdf',url:'https://files.slack.com/files-pri/T1/a.pdf'}]}
const reply={...m,url:m.url+'2',parentUrl:m.url,body:'답변',starred:true}
input.files=[file([reply,parent])];await input.onchange()
assert.equal(data.get(m.url).files[0].url,parent.files[0].url)
assert.equal(fileLink('https://files.slack.com.evil.test/a'),'')
assert.equal(fileLink('https://files.slack.com/a?token=test'),'')
el('keep').onclick();el('clear').onclick();el('restore').onclick()
assert.equal(data.get(reply.url).parentUrl,m.url);assert(data.get(reply.url).starred)
click('답글 1개 보기')
el('q').value='답변';render();assert.equal(el('list').children.length,2)
el('q').value='회의.pdf';render();assert.equal(el('list').children.length,2)
const disk=new Map()
fileDB={transaction(){
 const tx={objectStore:()=>({
  put:(file,key)=>({result:disk.set(key,file)}),
  delete:key=>({result:disk.delete(key)}),
  clear:()=>({result:disk.clear()})
 })}
 queueMicrotask(()=>tx.oncomplete())
 return tx
}}
const key=fileKey(parent,parent.files[0])
assert.notEqual(key,fileKey({...parent,url:'https://example.org/another'},parent.files[0]))
await editCopy(key,{name:'회의.pdf'})
assert(localCopies.has(key)&&disk.has(key))
assert(findButton(el('list'),'사본 내려받기'))
el('keep').onclick()
assert(disk.has(key))
await editCopy(key,null)
assert(!disk.has(key)&&!localCopies.has(key))
await editCopy(key,{name:'회의.pdf'})
await el('purge').onclick()
assert.equal(disk.size,0)
assert.equal(localCopies.size,0)
console.log('PASS')
})()`)
