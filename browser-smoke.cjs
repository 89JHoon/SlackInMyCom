// Generate a temporary, isolated browser test. Serve only the generated directory.
const fs = require('node:fs')
const path = require('node:path')
const id = 'simc-test-' + require('node:crypto').randomUUID()
const dir = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'simc-'))
const source = fs.readFileSync(path.join(__dirname, 'SlackInMyCom.html'), 'utf8')
const isolated = source.replace("'SlackInMyCom.archive.v1'", JSON.stringify(id))
  .replace("'SlackInMyCom.Files'", JSON.stringify(id))
if (isolated.includes('SlackInMyCom.archive.v1') || isolated.includes('SlackInMyCom.Files')
    || isolated.split(id).length !== 3) throw Error('Storage isolation failed')
async function smoke() {
  window.confirm = () => true
  const result = document.createElement('h2')
  result.style.cssText = 'position:fixed;bottom:0;right:0;z-index:1000;background:white;margin:0;padding:8px'
  document.body.prepend(result)
  const check = (v, step) => { if (!v) throw Error(step) }
  const upload = async (target, file) => {
    const dt = new DataTransfer()
    dt.items.add(file)
    const input = el(target)
    input.files = dt.files
    await input.onchange()
  }
  try {
    await ready
    if (!sessionStorage.getItem(storageKey)) {
      el('sample').click()
      check(data.size === 4, 'sample')
      el('channel').value = '개발'
      el('q').value = '발표'
      el('q').dispatchEvent(new Event('input'))
      check(el('count').textContent.includes('1건 /'), 'search')
      el('clear').click()
      el('kind').value = 'dm'
      el('kind').dispatchEvent(new Event('change'))
      el('sourceName').value = '예시'
      el('sourceName').dispatchEvent(new Event('input'))
      check(el('promptText').value.includes('DM · 예시'), 'DM request')
      const msg = {channel:'DM · 예시', author:'예시', sent:'2026-12-20', body:'저장 확인 <@U123|김예시 (개발팀)>님과 <@U456|이예시>님 :heart:', url:'https://example.org/1', files:[{name:'sample.png'}]}
      await upload('file', new File([JSON.stringify([msg, {...msg,channel:'테스트',url:'https://example.org/2'}])], 'sample.json'))
      check(data.size === 1 && data.has(msg.url), 'DM filter')
      const item=data.get(msg.url), key=fileKey(item,item.files[0])
      await imageFailure(key,'원본 수집 실패')
      el('imageFailures').onclick()
      check(el('list').textContent.includes('sample.png'), 'failed image filter')
      const png=Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEUlEQVR4nGP4z8DwnwEEQAwAG/ID/U0/Ov8AAAAASUVORK5CYII='), c=>c.charCodeAt(0))
      await editCopy(key,new File([png],'sample.png',{type:'image/png'}))
      check(!failedImages.has(key), 'failed image resolved')
      await el('keep').onclick()
      check((await savedArchive()).stored, 'IndexedDB save')
      sessionStorage.setItem(storageKey, 'reload')
      location.reload()
      return
    }
    await el('restore').onclick()
    check(data.size === 1 && el('list').textContent.includes('저장 확인'), 'reload')
    const message = document.querySelector('article .message')
    const tags = message.querySelectorAll('.mention')
    check(tags.length === 2 && message.textContent.includes('저장 확인 @김예시님과 @이예시님'), 'mention order')
    for (const fragment of message.children) {
      const style = getComputedStyle(fragment)
      check(style.cssFloat === 'none' && style.fontSize === getComputedStyle(message).fontSize, 'inline mention layout')
    }
    const [a,b] = Array.from(tags, tag => tag.getBoundingClientRect())
    check(b.top > a.top || (b.top === a.top && b.left > a.left), 'mention positions')
    el('peopleFilter').value='ㅇㅅ'
    el('peopleFilter').oninput()
    check(el('channels').querySelector('.direct')?.title==='예시','initials search')
    const item=[...data.values()][0], key=fileKey(item,item.files[0])
    check(localCopies.has(key),'offline image after reload')
    const preview=[...document.querySelectorAll('.offline button')].find(b=>b.textContent==='이미지 보기')
    await preview.onclick()
    const image=document.querySelector('.fileitem img')
    await image.decode()
    ;[...document.querySelectorAll('.offline button')].find(b=>b.textContent==='확대').click()
    check(image.classList.contains('enlarged'),'image zoom')
    const {blob,count} = await snapshotBundle(data)
    check(count===1,'image included in backup')
    await editCopy(key,null)
    el('clear').click()
    await el('forget').onclick()
    await upload('bundleInput', new File([blob], 'test.simc'))
    check(data.size === 1 && el('list').textContent.includes('저장 확인') && localCopies.has(key), 'SIMC restore')
    result.textContent = 'PASS · DM 검색 / 태그 / IndexedDB 새로고침 / 이미지 확대 / SIMC 복원'
  } catch (err) { result.textContent = 'FAIL · ' + err.message }
  finally {
    if (result.textContent) {
      sessionStorage.removeItem(storageKey)
      localStorage.removeItem(storageKey)
      if (fileDB) fileDB.close()
      indexedDB.deleteDatabase(storageKey)
    }
  }
}
fs.writeFileSync(path.join(dir, 'index.html'), isolated.replace('</script>', () =>
  '\n;(' + smoke.toString() + ')()\n</script>'))
console.log(dir)
