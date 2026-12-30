const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),path=require('path')
;(async()=>{
const b=await chromium.launch({channel:'chrome',headless:true})
try{
const ctx=await b.newContext({viewport:{width:1280,height:720}})
// Intercept the popup locally. No ChatGPT or Slack account required.
await ctx.route('https://chatgpt.com/**',r=>r.fulfill({body:'<textarea></textarea>',contentType:'text/html'}))
const p=await ctx.newPage()
p.setDefaultTimeout(12000)
p.on('pageerror',e=>console.log('ERROR',e.message))
await p.goto(require('url').pathToFileURL(path.join(__dirname,'SlackInMyCom.html')).href)
const click=id=>p.locator('#'+id).click()
await click('gptStart')
await p.fill('#gptName','개발')
console.log('visible',await p.locator('#gptGo').boundingBox(),await p.locator('#gptBox').evaluate(e=>[e.scrollHeight,e.clientHeight]))
const popup=p.waitForEvent('popup')
await click('gptGo')
const tab=await popup
await tab.locator('textarea').press('ControlOrMeta+v')
console.log('paste', (await tab.locator('textarea').inputValue()).length,await p.innerText('#gptSent'))
await tab.close()
const msg={channel:'개발',sent:(await p.inputValue('#gptTo'))+'T00:00:00+09:00',url:'https://example.slack.com/archives/C123/p1234',body:'가상 메시지',author:'예시'}
const packet={complete:true,messages:[msg]}
const download=p.waitForEvent('download')
await p.evaluate(doc=>{let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(doc)]));a.download='sample.json';a.click()},packet)
const file=await download
await p.locator('#gptBox').drop({files:{name:file.suggestedFilename(),mimeType:'application/json',buffer:require('fs').readFileSync(await file.path())}})
await click('gptApply')
await p.waitForSelector('#gptBox',{state:'hidden'})
console.log('manual saved')
await p.reload()
await click('gptStart')
await p.waitForSelector('#gptBox')
assert.equal(await p.inputValue('#gptName'),'개발')
const fs=require('fs'),dir=fs.mkdtempSync(path.join(process.env.RUNNER_WORKSPACE||require('os').tmpdir(),'simc-qa-'))
try{
// Substitute only the OS chooser. Chrome grants a real temporary directory handle.
await p.evaluate(()=>{
 window.addEventListener('drop',e=>{e.preventDefault();e.stopPropagation();window.folder=e.dataTransfer.items[0].getAsFileSystemHandle()},true)
 window.ondragover=e=>e.preventDefault()
 window.showDirectoryPicker=()=>window.folder
})
const cdp=await ctx.newCDPSession(p)
for(const type of ['dragEnter','dragOver','drop'])await cdp.send('Input.dispatchDragEvent',{type,x:10,y:10,data:{items:[],files:[dir],dragOperationsMask:1}})
const kind=await p.evaluate(async()=> (await window.folder)?.kind)
assert.equal(kind,'directory','Chrome did not provide a directory handle')
await click('inboxPick')
await p.waitForFunction(()=>!!inboxFolder||!!el('gptResult').textContent)
assert(await p.evaluate(()=>!!inboxFolder),await p.innerText('#gptResult'))
await p.waitForFunction(async()=>!!await storeOp('readonly',s=>s.get(inboxKey),['archive']))
await p.reload()
await click('gptStart')
await p.waitForSelector('#gptBox')
assert(await p.evaluate(()=>!!inboxFolder))
const next=p.waitForEvent('popup')
await click('gptGo')
const chat=await next
await chat.locator('textarea').press('ControlOrMeta+v')
const prompt=await chat.inputValue('textarea')
const ticket=await p.evaluate(()=>gptState.ticket)
assert(prompt.includes(ticket.name))
const bytes=Buffer.from('test attachment')
const name='SlackInMyCom-'+ticket.id+'-1.bin'
fs.writeFileSync(path.join(dir,ticket.name),JSON.stringify({requestId:ticket.id,complete:true,messages:[msg,{...msg,url:msg.url+'2',files:[{name:'테스트.pdf',size:bytes.length,downloadName:name,sha256:require('crypto').createHash('sha256').update(bytes).digest('hex')}]}]}))
await chat.close()
await p.waitForFunction(()=>el('gptResult').textContent.includes('별도 원본'),null,{timeout:10000})
fs.writeFileSync(path.join(dir,name),bytes)
await p.waitForSelector('#gptBox',{state:'hidden',timeout:10000})
console.log('PASS automatic',await p.evaluate(()=>[data.size,localCopies.size]))
assert.deepEqual(await p.evaluate(()=>[data.size,localCopies.size]),[2,1])
}finally{fs.rmSync(dir,{recursive:true,force:true})}
}finally{await b.close()}
})()
