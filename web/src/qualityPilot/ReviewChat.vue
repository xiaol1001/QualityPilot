<script setup>
import { ref, computed, nextTick, onBeforeUnmount, onMounted } from 'vue'

const props = defineProps({
  query: { type: Function, required: true },
  checks: { type: Function, required: true },
  catalog: { type: Array, default: () => [] },
  live: Boolean, disabled: Boolean, standalone: Boolean,
  initial: { type: String, default: '' }
})
const emit = defineEmits(['busy', 'change'])
const product = ref('AX100')
const defect = ref('D017')
const question = ref(props.initial || '')
const messages = ref([])
const pending = ref(false)
const tests = ref(null)
const issue = ref('')
const field = ref(null)
const feed = ref(null)
const panel = ref(null)
const page = ref('catalog')
const samples = [
  ['查表单', '复核需要填写哪张表？'],
  ['查附件', '复核需要哪些照片？'],
  ['查流转', '资料交给哪个组？'],
  ['查时限', '复核需要多少小时内完成？']
]
const labels = {
  answer: '已找到依据', clarify: '需要补充信息', no_evidence: '缺少适用规程',
  conflict: '需要人工核对', pending: '等待入库', insufficient_content: '原文依据不足',
  service_error: '检索服务异常', empty_search: '未检索到片段', invalid_input: '请核对条件'
}
const states = { ready: '已核对', missing: '缺少文件', changed: '内容变更', pending: '处理中', error: '索引异常', conflict: '文件重名' }
const disabled = computed(() => props.disabled || pending.value)
let turnId = 0
let mounted = true
function setBusy(value) {
  pending.value = value
  emit('busy', value)
}
function fit() {
  const el = field.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 154) + 'px'
}
async function bottom() {
  await nextTick()
  if (feed.value) feed.value.scrollTop = feed.value.scrollHeight
}
function clear() {
  if (pending.value) return
  messages.value = []
  question.value = ''
  issue.value = ''
  emit('change', false)
  nextTick(() => { fit(); field.value?.focus() })
}
function choose(p, d) {
  if (pending.value) return
  product.value = p
  defect.value = d
  panel.value?.close()
  field.value?.focus()
}
function preset(txt) {
  if (pending.value) return
  question.value = txt
  nextTick(() => { fit();field.value?.focus() })
}
function keydown(event) {
  if (event.key !== 'Enter' || event.isComposing || event.keyCode === 229 || event.shiftKey) return
  event.preventDefault()
  ask()
}
async function ask() {
  if (disabled.value || !question.value.trim()) return
  const item = {
    id: ++turnId, q: question.value.trim(),
    p: product.value.trim().toUpperCase(), d: defect.value.trim().toUpperCase()
  }
  issue.value = ''
  setBusy(true)
  messages.value = [...messages.value.slice(-29), item]
  emit('change', true)
  question.value = ''
  await bottom()
  fit()
  try {
    const out = await props.query({ product: item.p, defect: item.d, question: item.q })
    if (!mounted) return
    if (!out || !out.status) throw new Error('无法读取查询结果，请重试。')
    item.out = out
    item.valid = out.status === 'answer' && Boolean(out.answer && out.evidence?.[out.citation])
    item.refs = (out.evidence || []).map((ev, i) => ({ ...ev, used: item.valid && i === out.citation }))
      .sort((a, b) => Number(b.used) - Number(a.used))
    item.reply = item.valid ? out.answer : out.status === 'answer' ? '未取得对应原文，暂不展示答案。' :
      out.reason || '暂时没有可用的结果。'
  } catch (e) {
    item.fail = e?.message || '查询暂时失败，请稍后重试。'
  } finally {
    if (mounted) {
      messages.value = messages.value.map(x => x.id === item.id ? { ...item } : x)
      setBusy(false)
      await bottom()
      field.value?.focus({ preventScroll: true })
    }
  }
}
function openPage(key) {
  page.value = key
  issue.value = ''
  if (!panel.value.open) panel.value.showModal()
  panel.value.scrollTop = 0
}
async function runChecks() {
  if (pending.value) return
  issue.value = ''
  tests.value = null
  setBusy(true)
  try { tests.value = await props.checks() }
  catch (e) { issue.value = e?.message || '样例自检没有完成，请稍后重试。' }
  finally { if (mounted) setBusy(false) }
}
onMounted(fit)
onBeforeUnmount(() => { mounted = false; if (pending.value) emit('busy', false) })
defineExpose({ clear, choose, preset, openPage })
</script>

