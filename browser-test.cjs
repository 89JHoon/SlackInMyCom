let showDirectoryPicker;const fs=require('fs'),assert=require('assert')
const src=fs.readFileSync(require('path').join(__dirname,'SlackInMyCom.html'),'utf8').split('<script>')[1].split('</script>')[0]
class Element{style={};setAttribute(){} scrollIntoView(){} value='';children=[];append(...nodes){this.children.push(...nodes)} add(){} replaceChildren(){this.children=[];this.value=''} querySelector(){return this} focus(){} select(){this.selected=true}}
const all={},document={querySelector:()=>new Element(),getElementById:id=>all[id]??=new Element(),createElement:tag=>Object.assign(new Element(),{tag})},Option=class{}
let saved=null; const confirm=()=>true,localStorage={getItem:()=>saved,setItem:(k,v)=>saved=v,removeItem:()=>saved=null};eval(src+`
;(async()=>{
await ready
const dialog=el('gptBox')
dialog.showModal=()=>{dialog.open=true}
dialog.close=()=>{dialog.open=false;dialog.onclose()}
const first={url:'https://team.slack.com/archives/C44/p111',channel:'개발',body:'비공개내용예시',author:'테스트',sent:'2025-01-01T16:00:00Z',starred:true}
const nextMsg={...first,url:first.url+'2',body:'새 메시지',sent:'2025-01-02T23:59:59+09:00'}
saved=JSON.stringify([first])
await el('gptStart').onclick()
assert(dialog.open)
assert.equal(el('gptName').value,'개발')
assert.equal(el('gptFrom').value,'2025-01-02')
assert(el('gptText').value.includes(first.url))
assert(!el('gptText').value.includes(first.body))
el('gptPaste').onclick()
el('gptRaw').value=JSON.stringify({complete:false,messages:[nextMsg]})
el('gptRaw').oninput()
assert(el('gptApply').disabled)
el('gptRaw').value=JSON.stringify({complete:true,messages:[first,nextMsg]})
el('gptRaw').oninput()
assert(!el('gptApply').disabled)
el('gptFrom').oninput()
assert(el('gptApply').disabled)
el('gptFile').files=[new File([JSON.stringify([first,nextMsg])],'sample.json')]
await el('gptFile').onchange()
assert(el('gptResult').textContent.includes('중복 1건'))
await el('gptApply').onclick()
assert(!dialog.open)
assert.equal(JSON.parse(saved).length,2)
assert(data.get(first.url).starred)
assert.equal(el('channel').value,'개발')
await el('gptStart').onclick()
el('gptPaste').onclick()
el('gptRaw').value=JSON.stringify([nextMsg])
el('gptRaw').oninput()
assert(el('gptApply').disabled)
dialog.close()
let availableFile,reads=0
const autoFolder={name:'가상 결과',getFileHandle:async name=>{
 if(name!==availableFile?.name)throw new DOMException('missing','NotFoundError')
 reads++
 return {getFile:async()=>availableFile}
}}
showDirectoryPicker=async options=>{assert.equal(options.mode,'read');return autoFolder}
await el('gptStart').onclick()
await el('inboxPick').onclick()
const autoState=gptState
assert(el('gptText').value.includes(autoState.ticket.name))
const lastMsg={...nextMsg,url:nextMsg.url+'9',body:'자동 저장됨'}
const makeResult=(complete=true)=>new File([JSON.stringify({requestId:autoState.ticket.id,complete,messages:[first,lastMsg]})],autoState.ticket.name)
await startInbox()
const autoJob=autoState.job
el('gptFile').click=()=>{}
el('gptChoose').onclick()
assert.strictEqual(autoState.job,autoJob)
availableFile=makeResult(false)
await scanInbox(autoState,autoJob)
await scanInbox(autoState,autoJob)
assert.equal(JSON.parse(saved).length,2)
assert(el('gptResult').textContent.includes('보류'))
availableFile=makeResult()
await scanInbox(autoState,autoJob)
assert.equal(JSON.parse(saved).length,2)
await Promise.all([scanInbox(autoState,autoJob),scanInbox(autoState,autoJob)])
assert.equal(autoState.job,null)
assert.equal(JSON.parse(saved).length,3)
assert.equal(data.get(lastMsg.url).body,'자동 저장됨')
assert(!dialog.open)
await el('gptStart').onclick()
const cancelled=gptState
await startInbox()
const oldJob=cancelled.job
el('gptFrom').oninput()
assert.equal(cancelled.job,null)
assert.notEqual(cancelled.ticket.name,oldJob.ticket.name)
await startInbox()
const closedJob=cancelled.job
dialog.close()
assert.equal(cancelled.job,null)
const before=reads
await scanInbox(cancelled,closedJob)
assert.equal(reads,before)
await el('gptStart').onclick()
await el('inboxOff').onclick()
assert(!gptState.ticket&&!inboxFolder)
dialog.close()
showDirectoryPicker=undefined
data.clear();saved=null;reset()
el('sample').onclick();assert.equal(data.size,4)
el('channel').value='개발';el('q').value='발표';render();assert(el('count').textContent.includes('1건 /'))
const m={url:'https://example.org/1',author:'A',sent:'2026-12-21',channel:'test',body:'hello'}
const file=items=>({text:async()=>JSON.stringify(items)})
const input=el('file');el('policy').value='update'
input.files=[file([m]),file([{...m,body:'new'}])];await input.onchange()
assert.equal(data.size,1);assert.equal(data.get(m.url).body,'new')
input.files=[file([m,{}])];await input.onchange();assert.equal(data.get(m.url).body,'new')
await el('keep').onclick();assert(saved);el('clear').onclick();assert.equal(data.size,0);await el('restore').onclick();assert.equal(data.size,1);await el('forget').onclick();assert.equal(saved,null);el('clear').onclick();el('sample').onclick()
el('q').value='발표';el('channelList').children[1].onclick()
assert.equal(el('title').textContent,'대화 · # 개발')
assert.equal(el('list').children.length,2)
assert.equal(el('list').children[1].children[1].children[0].textContent,'수진')
data.clear()
for(let i=0;i<61;i++)data.set(i,{...m,sent:'2026-12-21T10:'+String(i).padStart(2,'0'),body:String(i)})
reset();assert.equal(el('list').children.length,51)
assert.equal(el('list').children[1].children[1].children[3].textContent,'11')
assert.equal(el('list').children[50].children[1].children[3].textContent,'60')
el('more').onclick()
assert.equal(el('list').children.length,62)
assert.equal(el('list').children[61].children[1].children[3].textContent,'60')
assert.equal(el('list').children[1].children[1].children[3].textContent,'0')
el('latest').onclick();assert.equal(el('list').children.length,51)
assert.equal(el('list').children[1].children[1].children[3].textContent,'11')
el('clear').onclick();el('sample').onclick()
function findButton(root,label){
 if(root.onclick&&root.textContent===label)return root
 for(const n of root.children||[]){const found=findButton(n,label);if(found)return found}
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
await el('keep').onclick();el('clear').onclick();await el('restore').onclick()
assert.equal(data.get(reply.url).parentUrl,m.url);assert(data.get(reply.url).starred)
click('답글 1개 보기')
el('q').value='답변';render();assert.equal(el('list').children.length,2)
el('q').value='회의.pdf';render();assert.equal(el('list').children.length,2)
const disk=new Map(), archiveDisk=new Map(), failureDisk=new Map()
let failCopyWrite=false
fileDB={transaction(names){
 const originals={archive:archiveDisk,copies:disk,imageFailures:failureDisk}
 const staged=Object.fromEntries(names.map(name=>[name,new Map(originals[name])]))
 let aborted=false
 const tx={abort(){aborted=true},objectStore:name=>{
  const store=staged[name]
  return {
   get(key){
    const req={result:store.get(key)}
    queueMicrotask(()=>req.onsuccess?.())
    return req
   },
   getAllKeys:()=>({result:[...store.keys()]}),
   add(file,key){
    if(failCopyWrite||store.has(key))throw Error('Copy write failed')
    return {result:store.set(key,file)}
   },
   put:(value,key)=>({result:store.set(key,value)}),
   delete:key=>({result:store.delete(key)}),
   clear:()=>({result:store.clear()})
  }
 }}
 queueMicrotask(()=>queueMicrotask(()=>{
  if(aborted)return tx.onabort()
  for(const name of names){
   originals[name].clear()
   for(const [key,value] of staged[name])originals[name].set(key,value)
  }
  tx.oncomplete()
 }))
 return tx
}}
const key=fileKey(parent,parent.files[0])
assert.notEqual(key,fileKey({...parent,url:'https://example.org/another'},parent.files[0]))
await editCopy(key,{name:'회의.pdf'})
assert(localCopies.has(key)&&disk.has(key))
assert(findButton(el('list'),'사본 내려받기'))
await el('keep').onclick()
assert(disk.has(key))
await editCopy(key,null)
assert(!disk.has(key)&&!localCopies.has(key))
await imageFailure(key,'원본 수집 실패')
assert.equal(failureDisk.get(key).reason,'원본 수집 실패')
await editCopy(key,{name:'회의.pdf'})
assert(!failureDisk.has(key)&&!failedImages.has(key))
await el('purge').onclick()
assert.equal(disk.size,0)
assert.equal(localCopies.size,0)
const source=new Map()
merge(source,[parent,reply])
const bytes=new Uint8Array(4194307);bytes[4194306]=187
const bundle=await createBundle(source,async()=>new File([bytes],'회의.pdf',{type:'application/pdf'}))
assert.equal(bundle.count,1)
if(process.argv[2]==="--fixture"){process.stdout.write(Buffer.from(await bundle.blob.arrayBuffer()));return}
const decoded=await unpack(bundle.blob)
assert.equal(decoded.archive.get(reply.url).parentUrl,parent.url)
assert(decoded.archive.get(reply.url).starred)
assert.deepEqual(new Uint8Array(await decoded.copies.get(key).arrayBuffer()),bytes)
await assert.rejects(unpack(bundle.blob.slice(0,-1)))
await assert.rejects(unpack(new Blob([bundle.blob.slice(0,-1),'x'])))
const missing=await createBundle(source,async()=>null)
assert.equal(missing.count,0)
assert.equal((await unpack(missing.blob)).archive.size,2)
const restoreBackup=async()=>{
 el('bundleInput').files=[bundle.blob]
 await el('bundleInput').onchange()
}
el('clear').onclick();archiveDisk.clear();saved=null
await restoreBackup()
assert.equal(data.size,2);assert.equal(disk.size,1)
const original=disk.get(key)
data.get(parent.url).body='기존 내용';await el('keep').onclick()
await restoreBackup()
assert.equal(data.get(parent.url).body,'기존 내용')
assert.strictEqual(disk.get(key),original)
const prior=archiveDisk.get(storageKey)
disk.clear()
failCopyWrite=true
data.get(parent.url).body='저장 전'
await restoreBackup()
assert.equal(archiveDisk.get(storageKey),prior)
assert.equal(disk.size,0)
assert.equal(data.get(parent.url).body,'저장 전')
failCopyWrite=false
el('clear').onclick();saved=null
input.files=[file([{...m,sent:'2026-01-01T16:00:00Z',starred:true},{...m,url:m.url+'B',channel:'other',sent:'2026-02-02'}])]
await input.onchange()
el('sourceName').value='#test';el('sourceName').oninput()
assert.equal(el('fromDay').value,'2026-01-02')
assert(el('promptText').value.includes('#test'))
el('toDay').value='2025-01-01';el('toDay').oninput()
assert(el('resume').disabled)
assert(el('resume').disabled)
el('toDay').value='2026-01-06';el('toDay').oninput()
let copied=''
Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>{copied=text}}})
await el('resume').onclick()
assert(copied.includes('#test')&&copied.includes('2026-01-02')&&copied.includes('2026-01-06'))
assert(copied.includes('원본 파일')&&copied.includes('.simc')&&copied.includes('parentUrl'))
assert.equal(el('toDay').value,'2026-01-06')
Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async()=>{throw Error('denied')}}})
await el('resume').onclick()
assert(!el('promptText').hidden&&el('promptText').selected)
delete navigator.clipboard
el('sourceName').value='new';el('sourceName').oninput()
el('toDay').value=kstDay();el('toDay').oninput()
assert(!el('resume').disabled)
assert.equal(el('fromDay').value,kstDay(Date.now()-6*86400000))
el('only').onclick();assert(!only)
const newer={...m,url:m.url+'C',body:'추가'}
input.files=[file([{...m,body:'수정'},newer]),file([newer])]
await input.onchange()
assert.equal(data.size,3);assert.equal(data.get(m.url).body,'hello')
assert(data.get(m.url).starred)
assert(el('status').textContent.includes('중복 제외 2건'))
input.files=[file([])];await input.onchange();assert.equal(data.size,3)
input.files=[file([{...m,url:m.url+'D'},{}])];await input.onchange();assert.equal(data.size,3)
const stats=summarize([...data.values()])
assert.equal(stats.rows.length,2)
assert.equal(stats.rows[0].count,2)
assert(stats.latest>0)
assert.equal(summarize([m]).latest,0)
await el('keep').onclick();el('clear').onclick();await el('restore').onclick()
assert.equal(summarize([...data.values()]).latest,stats.latest)
const packed=await createBundle(data,async()=>null)
assert.equal(summarize([...(await unpack(packed.blob)).archive.values()]).latest,stats.latest)
el('clear').onclick();el('sample').onclick()
el('dashboard').onclick()
assert.equal(el('list').children[0].children[0].children[0].textContent,'4')
el('author').value='준호';el('author').oninput()
const tiles=el('list').children[0].children
assert.deepEqual(tiles.map(x=>x.children[0].textContent),['2','1','1','1','0','0'])
findButton(el('list'),'# 개발').onclick()
assert.equal(el('title').textContent,'대화 · # 개발')
assert.equal(el('author').value,'준호')
el('q').value='최종본';el('q').oninput()
assert(el('count').textContent.includes('1건 /'))
el('dashboard').onclick();el('reset').onclick()
assert.equal(el('title').textContent,'대시보드')
assert.equal(el('author').value,'')
const written=new Map()
const fakeFolder={name:'test',async getFileHandle(name){
 let blob
 return {async createWritable(){return {write:b=>{blob=b},close:()=>written.set(name,blob)}}}
}}
showDirectoryPicker=async()=>fakeFolder
await el('autoStart').onclick()
assert(!folder)
el('clear').onclick()
input.files=[file([m])];await input.onchange()
await el('autoStart').onclick()
assert.equal(written.size,1)
assert.equal((await unpack([...written.values()][0])).archive.size,1)
data.get(m.url).starred=true
changed();changed()
assert(pending)
await new Promise(resolve=>setTimeout(resolve,3300))
assert.equal(written.size,2)
assert((await unpack([...written.values()][1])).archive.get(m.url).starred)
folder={name:'blocked',async getFileHandle(){throw new DOMException('denied','NotAllowedError')}}
await runBackup()
assert(el('autoState').textContent.includes('백업 실패'))
assert.equal(written.size,2)
queueBackup();el('autoStop').onclick()
assert(!pending&&!folder&&!timer)
assert.equal(emojiText(':point_right::skin-tone-2: 8:00-10:00'),'👉🏻 8:00-10:00')
assert.equal(emojiText(':loudspeaker: :blush:'),'📢 😊')
assert.equal(partsOf('Reactions: white_check_mark (2), +1 (3)').reactions[1].symbol,'👍')
const backtick=String.fromCharCode(96), backslash=String.fromCharCode(92)
const formatted=node('div','')
renderBody(formatted,'문장 *공지 <@U123|김예시>* **마감** 2*3*4','')
assert.deepEqual(formatted.children.filter(x=>x.tag==='strong').map(x=>x.children.length||x.textContent),[2,'마감'])
assert.equal(formatted.children.find(x=>x.tag==='strong').children[1].textContent,'@김예시')
assert.equal(plainTags('새 *공지* 확인'),'새 공지 확인')
assert.equal(plainTags('2*3*4 *미완성'),'2*3*4 *미완성')
assert.equal(plainTags(backslash+'*예시'+backslash+'*'),'*예시*')
assert.equal(plainTags(backtick+'*코드*'+backtick),backtick+'*코드*'+backtick)
assert.equal(plainTags('***리터럴***'),'***리터럴***')
el('clear').onclick()
el('kind').value='dm';el('kind').onchange()
assert(el('resume').disabled)
el('sourceName').value='김 예시';el('sourceName').oninput()
assert(only && el('promptText').value.includes('DM · 김 예시'))
assert(el('promptText').value.includes('그룹 DM'))
input.files=[file([{...m,channel:'DM · 김 예시'}, {...m,url:m.url+'2',channel:'김 예시'}])]
await input.onchange()
assert.equal(data.size,1);assert(el('status').textContent.includes('다른 대화 제외 1건'))
setupCollector('DM · 김 예시')
assert.equal(el('kind').value,'dm');assert.equal(el('fromDay').value,m.sent)
el('kind').value='channel';el('kind').onchange()
assert(!only && el('resume').disabled && !el('sourceName').value)
assert.equal(conversationLabel('DM · 예시'),'DM · 예시')
assert.equal(conversationLabel('개발'),'# 개발')
el('clear').onclick()
for(let i=0;i<61;i++)data.set(i,{...m,url:m.url+i,body:'Q[1] '+i})
reset();el('q').value='q[1]';el('q').oninput()
assert.equal(hitCount,61)
assert.equal(el('list').children.at(-1).className,'currentHit')
assert.equal(el('list').children.at(-1).children[1].children[3].children[1].textContent,'Q[1]')
hitOffset=49;el('prevHit').onclick();assert.equal(limit,100);assert.equal(hitOffset,50)
el('nextHit').onclick();assert.equal(hitOffset,49)
el('q').value='없는단어';el('q').oninput();assert.equal(hitCount,0)
el('q').value='';el('q').oninput();assert(el('matchNav').hidden)
const tagText='<@U123|김예시 (개발팀)>님, <@U123> <!channel> a@b.com'
data.clear();data.set(m.url,{...m,body:tagText});reset()
assert.equal(plainTags(tagText),'@김예시님, @김예시 @channel a@b.com')
assert.equal(plainTags('<@U999>'),'@사용자')
assert.equal(plainTags('<@U555|예시[팀]>'),'@예시')
el('q').value='@김예시';el('q').oninput()
assert.equal(hitCount,1);assert.equal(data.get(m.url).body,tagText)
assert.equal(el('list').children[1].children[1].children[3].children[0].title,'김예시 (개발팀) · U123')
data.clear()
for(let i=0;i<3;i++)data.set(i,{...m,url:m.url+i,channel:i===2?'DM · 예시':'DM · 수진',sent:'2026-12-22T10:0'+i+':00+09:00'})
reset()
assert.equal(el('dmList').children[0].title,'예시')
assert.equal(el('dmCount').textContent,'2')
assert.equal(el('channelSection').hidden,true)
data.set('room',{...m,url:m.url+'/room',channel:'개발'})
sidebar()
assert.equal(el('channelCount').textContent,'1')
assert.equal(el('channelList').children[0].textContent,'# 개발')
assert.equal(el('dmList').children.length,2)
el('channelGroup').onclick()
assert.equal(el('channelList').hidden,true)
assert.equal(el('dmList').children.length,2)
el('channelGroup').onclick()
assert.equal(el('channelList').hidden,false)
el('peopleFilter').value='수진';el('peopleFilter').oninput()
assert.equal(el('dmList').children.length,1)
el('peopleFilter').value='ㅅㅈ';el('peopleFilter').oninput()
assert.equal(el('dmList').children.length,1)
assert.equal(el('dmList').children[0].title,'수진')
el('dmGroup').onclick()
assert.equal(el('dmList').children.length,0)
el('dmGroup').onclick()
assert.equal(el('dmList').children.length,1)
el('dmList').children[0].onclick()
assert.equal(el('title').textContent,'수진')
assert(el('list').children[2].className.includes('follow'))
data.set('team-dm',{...m,url:m.url+'/team',channel:'단체 DM · 가상 운영 모임'})
sidebar()
assert.equal(el('groupDMCount').textContent,'1')
assert.equal(el('groupDMList').children[0].title,'가상 운영 모임')
assert.equal(el('channelCount').textContent,'1')
assert.equal(el('dmCount').textContent,'2')
el('groupDMGroup').onclick()
assert.equal(el('groupDMList').hidden,true)
assert.equal(el('dmList').children.length,1)
el('groupDMGroup').onclick()
el('groupDMList').children[0].onclick()
assert.equal(el('title').textContent,'가상 운영 모임')
setupCollector('단체 DM · 가상 운영 모임')
assert.equal(el('kind').value,'group')
assert.equal(el('sourceName').value,'가상 운영 모임')
assert(only&&el('promptText').value.includes('단체 DM · 가상 운영 모임'))
data.set('https://test.slack.com/archives/G123/p1798068000000000',{...m,url:'https://test.slack.com/archives/G123/p1798068000000000?thread_ts=123',channel:'단체 DM · 가상 운영 모임'})
setupCollector('단체 DM · 가상 운영 모임')
assert(el('promptText').value.includes('https://test.slack.com/archives/G123/p1798068000000000'))
assert(!el('promptText').value.includes('thread_ts=123'))
data=new Map([...data.values()].map(row=>[row.url,row]))
const collectUrl='https://workspace.slack.com/archives/C123/p1798068900000000'
const collectFile={id:'F123',name:'가상 이미지.png',url:'https://files.slack.com/files-pri/T1-F123/image.png'}
const syncMessage={...m,url:collectUrl,channel:'단체 DM · 가상 회의',sent:'2026-12-24T08:35:00+09:00',files:[collectFile]}
const originalFetch=globalThis.fetch
let fileDownloads=0
globalThis.fetch=async(path,request)=>{
 assert.equal(request.headers['X-SIMC-Request'],'local')
 if(path==='/slack/status')return Response.json({connected:true,persistent:false})
 if(path==='/slack/catalog')return Response.json({host:'workspace.slack.com',team:'가상 팀',displayName:'가상 사용자',account:'U123',rooms:[{id:'C123',label:syncMessage.channel}]})
 if(path==='/slack/sync'){
  assert.equal(JSON.parse(request.body).channel,'C123')
  return Response.json({messages:[syncMessage]})
 }
 assert.equal(path,'/slack/file/F123');fileDownloads++
 return new Response(Uint8Array.of(8,9),{headers:{'Content-Type':'image/png'}})
}
try{
 await startSlackSync()
 el('slackRoom').value='C123';await el('slackRoom').onchange()
 el('slackFrom').value=el('slackTo').value='2026-12-24';el('slackFrom').oninput()
 await el('slackResume').onclick()
 const synced=data.get(collectUrl)
 assert(synced)
 assert.deepEqual(new Uint8Array(await disk.get(fileKey(synced,synced.files[0])).arrayBuffer()),Uint8Array.of(8,9))
 assert.equal(archiveDisk.get('SlackInMyCom.sync/workspace.slack.com/U123/C123'),'2026-12-24')
 const total=data.size
 await el('slackResume').onclick()
 assert.equal(data.size,total)
 assert.equal(fileDownloads,1)
}finally{globalThis.fetch=originalFetch}
// Simulate a result arriving before the second original.
disk.clear();archiveDisk.clear();failureDisk.clear();localCopies.clear()
data.clear();saved=JSON.stringify([first]);demo=false;reset()
const batchFolder=new Map()
showDirectoryPicker=async()=>({name:'batch',async getFileHandle(name){
 if(!batchFolder.has(name))throw new DOMException('missing','NotFoundError')
 return {getFile:async()=>batchFolder.get(name)}
}})
await el('gptStart').onclick()
await el('inboxPick').onclick()
const importing=gptState
const batchTicket=importing.ticket
const binName='SlackInMyCom-'+batchTicket.id+'-1.bin'
const originalA=new File(['first'],'동명.pdf'),originalB=new File(['second'],binName)
const specA={name:originalA.name,sha256:await digest(originalA),size:originalA.size,dataBase64:btoa('first')}
const specB={name:originalA.name,sha256:await digest(originalB),size:originalB.size,downloadName:binName}
const resultMessage={...nextMsg,files:[specA,specB]}
const resultPacket={complete:true,requestId:batchTicket.id,messages:[resultMessage]}
batchFolder.set(batchTicket.name,new File([JSON.stringify(resultPacket)],batchTicket.name))
await startInbox()
const currentJob=importing.job
await scanInbox(importing,currentJob)
assert(el('gptResult').textContent.includes('대기'))
assert.equal(disk.size,0)
batchFolder.set(binName,originalB)
failCopyWrite=true
await scanInbox(importing,currentJob)
assert.equal(disk.size,0)
assert(!archiveDisk.has(storageKey))
assert(!data.has(nextMsg.url))
failCopyWrite=false
await startInbox()
await scanInbox(importing,importing.job)
assert(!dialog.open)
assert.equal(disk.size,2)
assert(!archiveDisk.get(storageKey).includes('dataBase64'))
const linked=data.get(nextMsg.url)
assert.deepEqual(await Promise.all(linked.files.map(f=>disk.get(fileKey(linked,f)).text())),['first','second'])
await el('gptStart').onclick()
assert(el('gptText').value.includes('이미 보관'))
el('linksOnly').checked=true
el('linksOnly').onchange()
assert(!el('gptText').value.includes('dataBase64'))
assert(el('gptText').value.includes('파일 내용을 열거나 다운로드하지 마'))
el('gptName').value='처음'
el('gptName').oninput()
assert.equal(el('gptFrom').value,kstDay())
dialog.close()
await editCopy(fileKey(linked,linked.files[1]),null)
await el('gptStart').onclick()
assert(!el('gptText').value.includes('이미 보관'))
const drop=files=>dialog.ondrop({preventDefault(){},dataTransfer:{files}})
await drop([originalB])
assert(el('gptApply').disabled)
await drop([batchFolder.get(batchTicket.name),originalB])
assert.equal(gptState.preview.rows.length,0)
assert.equal(gptState.preview.plan.parts.size,1)
await el('gptApply').onclick()
assert.equal(disk.size,2)
assert.equal(data.size,2)
console.log('PASS')
})()`)
