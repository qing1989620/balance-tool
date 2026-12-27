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
const { db, put } = await load('store.js')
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
  reload: ['重载 Nginx', '检查配置通过后平滑重载整台主机的 Web 服务'],
  webrestart: ['重启 Nginx', '检查配置后重启主机 Web 服务，所有站点可能短暂中断'],
  dnsflush: ['刷新 DNS 缓存', '清空主机解析器的缓存，不修改 DNS 配置'],
  timesync: ['重启时间同步', '重启 chrony 服务并检查运行状态'],
  journal: ['轮转系统日志', '关闭当前日志段、开启新段，不清除历史日志'],
  scheduler: ['重启 Cron', '重启主机的定时任务调度器，不更改任务表'],
  syslog: ['重启系统日志服务', '重启 rsyslog 并检查运行状态'],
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
// Permissions are held by the gateway, isolated per authenticated session.
put('model',null)
const levels=['read','platform','host']
const hostTasks=new Set(['reload','webrestart','dnsflush','timesync','journal','scheduler','syslog'])
const required=id=>id==='status'?'read':hostTasks.has(id)?'host':'platform'
const grants=new Map()
function reset(actor) {
  grants.delete(actor)
  db.prepare("UPDATE approvals SET status='invalid' WHERE actor=? AND status='pending'").run(actor)
}
function access(actor) {
  const grant=grants.get(actor)
  if (grant && Date.now()>=grant.until) {
    reset(actor)
    audit(actor,'scope_read','expired')
  }
  return grants.get(actor) || {level:'read',until:0}
}
function authorize(actor,operation) {
  const current=access(actor)
  if(!Object.hasOwn(tasks,operation)||levels.indexOf(current.level)<levels.indexOf(required(operation))){
    audit(actor,'scope','denied')
    throw new AppError(403, required(operation)==='host'?'请先授权整机运维':'请先授权平台运维')
  }
  return current
}
const revisions=new Map()
const catalogue = Object.entries(tasks).map(([id,[name,description]])=>{
  const action=buildAction({id,name,description,enabled:true,path:'/'+id,params:[],method:id==='status'?'GET':'POST'})
  db.prepare('INSERT INTO actions VALUES (?,?)').run(id,JSON.stringify(action))
  revisions.set(id, action.revision)
  return {id,name,description,level:required(id)}
})
async function handle(path,body) {
  const actor=body.actor
  if (!/^[a-zA-Z0-9_-]{1,64}$/.test(actor)) throw new AppError(403,'操作人无效')
  const grant=access(actor)
  if (path==='/scope') {
    if (!levels.includes(body.level)) throw new AppError(400,'权限档位无效')
    reset(actor)
    if(body.level!=='read') grants.set(actor,{level:body.level,until:Date.now()+900000})
    audit(actor,'scope_'+body.level,body.level==='read'?'revoked':'granted')
    return {text:body.level==='read'?'已恢复只读，未审批任务已失效。':'已授权 15 分钟，切换前的待办已失效。',...access(actor)}
  }
  if (path==='/inspect') {
    const services={}
    for(const unit of ['nginx','tax-api','tax-agent','cron','chrony','rsyslog','systemd-resolved']) {
      try {
        services[unit]=Object.fromEntries(command('/usr/bin/systemctl',['show',unit+'.service','-p','ActiveState,MemoryCurrent,NRestarts,TasksCurrent'])
          .split('\n').map(line=>line.split('=')))
      } catch {services[unit]={ActiveState:'unknown'}}
    }
    const mem=readFileSync('/proc/meminfo','utf8')
    const kb=name=>Number(mem.match(new RegExp('^'+name+':\\s+(\\d+)','m'))?.[1]||0)
    const disk=statfsSync('/')
    audit(actor,'inspect','succeeded')
    return {services,swapUsedKiB:kb('SwapTotal')-kb('SwapFree'),swapTotalKiB:kb('SwapTotal'),
      freeInodes:disk.ffree,totalInodes:disk.files,rebootSuggested:existsSync('/run/reboot-required')}
  }
  if (path==='/state') {
    const recent=db.prepare('SELECT time,actor,action,outcome,request FROM audit ORDER BY id DESC LIMIT 40').all()
    return { ...status(), catalogue, grant, recent,
      pending:approvalList().filter(a=>a.actor===actor).map(({id,action,created})=>({id,action,created})) }
  }
  if (path==='/chat') {
    if (typeof body.message!=='string'||body.message.length>240) throw new AppError(400,'指令无效')
    const text=body.message.trim()
    const operation=text.slice(1)
    if(!/^\/[a-z]+$/.test(text)||!Object.hasOwn(tasks,operation)) throw new AppError(400,'未知操作')
    const current=authorize(actor,operation)
    if(operation!=='status' && db.prepare("SELECT 1 FROM approvals WHERE actor=? AND operation=? AND status='pending' AND created>=?").get(actor,operation,Date.now()-900000))
      throw new AppError(409,'已有相同任务待审批')
    const scope=catalogue.filter(item=>levels.indexOf(item.level)<=levels.indexOf(current.level)).map(item=>revisions.get(item.id))
    const reply=await chat({mode:'site',message:text},{name:actor,scope})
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
    if (decision==='approve') authorize(actor,task.operation)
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