<template>
  <main class="qp-review">
    <header class="qp-rbar">
      <div class="qp-rleft">
        <span class="qp-rtitle">质检复核</span>
        <slot name="source"><span class="qp-tag">样例演示</span></slot>
      </div>
      <div class="qp-rtools">
        <button type="button" @click="openPage('catalog')" title="规程目录">
          <svg viewBox="0 0 24 24"><path d="M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14"/></svg>规程目录
        </button>
        <button type="button" @click="openPage('check')" title="样例自检">
          <svg viewBox="0 0 24 24"><rect x="5" y="4" width="14" height="17" rx="3"/><path d="M9 3h6v4H9zM9 14l2 2 4-5"/></svg>自检
        </button>
        <button type="button" title="新复核" aria-label="新复核" :disabled="pending" @click="clear">
          <svg viewBox="0 0 24 24"><path d="M12 4H6a3 3 0 0 0-3 3v11a3 3 0 0 0 3 3h11a3 3 0 0 0 3-3v-6M11 13l-1 4 4-1 8-9-3-3z"/></svg>
        </button>
      </div>
    </header>
    <slot name="setup" />
    <section class="qp-rstage" :class="{ 'qp-start': !messages.length }">
      <div ref="feed" class="qp-feed" v-show="messages.length" aria-live="polite" role="log">
        <article v-for="m in messages" :key="m.id" class="qp-exchange">
          <div class="qp-user">
            <div v-if="m.p || m.d" class="qp-subject">{{ [m.p,m.d].filter(Boolean).join(' · ') }}</div>
            {{ m.q }}
          </div>
          <div v-if="m.fail" role="alert" class="qp-warning">{{ m.fail }}
            <button @click="choose(m.p,m.d); preset(m.q)">重新填写</button>
          </div>
          <div v-else-if="m.out" class="qp-response">
            <span v-if="!m.valid" class="qp-reason">{{ labels[m.out.status] || '请核对规程' }}</span>
            <p>{{ m.reply }}</p>
            <details v-for="ev in m.refs" :key="ev.chunk_id" class="qp-evidence">
              <summary>
                <svg viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 12h8M8 16h5"/></svg>
                {{ ev.used ? '引用原文' : '候选片段' }} · {{ ev.revision }} · {{ ev.source }}
                <svg viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"/></svg>
              </summary>
              <pre>{{ ev.content }}</pre>
              <small v-if="!standalone">候选 #{{ ev.rank }} · {{ ev.file_id }} / {{ ev.chunk_id }}</small>
            </details>
            <div class="qp-meta">
              <span>{{ live ? '真实知识库' : '样例回放' }}<template v-if="m.out.elapsed_ms != null"> · {{ m.out.elapsed_ms }} ms</template></span>
              <button type="button" :disabled="pending" @click="choose(m.p, m.d);preset(m.q)">重新编辑</button>
            </div>
          </div>
          <p v-else class="qp-wait">正在核对规程…</p>
        </article>
      </div>
      <div class="qp-composer-wrap">
        <h1 v-if="!messages.length">今天想核对什么？</h1>
        <form class="qp-composer" @submit.prevent="ask">
          <textarea ref="field" v-model="question" aria-label="复核问题" rows="1" maxlength="400"
            placeholder="询问表单、图片或流转要求" @input="fit" @keydown="keydown"></textarea>
          <div class="qp-controls">
            <div class="qp-pickers">
              <label title="可输入其他型号，或清空让系统追问">
                <svg viewBox="0 0 24 24"><path d="m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5M12 12v10"/></svg>
                <input v-model="product" maxlength="32" list="qp-products" placeholder="型号" aria-label="产品型号" :disabled="pending"/>
              </label>
              <label title="可输入其他缺陷码">
                <svg viewBox="0 0 24 24"><path d="M3 12V4h8l10 10-7 7z"/><circle cx="7.5" cy="8.5" r="1"/></svg>
                <input v-model="defect" maxlength="32" list="qp-defects" placeholder="缺陷码" aria-label="缺陷码" :disabled="pending"/>
              </label>
              <datalist id="qp-products"><option value="AX100"></option><option value="AX100S"></option></datalist>
              <datalist id="qp-defects"><option value="D017"></option><option value="D071"></option></datalist>
            </div>
            <button type="submit" class="qp-send" title="查询规程（Enter）" aria-label="查询规程" :disabled="disabled || !question.trim()">
              <svg viewBox="0 0 24 24"><path d="M12 20V4M5 11l7-7 7 7"/></svg>
            </button>
          </div>
        </form>
        <div class="qp-suggestions">
          <button v-for="pair in samples" type="button" :key="pair[0]" :disabled="pending"
            @click="preset(pair[1])" :title="pair[1]">{{ pair[0] }}</button>
        </div>
      </div>
    </section>
    <footer class="qp-disclaimer">{{ standalone ? '仅查询 4 份虚构规程，所有计算在浏览器完成。' : live ? '仅查询所选知识库，结果请以原文为准。' : '教学样例 · 按规则摘录原文，不调用模型。' }}
      <slot name="credit" />
    </footer>
    <dialog ref="panel" aria-labelledby="qp-dialog-title" @click.self="panel.close()">
      <div class="qp-modal">
        <header>
          <h2 id="qp-dialog-title">{{ page === 'catalog' ? '规程目录' : '样例自检' }}</h2>
          <button aria-label="关闭" @click="panel.close()"><svg viewBox="0 0 24 24"><path d="m6 6 12 12M6 18 18 6"/></svg></button>
        </header>
        <template v-if="page === 'catalog'">
          <p>{{ catalog.length ? '选择现行规程可填入型号和缺陷码。' : live ? '请选择知识库并刷新目录。' : '暂无目录，请确认服务可用。' }}</p>
          <button v-for="f in catalog" :key="f.source" class="qp-doc"
            :disabled="pending || f.status !== 'active'" @click="choose(f.product,f.defect)">
            <span><b>{{ f.product }} · {{ f.defect }} · {{ f.revision }}</b><small>{{ f.source }}</small></span>
            <span>{{ f.status === 'active' ? '现行' : '停用' }}<template v-if="live"> · {{ states[f.state] || '待核对' }}</template></span>
          </button>
        </template>
        <template v-else>
          <p>用 12 个固定问题检查版本筛选、摘录和缺少依据时的处理。结果仅反映样例规则的表现。</p>
          <button type="button" class="qp-check" :disabled="pending" @click="runChecks">{{ pending ? '请稍候…' : '运行 12 题' }}</button>
          <p v-if="issue" role="alert">{{ issue }}</p>
          <div v-if="tests" class="qp-checks">
            <h3>通过 {{ tests.passed }} / {{ tests.total }}</h3>
            <details v-for="r in tests.rows" :key="r.id">
              <summary>{{ r.ok ? '✓' : '×' }}　{{ r.question }}</summary>
              <p>{{ r.answer || labels[r.status] || r.status }}</p>
            </details>
          </div>
        </template>
      </div>
    </dialog>
  </main>
