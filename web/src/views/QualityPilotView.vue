<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ReviewChat from '@/qualityPilot/ReviewChat.vue'
import { apiGet, apiPost } from '@/apis/base'
import { githubProfileUrl, githubUsername } from '@/githubProfile'

const api = '/api/qualitypilot'
const data = ref({ databases: [], catalog: [], can_create: false })
const source = ref('demo')
const mode = ref('vector')
const kb = ref('')
const chat = ref(null)
const templateId = ref('')
const rows = ref([])
const busy = ref(false)
const loading = ref(false)
const creating = ref(false)
const details = ref(false)
const problem = ref('')
const manifestProblem = ref('')
const note = ref('')
const live = computed(() => source.value === 'knowledge')
const options = computed(() => data.value.databases)
const myLab = computed(() => options.value.find(d => d.mine))
const templates = computed(() => options.value.filter(d => d.can_template && !d.mine))
const ready = computed(() => rows.value.filter(row => row.state === 'ready').length)
const catalog = computed(() => live.value ? rows.value : data.value.catalog)
const shortcutRows = computed(() => data.value.catalog.filter(x => x.status === 'active'))
const draft = ref(sessionStorage.getItem('qp-initial-question') || '')
sessionStorage.removeItem('qp-initial-question')
let version = 0
let alive = true
let timer
function fail(e) {
  return e?.response?.status === 404 ? '未加载质检接口，请确认已启动完整服务并关闭 LITE 模式。' :
    e?.message || '服务连接失败，请稍后重试。'
}
function resetManifest() {
  version++
  clearTimeout(timer)
  manifestProblem.value = ''
  note.value = ''
  rows.value = []
}
async function refresh(remaining = 0) {
  clearTimeout(timer)
  if (!alive || !live.value || !kb.value) return
  const v = ++version
  manifestProblem.value = ''
  try {
    const out = await apiGet(api + '/manifest/' + encodeURIComponent(kb.value))
    if (!alive || v !== version) return
    rows.value = out.rows
    if (remaining && rows.value.some(r => ['pending', 'missing'].includes(r.state))) {
      timer = setTimeout(() => refresh(remaining - 1), 4000)
    }
    if (ready.value === rows.value.length && rows.value.length) note.value = ''
  } catch (e) {
    if (alive && v === version) manifestProblem.value = fail(e)
  }
}
async function load(preferred = '') {
  loading.value = true
  problem.value = ''
  try {
    const out = await apiGet(api + '/options')
    if (!alive) return
    data.value = out
    templateId.value = templates.value.find(x => x.name.includes('README'))?.kb_id || templates.value[0]?.kb_id || ''
    const chosen = preferred || kb.value || myLab.value?.kb_id
    const next = options.value.some(x => x.kb_id === chosen) ? chosen : ''
    if (kb.value === next) await refresh(3)
    else kb.value = next
  } catch (e) { if (alive) problem.value = fail(e) }
  finally { loading.value = false }
}
watch([source,kb], () => {
  resetManifest()
  creating.value = false
  if (live.value) refresh(3)
}, { flush:'sync' })
watch(source, () => { draft.value = ''; details.value = live.value })
async function createLab() {
  if (!templateId.value || busy.value || loading.value || !live.value || !creating.value) return
  loading.value = true
  problem.value = ''
  try {
    const job = await apiPost(api + '/sample', {template_id: templateId.value, confirmed:true})
    if (!alive) return
    creating.value = false
    await load(job.kb_id)
    if (!problem.value && kb.value === job.kb_id) {
      note.value = job.status === 'exists' ? '已使用现有实验库。' : '已提交四份教学规程，可在任务中心查看进度。'
      refresh(45)
    }
  } catch (e) { if (alive) problem.value = fail(e) }
  finally { loading.value = false }
}
async function query(payload) {
  if (live.value && !kb.value) throw new Error('请先选择知识库。')
  try {
    return await apiPost(api + '/query', { ...payload, source: source.value, kb_id: live.value ? kb.value : '', mode: mode.value })
  } catch (e) { throw new Error(fail(e)) }
}
const checks = () => apiGet(api + '/checks')
function selectPair(p,d) {
  if (busy.value) return
  chat.value?.choose(p,d)
  chat.value?.preset('复核需要填写哪张表？')
}
onMounted(() => load())
onBeforeUnmount(() => { alive = false; version++; clearTimeout(timer) })
</script>
<template>
  <div class="qp-view">
    <Teleport defer to="#qp-sidebar-samples">
      <div class="qp-shortcuts">
        <div>常用样例</div>
        <button v-for="row in shortcutRows" :key="row.source" :disabled="busy"
          @click="selectPair(row.product,row.defect)">{{ row.product }}　·　{{ row.defect }}</button>
        <button v-if="shortcutRows.length" :disabled="busy" @click="selectPair('AX100S','D071')">AX100S　·　D071</button>
      </div>
    </Teleport>
    <ReviewChat :key="source + '/' + (live ? kb + '/' + mode : '')" ref="chat"
      :query="query" :checks="checks" :initial="draft" :catalog="catalog" :live="live"
      :disabled="loading || (live && !kb)" @busy="busy = $event" @change="draft = ''">
      <template #source>
        <select class="qp-source" aria-label="数据来源" v-model="source" :disabled="busy || loading">
          <option value="demo">样例回放</option>
          <option value="knowledge">真实知识库</option>
        </select>
      </template>
      <template #setup>
        <div v-if="live || problem" class="qp-settings">
          <div v-if="problem" class="qp-issue" role="alert">{{ problem }}
            <button @click="load()" :disabled="busy || loading">重试</button>
          </div>
          <template v-if="live">
            <div class="qp-line">
              <select class="qp-db" v-model="kb" aria-label="知识库" :disabled="busy || loading">
                <option value="">请选择质检实验库</option>
                <option v-for="db in options" :key="db.kb_id" :value="db.kb_id">{{ db.name }}</option>
              </select>
              <select v-model="mode" aria-label="检索模式" :disabled="busy || loading">
                <option value="vector">向量检索</option><option value="keyword">BM25 关键词</option><option value="hybrid">混合检索</option>
              </select>
              <button @click="load()" :disabled="busy || loading">{{ loading ? '载入中…' : '刷新' }}</button>
              <button v-if="data.can_create && !myLab" :disabled="busy || loading" @click="creating = !creating">{{ creating ? '收起' : '创建实验库' }}</button>
              <button v-if="kb" @click="details=!details" :aria-expanded="details">{{ ready }} / {{ data.catalog.length }} 已核对</button>
            </div>
            <div v-if="creating" class="qp-confirm">
              <b>创建独立的 Milvus 实验库</b>
              <p>只沿用所选库的嵌入模型，不改动原库。四份教学规程将发给对应嵌入服务，可能产生费用。</p>
              <div v-if="templates.length" class="qp-line">
                <select v-model="templateId" aria-label="嵌入模型来源" :disabled="loading">
                  <option v-for="db in templates" :key="db.kb_id" :value="db.kb_id">{{ db.name }}</option>
                </select>
                <button :disabled="!templateId || busy || loading" @click="createLab">确认创建并入库</button>
                <button @click="creating=false" :disabled="loading">取消</button>
              </div>
              <p v-else>请先在智能体扩展中创建已配置嵌入模型的 Milvus 知识库。</p>
            </div>
            <div v-if="manifestProblem" class="qp-issue">{{ manifestProblem }}</div>
            <div v-if="kb && details" class="qp-line qp-context">
              <span>{{ note || '仅核对四份指定样例。更换知识库或检索模式会清空本页的复核记录。' }}</span>
              <RouterLink v-if="data.can_create" :to="'/extensions/knowledgebase/' + encodeURIComponent(kb)">查看文件 ↗</RouterLink>
            </div>
            <p v-if="!kb && !creating">请先选择已导入样例的知识库，或请管理员准备实验库。</p>
          </template>
        </div>
      </template>
      <template #credit>
        <a class="qp-credit" :href="githubProfileUrl" target="_blank" rel="noopener noreferrer">作者 @{{ githubUsername }}</a>
      </template>
    </ReviewChat>
  </div>
