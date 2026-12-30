const assert=require('node:assert/strict')
const html=require('node:fs').readFileSync(require('node:path').join(__dirname,'SlackInMyCom.html'),'utf8')
const script=html.split('<script>')[1].split('</script>')[0]
const functions=(a,b)=>script.slice(script.indexOf(a),script.indexOf(b,script.indexOf(a)))
const {gptPrompt,gptPreview}=new Function([
 functions('const kstDay=', 'function channelDates'),
 functions('const groupDMPrefix=', 'const selectedKind='),
 functions('function slackIdentity(', 'function updateRequest('),
 functions('function fileLink(', 'function storeOp('),
 'const viewingV2=false',
 functions('async function digest(', 'function references('),
 functions('function merge(', "el('file').onchange"),
 'return {gptPrompt,gptPreview}'
].join('\n'))()
for(const key of ['개발','DM · 민지','단체 DM · 개발팀']){
 const url='https://sample.slack.com/archives/C123/p1234567'
 const old={channel:key,url,body:'기존',author:'민지',sent:'2026-01-01T15:00:00Z',starred:true}
 const fresh={...old,url:url+'8?thread_ts=1',parentUrl:url,files:[{name:'자료.png'}]}
 const prompt=gptPrompt(key,'2026-01-02','2026-01-02',url)
 assert(prompt.includes(key)&&prompt.includes(url)&&prompt.includes('complete'))
 const preview=text=>gptPreview(text,key,'2026-01-02','2026-01-02',new Map([[url,old]]))
 const result=preview(JSON.stringify({complete:true,messages:[old,fresh,fresh]}))
 assert.equal(result.skipped,2)
 assert.equal(result.copies,1)
 assert.equal(result.rows[0].url,url+'8')
 assert.equal(result.rows[0].sent,'2026-01-02T00:00:00.000+09:00')
 assert.equal(result.rows[0].starred,false)
 assert.equal(old.starred,true)
 assert.equal(preview('```json\n[]\n```').rows.length,0)
 assert.throws(()=>preview('{"complete":false,"messages":[]}'),/일부/)
 for(const bad of [{channel:'다른 대화'},{sent:'2026-01-01T14:59:00Z'},{url:url.replace('C123','C555')},{url:'https://example.org'},{parentUrl:url+'8'},{body:''}]){
  assert.throws(()=>preview(JSON.stringify([fresh,{...fresh,url:url+'8',...bad}])))
 }
}
console.log('PASS GPT')
