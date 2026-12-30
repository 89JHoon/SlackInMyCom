const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync(require('node:path').join(__dirname,'SlackInMyCom.html'),'utf8')
const script=html.split('<script>')[1].split('</script>')[0]
const part=(a,b)=>script.slice(script.indexOf(a),script.indexOf(b,script.indexOf(a)))
const {inboxRead,inboxTicket,inboxPreview,gptPrompt,collectOriginals}=new Function([
 part('const kstDay=', 'function channelDates'),
 part('const groupDMPrefix=', 'const selectedKind='),
 part('function slackIdentity(', 'function updateRequest('),
 part('function fileLink(', 'function storeOp('),
 'const viewingV2=false',
 part('async function digest(', 'function references('),
 part('function merge(', "el('file').onchange"),
 'return {inboxRead,inboxTicket,inboxPreview,gptPrompt,collectOriginals}'
].join('\n'))()
async function test(){
 const ticket=inboxTicket(),scope={key:'개발',from:'2025-01-02',to:'2025-01-04'}
 const prompt=gptPrompt(scope.key,scope.from,scope.to,'',ticket)
 assert(prompt.includes(ticket.name)&&prompt.includes(JSON.stringify(ticket.id)))
 const m={channel:'개발',sent:'2025-01-02T09:00:00+09:00',url:'https://test.slack.com/archives/C11/p123',body:'내용',author:'A'}
 const base=new Map([[m.url,m]])
 const doc={requestId:ticket.id,complete:true,messages:[m,{...m,url:m.url+'1'}]}
 let current=null,reads=0
 const job={ticket,folder:{async getFileHandle(name){
  assert.equal(name,ticket.name)
  if(!current)throw new DOMException('missing','NotFoundError')
  return {getFile:async()=>current}
 }}}
 assert.equal(await inboxRead(job),null)
 current={size:5,lastModified:1,text:async()=>{reads++;return JSON.stringify(doc)}}
 assert.equal(await inboxRead(job),null)
 current.size=50
 assert.equal(await inboxRead(job),null)
 assert.equal(reads,0)
 const preview=text=>inboxPreview(text,ticket,scope,base)
 assert.equal(preview(await inboxRead(job)).rows.length,1)
 assert.equal(await inboxRead(job),null)
 assert.equal(reads,1)
 for(const mismatch of [{requestId:'older'},{complete:false},{messages:[{...m,channel:'재무'}]},{messages:[{...m,sent:'2023-01-01T00:00:00Z'}]}]){
  assert.throws(()=>preview(JSON.stringify({...doc,...mismatch})))
 }
 assert.throws(()=>preview('{'))
 assert.equal(preview(JSON.stringify({...doc,messages:[]})).rows.length,0)
 current.size=33*1024**2
 await assert.rejects(inboxRead(job),/32 MiB/)
 const attachment=bytes=>({name:'동명.pdf',size:bytes.length,sha256:require('node:crypto').createHash('sha256').update(bytes).digest('hex'),dataBase64:bytes.toString('base64')})
 const a=attachment(Buffer.from('first')),b=attachment(Buffer.from('second'))
 const make=(files,id=ticket.id)=>JSON.stringify({requestId:id,complete:true,messages:[{...m,url:m.url+'9',files}]})
 const plan=preview(make([a,b])).plan
 const copies=await collectOriginals(plan,null,()=>true)
 assert.equal(copies.size,2)
 assert.deepEqual(await Promise.all([...copies.values()].map(f=>f.text())),['first','second'])
 const invalid=preview(make([{...a,sha256:'0'.repeat(64)}])).plan
 await assert.rejects(collectOriginals(invalid,null,()=>true),/검증 실패/)
 const side={...a,dataBase64:undefined,downloadName:'SlackInMyCom-'+ticket.id+'-1.bin'}
 const sidePlan=preview(make([side])).plan
 const absent={async getFileHandle(){throw new DOMException('missing','NotFoundError')}}
 assert.equal(await collectOriginals(sidePlan,absent,()=>true),null)
 const folder={async getFileHandle(name){
  assert.equal(name,side.downloadName)
  return {getFile:async()=>new File(['first'],name)}
 }}
 assert.equal((await collectOriginals(sidePlan,folder,()=>true)).size,1)
 assert.equal(await collectOriginals(sidePlan,folder,()=>false),null)
 // Attachment-only reply with both transport formats and a Slack thread query.
 const canonical=m.url+'7'
 const reply={...m,url:canonical+'?thread_ts=1',parentUrl:m.url,body:'[첨부파일]',files:[side,b]}
 const packet=JSON.stringify({...doc,messages:[reply]})
 const mixed=preview(packet)
 assert.equal(mixed.rows[0].url,canonical)
 assert.equal(mixed.rows[0].parentUrl,m.url)
 assert.equal(await collectOriginals(mixed.plan,absent,()=>true),null)
 const linked=await collectOriginals(mixed.plan,folder,()=>true)
 for(const [index,expected] of ['first','second'].entries()){
  const key=JSON.stringify([canonical,side.name,'',index])
  assert.equal(await linked.get(key).text(),expected)
 }
 const replay=inboxPreview(packet,ticket,scope,new Map([...base,[canonical,mixed.rows[0]]]))
 assert.equal(replay.rows.length,0)
 assert.deepEqual([...replay.plan.parts.keys()],[...mixed.plan.parts.keys()])
 assert.throws(()=>preview(make([{...side,downloadName:'../secret'}])))
 assert.throws(()=>preview(make([{...side,downloadName:'other.pdf'}])))
 assert.equal(preview(make([{name:'missing.pdf'}])).plan.needed.size,1)
 assert.equal(preview(make([{name:'missing.pdf'}])).plan.parts.size,0)
 const prior={...m,url:m.url+'9',files:[{name:a.name,url:''}],starred:true}
 const late=inboxPreview(make([a]),ticket,scope,new Map([[prior.url,prior]]))
 assert.equal(late.rows.length,0)
 assert.equal(late.plan.parts.size,1)
 console.log('PASS inbox')
}
test().catch(error=>{console.error(error);process.exitCode=1})