</template>

<style scoped>
.qp-review {display:flex;flex-direction:column;min-width:0;min-height:0;height:100%;overflow:hidden;color:var(--qp-fg);background:var(--qp-canvas);font:14px/1.5 var(--qp-font)}
.qp-review * {box-sizing:border-box}
.qp-review h1,.qp-review h2,.qp-review h3,.qp-review p,.qp-review pre {margin:0;color:inherit}
.qp-review small {font-size:12px;color:var(--qp-secondary)}
.qp-review svg {width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.75;stroke-linejoin:round;stroke-linecap:round;flex:none}
.qp-review button,.qp-review textarea,.qp-review input {font:inherit;color:inherit;background:none;border:0;outline:0}
.qp-review button {display:inline-flex;align-items:center;justify-content:center;gap:7px;padding:8px 11px;border-radius:10px;cursor:pointer;font-size:13px;white-space:nowrap}
.qp-review button:hover:not(:disabled) {background:var(--qp-hover)}
.qp-review button:disabled {cursor:default;opacity:.5}
.qp-review :is(button,input,summary):focus-visible {outline:2px solid var(--qp-ring);outline-offset:2px}
.qp-rbar,.qp-rleft,.qp-rtools,.qp-controls,.qp-pickers,.qp-modal header,.qp-meta,.qp-suggestions {display:flex;align-items:center;gap:8px}
.qp-rbar,.qp-controls,.qp-modal header {justify-content:space-between}
.qp-rbar {min-height:64px;padding:9px 22px;flex-wrap:wrap;gap:7px;flex:none}
.qp-rtitle {font-size:17px;font-weight:600;letter-spacing:-.35px}
.qp-tag {font-size:12px;color:var(--qp-secondary);background:var(--qp-bubble);border-radius:20px;padding:4px 10px}
.qp-rtools {gap:3px;color:var(--qp-secondary)}
.qp-rtools button:last-child {color:var(--qp-fg);padding:9px}
.qp-rstage {flex:1;min-height:0;display:flex;flex-direction:column;overflow:auto}
.qp-rstage.qp-start {padding:24px 0 clamp(40px,12vh,134px)}
.qp-composer-wrap {max-width:762px;width:calc(100% - 40px);margin:0 auto;flex:none}
.qp-start .qp-composer-wrap {margin-block:auto}
.qp-composer-wrap h1 {text-align:center;line-height:1.3;font-size:clamp(25px,2.4vw,32px);font-weight:570;letter-spacing:-.55px;margin:0 auto 31px}
.qp-composer {padding:18px 14px 12px 18px;border:1px solid var(--qp-line);border-radius:26px;box-shadow:var(--qp-shadow);background:var(--qp-raised)}
.qp-composer:focus-within {border-color:var(--gray-300)}
.qp-composer textarea {display:block;width:100%;height:auto;min-height:34px;max-height:154px;resize:none;font-size:16px;line-height:1.55;padding:1px 3px 6px;box-shadow:none}
.qp-composer textarea::placeholder,.qp-pickers input::placeholder {color:var(--qp-faint)}
.qp-controls {margin-top:12px}
.qp-pickers label {border:1px solid var(--qp-line);display:inline-flex;gap:6px;border-radius:20px;align-items:center;padding:5px 9px 5px 12px;color:var(--qp-secondary);margin:0}
.qp-pickers label:focus-within {border-color:var(--qp-ring)}
.qp-pickers label:hover {background:var(--qp-rail)}
.qp-pickers label svg {width:16px;height:16px}
.qp-pickers input {padding:0;font:500 13px/1.55 var(--qp-font);width:82px;min-width:0;color:var(--qp-fg)}
.qp-pickers input:focus-visible {outline:none}
.qp-pickers label:nth-child(2) input {width:69px}
.qp-review button.qp-send {width:36px;height:36px;padding:0;background:var(--qp-contrast);color:var(--qp-inverse);border-radius:50%;flex-shrink:0}
.qp-review .qp-send svg {stroke-width:2.2;width:21px;height:21px}
.qp-review button.qp-send:disabled {opacity:.25}
.qp-review button.qp-send:not(:disabled):hover,.qp-review .qp-modal .qp-check:not(:disabled):hover {background:var(--qp-contrast);opacity:.8}
.qp-suggestions {justify-content:center;gap:10px;flex-wrap:wrap;margin:13px auto 0}
.qp-suggestions button {color:var(--qp-secondary);font-size:12px;padding:4px 10px;border-radius:30px}
.qp-start .qp-suggestions {margin:22px auto 0}
.qp-start .qp-suggestions button {border:1px solid var(--qp-line);padding:8px 15px;font-size:13px}
.qp-disclaimer {padding:14px 12px 16px;text-align:center;color:var(--qp-secondary);font-size:12px;flex:none}
.qp-feed {min-height:100px;overflow:auto;flex:1;padding:13px 0 25px}
.qp-exchange {width:calc(100% - 40px);max-width:750px;margin:0 auto 32px;display:flex;flex-direction:column;gap:23px;align-items:flex-start;font-size:16px}
.qp-exchange:last-child {margin-bottom:3px}
.qp-user,.qp-response p {overflow-wrap:anywhere;white-space:pre-wrap}
.qp-user {background:var(--qp-bubble);border-radius:20px;align-self:flex-end;padding:11px 18px;max-width:90%;line-height:1.62}
.qp-subject {font-size:12px;color:var(--qp-secondary);margin-bottom:2px}
.qp-response {line-height:1.85;width:100%}
.qp-reason {display:block;font-weight:610;margin-bottom:3px}
.qp-wait,.qp-warning {font-size:14px;color:var(--qp-secondary)}
.qp-review .qp-warning {color:var(--qp-warning);background:var(--qp-caution);border-radius:10px;padding:10px 16px}
.qp-evidence {max-width:100%;width:fit-content;margin-top:12px;color:var(--qp-secondary)}
.qp-evidence[open] {width:100%}
.qp-evidence summary {display:flex;align-items:center;gap:7px;width:fit-content;max-width:100%;font-size:12px;padding:6px 11px;cursor:pointer;border:1px solid var(--qp-line);border-radius:13px;overflow-wrap:anywhere}
.qp-evidence summary:hover {background:var(--qp-rail)}
.qp-evidence summary svg {width:15px;height:15px}
.qp-evidence[open] summary svg:last-child {transform:rotate(180deg)}
.qp-evidence pre {margin:10px 0 2px;border-radius:13px;background:var(--qp-rail);color:var(--qp-fg);white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.75 var(--qp-font);padding:14px 17px}
.qp-evidence small {overflow-wrap:anywhere}
.qp-meta {font-size:12px;color:var(--qp-faint);gap:12px;margin-top:8px}
.qp-meta button {padding:3px 6px;font-size:12px}
.qp-review dialog {position:fixed;inset:0;padding:0;margin:auto;width:min(490px,92vw);max-width:92vw;background:var(--qp-raised);border:1px solid var(--qp-line);border-radius:20px;color:var(--qp-fg);max-height:85dvh;box-shadow:0 20px 80px #0002}
.qp-review dialog::backdrop {background:#0004}
.qp-modal {padding:20px 23px 24px}
.qp-modal h2 {font-size:18px;font-weight:640}
.qp-modal p {font-size:13px;line-height:1.7;color:var(--qp-secondary);margin:9px 0 18px}
.qp-review .qp-modal .qp-doc {width:100%;justify-content:space-between;text-align:left;padding:12px 7px;border-top:1px solid var(--qp-line);border-radius:5px}
.qp-doc b {display:block;font-weight:600;font-size:14px}
.qp-doc small {display:block;font-size:12px;white-space:normal;overflow-wrap:anywhere}
.qp-doc span:last-child {font-size:12px}
.qp-review .qp-modal .qp-check {background:var(--qp-contrast);color:var(--qp-inverse);padding:9px 16px;border-radius:30px}
.qp-checks h3 {padding:20px 0 9px;font-size:16px;font-weight:600}
.qp-checks details {padding:10px 0;border-top:1px solid var(--qp-line)}
.qp-checks summary {cursor:pointer;font-size:13px}
@media(max-width:680px){
 .qp-rbar {padding:8px 10px;min-height:50px}
 .qp-rleft {gap:6px}.qp-rtitle {font-size:15px}
 .qp-rtools {gap:0}.qp-rtools button {padding:6px;font-size:12px;gap:4px}
 .qp-composer-wrap,.qp-exchange {width:calc(100% - 24px)}
 .qp-composer {padding:14px 10px 10px;border-radius:22px}
 .qp-composer-wrap h1 {font-size:23px;margin-bottom:24px}
 .qp-pickers {flex-wrap:wrap;gap:5px}
 .qp-pickers label {padding:5px 7px;gap:4px}
 .qp-pickers label svg {display:none}
 .qp-pickers label input {width:70px}.qp-pickers label:nth-child(2) input {width:61px}
 .qp-disclaimer {font-size:11px;padding:9px 8px}
 .qp-start .qp-suggestions,.qp-suggestions {gap:5px;margin-top:10px}
 .qp-suggestions button,.qp-start .qp-suggestions button {font-size:12px;padding:5px 7px}
 .qp-modal {padding:16px}.qp-doc {flex-wrap:wrap}
 .qp-exchange {font-size:15px}.qp-rstage.qp-start{padding-bottom:8vh}
}
@media(max-width:480px){.qp-rtools button:not(:last-child) svg {display:none}.qp-rtools button:last-child {padding:6px}}
@media(max-height:560px){.qp-rstage.qp-start {padding-block:5px}.qp-composer-wrap h1{font-size:20px;margin-bottom:12px}.qp-start .qp-suggestions {margin-top:10px}}
</style>
