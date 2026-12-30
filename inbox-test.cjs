const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync(require('node:path').join(__dirname,'SlackInMyCom.html'),'utf8')
const script=html.split('<script>')[1].split('</script>')[0]
const part=(a,b)=>script.slice(script.indexOf(a),script.indexOf(b,script.indexOf(a)))
const {inboxRead,inboxTicket,inboxPreview,gptPrompt}=new Function([
 part('const kstDay=', 'function channelDates'),
 part('const groupDMPrefix=', 'const selectedKind='),
 part('function slackIdentity(', 'function updateRequest('),
 part('function fileLink(', 'const localCopies='),
 part('function merge(', "el('file').onchange"),
 'return {inboxRead,inboxTicket,inboxPreview,gptPrompt}'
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
 console.log('PASS inbox')
}
test().catch(error=>{console.error(error);process.exitCode=1})