</template>
<style scoped>
.qp-view {height:100%;min-height:0;min-width:0;background:var(--qp-canvas)}
.qp-shortcuts {font-family:var(--qp-font)}
.qp-shortcuts div {color:var(--qp-secondary);font-size:12px;margin:0 12px 8px}
.qp-shortcuts button {display:block;color:var(--qp-fg);padding:8px 12px;width:100%;border:0;background:transparent;border-radius:9px;font-size:13px;text-align:left;cursor:pointer}
.qp-shortcuts button:hover {background:var(--qp-hover)}
.qp-source,.qp-settings select,.qp-settings button {border:1px solid var(--qp-line);padding:6px 10px;background:var(--qp-raised);color:var(--qp-fg);font:13px/1.6 var(--qp-font);border-radius:11px;max-width:100%;cursor:pointer}
.qp-source {border:0;color:var(--qp-secondary);background:var(--qp-rail);border-right:7px solid transparent}
.qp-settings {font-size:13px;color:var(--qp-secondary);padding:4px clamp(12px,3vw,32px) 10px;margin:auto;width:100%;max-width:1100px;overflow:auto;max-height:33vh;flex-shrink:0}
.qp-settings p {margin:7px 0 0;color:var(--qp-secondary)}
.qp-settings select {max-width:min(100%,320px)}
.qp-settings button:hover {background:var(--qp-hover)}
.qp-settings button:disabled,.qp-source:disabled {opacity:.55}
.qp-line {display:flex;align-items:center;gap:9px;flex-wrap:wrap}
.qp-context {margin-top:9px;font-size:12px}
.qp-context a,.qp-credit {color:var(--qp-secondary);text-decoration:underline;text-underline-offset:3px}
.qp-credit {margin-left:6px;white-space:nowrap}
.qp-credit:hover,.qp-context a:hover {color:var(--qp-fg)}
.qp-confirm,.qp-issue {margin:9px 0;padding:12px 16px;border-radius:14px;background:var(--qp-rail);line-height:1.8}
.qp-confirm .qp-line {margin-top:10px}
.qp-issue {background:var(--qp-caution);color:var(--qp-warning)}
.qp-issue button {margin-left:7px}
@media(max-width:590px){.qp-source{padding:6px 3px;font-size:12px}.qp-settings{max-height:31dvh}}
</style>
