// Pinned upstream. Do not start its public demo server or expose its configuration endpoints.
import http from 'node:http'
import { readFileSync, unlinkSync, chmodSync, existsSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import os from 'node:os'
import { statfsSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'

const upstream = process.env.TAX_CONSOLE_DIR || '/opt/tax-agent/upstream'
const load = file => import(pathToFileURL(resolve(upstream, file)))
const { db, put, setting } = await load('store.js')
const { buildAction, approvalList, decide, AppError, audit } = await load('gateway.js')
const { chat } = await load('agent.js')
const socket = process.env.TAX_SOCKET || '/run/tax-agent/ops.sock'
const statusDir = process.env.TAX_STATUS || '/var/lib/tax-ops'
const tasks = {
  status: ['服务器状态', '查看内存、磁盘、负载和服务状态'],
  check: ['检查更新', '从 GitHub 检查 main 分支是否有可部署版本'],
  backup: ['备份数据库', '使用 SQLite 在线快照并检查完整性'],
  deploy: ['更新平台', '拉取 main 最新提交，测试和构建成功后发布'],
  rollback: ['回滚版本', '暂停自动更新并恢复上一版程序与前端，保留现有业务数据'],
  restart: ['重启接口服务', '短暂中断 API，随后检查服务健康状态'],
  reload: ['重载 Nginx', '检查配置通过后平滑重载'],
  policies: ['检查政策变化', '运行政策原文监测，不修改计算规则'],
  enable: ['开启自动更新', '每 15 分钟检查 main 分支，满足发布条件时更新'],
  pause: ['暂停自动更新', '停止定时检查，正在执行的任务会继续']
}
const env = { PATH: '/usr/sbin:/usr/bin:/sbin:/bin', LANG: 'C' }
const command = (cmd, args) => execFileSync(cmd, args, {env, stdio:['ignore','pipe','pipe'], timeout:3000, encoding:'utf8'}).trim()
function status() {
  const disk = statfsSync('/')
  const services = {}
  for (const service of ['tax-api.service','nginx.service','tax-policy-watch.timer','tax-update.timer']) {
    try { services[service] = command('/usr/bin/systemctl', ['show',service,'-p','ActiveState','--value']) }
    catch { services[service] = 'unknown' }
  }
  let mem = os.freemem()
  if (existsSync('/proc/meminfo')) mem = Number(readFileSync('/proc/meminfo','utf8').match(/MemAvailable:\s+(\d+)/)?.[1] || 0)*1024
  const read = (file, fallback) => {
    try { return JSON.parse(readFileSync(resolve(statusDir,file),'utf8')) } catch { return fallback }
  }
  return { services, cores:os.cpus().length, load:os.loadavg(), uptime:os.uptime(), memory:os.totalmem(),
    available:mem, disk:disk.blocks*disk.bsize, free:disk.bavail*disk.bsize,
    release:read('release.json',{}), jobs:read('jobs.json',[]) }
}

// Gateway's HTTP target lives on loopback, with a fresh capability per process.
// No user-supplied host, route, shell string or service unit enters execFileSync.
const key = randomBytes(32).toString('hex')
process.env.SITE_AGENT_SITE_LOCAL = key
function send(res, code, data) {
  res.writeHead(code, {'Content-Type':'application/json','Cache-Control':'no-store'})
  res.end(JSON.stringify(data))
}
const target = http.createServer((req,res) => {
  const id = req.url.slice(1)
  if (req.headers.authorization !== 'Bearer '+key || !Object.hasOwn(tasks,id)) return send(res,403,{})
  if (req.method==='GET' && id==='status') return send(res,200,status())
  if (req.method!=='POST'||id==='status') return send(res,405,{})
  try {
    command('/usr/bin/sudo',['-n','/usr/bin/systemctl','--no-block','start','tax-job@'+id+'.service'])
    send(res,200,{queued:true, task:id})
  } catch { send(res,503,{}) }
})
await new Promise(resolve => target.listen(0,'127.0.0.1',resolve))
db.exec("UPDATE approvals SET status='invalid' WHERE status IN ('running','pending'); DELETE FROM actions;")
put('site',{origin:'http://127.0.0.1:'+target.address().port,header:'Authorization',secretEnv:'SITE_AGENT_SITE_LOCAL',revision:key.slice(0,10)})
put('model',process.env.SITE_AGENT_MODEL_DEEPSEEK ? {
  url:'https://api.deepseek.com/chat/completions',name:process.env.TAX_MODEL || 'deepseek-chat',secretEnv:'SITE_AGENT_MODEL_DEEPSEEK'
}:null)
const catalogue = Object.entries(tasks).map(([id,[name,description]])=>{
  const action=buildAction({id,name,description,enabled:true,path:'/'+id,params:[],method:id==='status'?'GET':'POST'})
  db.prepare('INSERT INTO actions VALUES (?,?)').run(id,JSON.stringify(action))
  return {id,name,description}
})
const aliases = new Map([['查看服务器状态','status'],['查看服务器','status'],['查询负载','status'],['查看磁盘','status'],
  ['查看内存','status'],['立即备份','backup'],['备份','backup'],['立即更新','deploy'],['更新网站','deploy'],
  ['自动更新','enable'],['停止自动更新','pause'],['重启后端','restart'],['重启服务','restart'],['回滚','rollback']])
for (const item of catalogue) aliases.set(item.name.toLowerCase().replaceAll(' ',''),item.id)
async function handle(path,body) {
  const actor=body.actor
  if (!/^[a-zA-Z0-9_-]{1,64}$/.test(actor)) throw new AppError(403,'操作人无效')
  if (path==='/state') {
    const recent=db.prepare('SELECT time,actor,action,outcome,request FROM audit ORDER BY id DESC LIMIT 40').all()
    return { ...status(), catalogue, model:!!setting('model'), recent,
      pending:approvalList().filter(a=>a.actor===actor).map(({id,action,created})=>({id,action,created})) }
  }
  if (path==='/chat') {
    if (typeof body.message!=='string'||body.message.length>240) throw new AppError(400,'指令无效')
    const text=body.message.trim()
    const alias=aliases.get(text.toLowerCase().replace(/^(请帮我|请|帮我)/,'').replace(/[。！!？?\s]/g,''))
    if (!alias && !/^\/[a-z]+$/.test(text) && !setting('model')) {
      throw new AppError(400,'未识别指令。可以输入“查看服务器状态”“备份数据库”，或选择下方操作。')
    }
    if (db.prepare("SELECT count(*) AS n FROM approvals WHERE actor=? AND status='pending' AND created>=?").get(actor,Date.now()-900000).n>=8)
      throw new AppError(429,'待审批任务较多，请先处理已有任务')
    const reply=await chat({mode:'site',message:alias?'/'+alias:text},{name:actor,scope:null})
    if (reply.status==='succeeded' && reply.action===tasks.status[0]) {
      const s=status()
      const percent=(free,total)=>Math.round(100*(1-free/total))+'%'
      return {status:reply.status,action:reply.action,text:'1 分钟负载 '+s.load[0].toFixed(2)+' · 内存占用 '+percent(s.available,s.memory)+' · 磁盘占用 '+percent(s.free,s.disk)+' · API '+s.services['tax-api.service']}
    }
    return {status:reply.status,text:reply.text,action:reply.action}
  }
  if (path==='/decide') {
    const {request_id:id,decision}=body
    if (!['approve','reject'].includes(decision)||!approvalList().some(a=>a.id===id&&a.actor===actor)) throw new AppError(409,'任务已处理、已过期或不属于当前账号')
    const task=db.prepare('SELECT operation FROM approvals WHERE id=?').get(id)
    audit(actor,task.operation,decision==='approve'?'confirmed':'cancelled',id)
    const reply=await decide(id,decision==='approve')
    return {status:reply.status,text:decision==='approve'?'已交给系统调度，请查看任务记录确认结果。':'已取消任务'}
  }
  throw new AppError(404,'操作不存在')
}
if (existsSync(socket)) unlinkSync(socket)
const server=http.createServer(async(req,res)=>{
  try {
    if(req.method!=='POST') return send(res,405,{})
    let raw=''
    req.setEncoding('utf8')
    for await(const chunk of req) {
      raw+=chunk
      if(raw.length>2048) return send(res,413,{})
    }
    send(res,200,await handle(req.url,JSON.parse(raw)))
  } catch(e) { send(res,e instanceof AppError?e.status:500,{error:e instanceof AppError?e.message:'运维操作未完成'}) }
})
server.listen(socket,()=>{if(process.platform!=='win32') chmodSync(socket,0o660)})
