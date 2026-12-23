<script setup>
import { onMounted, ref } from 'vue'
import { githubProfileUrl, githubUsername } from '@/githubProfile'
import { useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { useInfoStore } from '@/stores/info'
import { healthApi } from '@/apis/system_api'
import UserInfoComponent from '@/components/UserInfoComponent.vue'
import { ArrowUp, ArrowUpRight, BookOpen, MessageCirclePlus, ClipboardList } from 'lucide-vue-next'

const router = useRouter()
const user = useUserStore()
const info = useInfoStore()
const loading = ref(true)
const offline = ref(false)
const prompt = ref('')
const docs = 'https://sunrise927.github.io/KnowledgePilot/'
async function connect() {
  loading.value = true
  offline.value = false
  try {
    const res = await healthApi.checkHealth()
    if (res.status !== 'ok') throw new Error()
    await info.loadInfoConfig()
  } catch { offline.value = true }
  finally { loading.value = false }
}
function openReview() {
  if (prompt.value.trim()) sessionStorage.setItem('qp-initial-question', prompt.value.trim())
  else sessionStorage.removeItem('qp-initial-question')
  router.push('/quality')
}
function enter(e) {
  if (e.key !== 'Enter' || e.shiftKey || e.isComposing || e.keyCode === 229) return
  e.preventDefault()
  openReview()
}
onMounted(connect)
</script>
<template>
  <div class="qp-landing">
    <header>
      <div class="qp-logo"><img src="../qualityPilot/mark.svg" alt="" />QualityPilot</div>
      <nav>
        <a :href="githubProfileUrl" target="_blank" rel="noopener noreferrer" :aria-label="'GitHub · @' + githubUsername">GitHub <ArrowUpRight :size="15"/></a>
        <UserInfoComponent v-if="user.isLoggedIn" :show-button="true" />
        <RouterLink v-else class="qp-login" to="/login">登录</RouterLink>
      </nav>
    </header>
    <main>
      <p v-if="loading" role="status">正在连接服务…</p>
      <div v-else-if="offline" role="alert">
        <h1>暂时无法连接服务</h1>
        <p>请确认 API 已启动，再试一次。</p>
        <nav><button class="qp-login" @click="connect">重试</button><a :href="docs" target="_blank" rel="noopener noreferrer">使用帮助</a></nav>
      </div>
      <template v-else>
        <h1>今天想核对什么？</h1>
        <form @submit.prevent="openReview">
          <textarea v-model="prompt" @keydown="enter" rows="2" maxlength="400" aria-label="输入质检问题" placeholder="例如，复核记录要填哪张表？"></textarea>
          <div class="qp-form-bottom">
            <span>进入质检复核后，可选择型号和缺陷码</span>
            <button aria-label="进入质检复核" title="进入质检复核" class="qp-login"><ArrowUp :size="21"/></button>
          </div>
        </form>
        <nav class="qp-links">
          <button @click="openReview"><ClipboardList :size="16"/>质检复核</button>
          <RouterLink to="/agent"><MessageCirclePlus :size="16"/>智能体对话</RouterLink>
          <RouterLink to="/extensions"><BookOpen :size="16"/>{{ user.isAdmin ? '知识库与扩展' : '智能体扩展' }}</RouterLink>
        </nav>
      </template>
    </main>
    <footer>
      <a :href="githubProfileUrl" target="_blank" rel="noopener noreferrer">QualityPilot · 作者 @{{ githubUsername }}</a>
      <a :href="docs" target="_blank" rel="noopener noreferrer">上游文档</a>
    </footer>
  </div>
</template>
<style scoped>
.qp-landing {display:flex;flex-direction:column;background:var(--qp-canvas);color:var(--qp-fg);font:14px/1.6 var(--qp-font);min-height:100vh;min-height:100dvh}
.qp-landing :is(header,nav,a,button,footer,.qp-logo,.qp-form-bottom) {display:flex;align-items:center;gap:9px;justify-content:center}
.qp-landing header {justify-content:space-between;padding:17px clamp(18px,3vw,40px)}
.qp-logo {font-size:20px;font-weight:650;letter-spacing:-.6px}
.qp-logo img {width:33px;height:33px}
.qp-landing a,.qp-landing button {border:0;background:transparent;color:inherit;font:inherit;border-radius:26px;cursor:pointer;text-decoration:none;white-space:nowrap}
.qp-landing header nav {gap:20px}
.qp-landing .qp-login {background:var(--qp-contrast);color:var(--qp-inverse);padding:7px 20px;font-weight:550}
.qp-landing .qp-login:hover {opacity:.84}
.qp-landing main {width:min(730px,90%);text-align:center;margin:auto;padding:44px 0 12vh}
.qp-landing h1 {margin:0 auto 31px;color:inherit;font-size:clamp(24px,2.6vw,32px);font-weight:580;letter-spacing:-.7px}
.qp-landing form {border:1px solid var(--qp-line);border-radius:26px;padding:16px 15px 12px 21px;box-shadow:var(--qp-shadow);background:var(--qp-raised)}
.qp-landing form:focus-within {border-color:var(--gray-300)}
.qp-landing textarea {width:100%;border:0;outline:0;resize:none;font:16px/1.6 var(--qp-font);color:inherit;background:none}
.qp-landing .qp-form-bottom {justify-content:space-between;color:var(--qp-secondary);font-size:13px;text-align:left}
.qp-landing .qp-form-bottom button {width:36px;height:36px;border-radius:50%;padding:0;flex-shrink:0}
.qp-landing .qp-links {flex-wrap:wrap;margin-top:22px;gap:9px}
.qp-landing .qp-links :is(button,a) {font-size:13px;padding:8px 14px;border:1px solid var(--qp-line);color:var(--qp-secondary)}
.qp-landing .qp-links :is(button,a):hover {background:var(--qp-hover);color:var(--qp-fg)}
.qp-landing footer {gap:19px;flex-wrap:wrap;padding:16px;color:var(--qp-secondary);font-size:12px}
.qp-landing footer a:hover {text-decoration:underline}
@media(max-width:510px){.qp-landing header nav{gap:10px}.qp-logo{font-size:17px}.qp-landing header nav>a:first-child{display:none}.qp-landing .qp-links{gap:6px}.qp-landing .qp-links :is(button,a){padding:7px 10px;font-size:12px}.qp-landing .qp-links svg{display:none}}
</style>
