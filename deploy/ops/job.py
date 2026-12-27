"""Installed root-owned outside the checkout. Only systemd may start these fixed jobs."""
import fcntl
import json
import os
import pwd
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

REPO = Path('/opt/tax-credit-agent')
WEB = Path('/var/www/tax-credit')
DATA = Path('/var/lib/tax-ops')
RELEASES = DATA / 'web'
ORIGIN = 'https://github.com/qing1989620/balance-tool.git'
PY = '/opt/venv/bin/python'
NODE = '/opt/node-v24.15.0-linux-x64/bin'
ACTIONS = ('check','backup','deploy','auto','rollback','restart','reload','policies','enable','pause',
           'webrestart','dnsflush','timesync','journal','scheduler','syslog')
PHASE = '准备'
ENV = dict(PATH='/usr/sbin:/usr/bin:/sbin:/bin', LANG='C.UTF-8', HOME='/root', GIT_TERMINAL_PROMPT='0')


def run(*args, cwd='/', timeout=120, **kw):
    return sp.run(args, cwd=cwd, timeout=timeout, check=True, env=ENV, **kw)


def git(*args):
    return run('git','-c','core.hooksPath=/dev/null','-c','http.version=HTTP/1.1',*args,
               cwd=REPO, stdout=sp.PIPE, timeout=80).stdout.decode().strip()


def read(name, default):
    file = DATA / name
    return json.loads(file.read_text()) if file.exists() else default


def write(name, value):
    file = DATA / (name + '.tmp')
    file.write_text(json.dumps(value, ensure_ascii=False))
    file.replace(DATA / name)


def phase(msg):
    global PHASE
    PHASE = msg
    print(msg, flush=True)
    jobs = read('jobs.json', [])
    if jobs and jobs[0]['status']=='running':
        jobs[0]['detail'] = msg
        write('jobs.json',jobs)


def revision():
    return git('rev-parse','HEAD')


def health():
    for _ in range(25):
        try:
            with urllib.request.urlopen('http://127.0.0.1:8000/healthz',timeout=2) as r:
                if json.load(r).get('status')=='ok':
                    run('curl','-fsS','--max-time','5','--resolve','arllm.cn:443:127.0.0.1',
                        'https://arllm.cn/','-o','/dev/null',timeout=8)
                    return
        except (OSError, ValueError, sp.SubprocessError):
            pass
        time.sleep(1)
    raise RuntimeError('健康检查未通过')


def backup():
    phase('创建数据库快照并校验')
    run('/opt/backup-db.sh',umask=0o077)
    state=read('release.json',{})
    state['backup']=int(time.time())
    write('release.json',state)


def build(sha):
    phase('隔离测试后端与构建前端')
    with tempfile.TemporaryDirectory(dir='/var/lib/tax-build') as tmp:
        path=Path(tmp)
        os.chown(path,pwd.getpwnam('tax-build').pw_uid,-1)
        def isolated(*args, cwd=path, data=None):
            run('systemd-run','--quiet','--wait','--pipe','--collect','--uid=tax-build',
                '--working-directory='+str(cwd),'--setenv=PATH='+NODE+':/usr/bin:/bin',
                '--setenv=HOME=/var/lib/tax-build','-p','NoNewPrivileges=yes','-p','ProtectSystem=strict',
                '-p','PrivateTmp=yes','-p','ProtectHome=yes',
                '-p','InaccessiblePaths=/opt/tax-credit-agent /opt/tax-data /run/tax-agent /var/lib/tax-console','-p','ReadWritePaths=/var/lib/tax-build',
                '-p','MemoryMax=900M','-p','RuntimeMaxSec=420',*args,timeout=450,input=data)
        archive=run('git','archive',sha,cwd=REPO,stdout=sp.PIPE).stdout
        isolated('/usr/bin/tar','-xf','-',data=archive)
        isolated(PY,'-m','pytest','-q',cwd=path/'backend')
        isolated(NODE+'/npm','ci','--ignore-scripts','--no-audit','--no-fund','--prefer-offline',
                 '--fetch-retries=2','--fetch-timeout=40000',cwd=path/'frontend')
        isolated(NODE+'/npm','run','build',cwd=path/'frontend')
        dist=path/'frontend/dist'
        if dist.is_symlink() or dist.resolve()!=dist or not (dist/'index.html').is_file():
            raise RuntimeError('无效静态目录')
        if any(p.is_symlink() or not (p.is_dir() or p.is_file()) for p in dist.rglob('*')):
            raise RuntimeError('不接受特殊文件')
        if not (RELEASES/sha).exists():
            stage=RELEASES/(sha+'.build')
            if stage.exists():
                shutil.rmtree(stage)
            shutil.copytree(dist,stage,copy_function=shutil.copyfile)
            stage.rename(RELEASES/sha)


def publish_web(sha):
    # Content-addressed chunks from the previous page remain available to open tabs.
    src=RELEASES/sha
    if not (src/'index.html').is_file():
        raise RuntimeError('缺少静态版本')
    run('rsync','-r','--chmod=Du=rwx,Dgo=rx,Fu=rw,Fgo=r','--exclude=/index.html',str(src)+'/',str(WEB)+'/')
    tmp=WEB/'.tax-index.new'
    shutil.copyfile(src/'index.html',tmp)
    tmp.chmod(0o644)
    tmp.replace(WEB/'index.html')


def activate(new,old,rollback=False):
    if not (RELEASES/old).exists():
        shutil.copytree(WEB,RELEASES/old,symlinks=True)
    backup()
    phase('切换程序版本')
    try:
        if rollback:
            git('switch','--detach',new)
        else:
            if not git('branch','--show-current'):
                git('switch','main')
            git('merge','--ff-only',new)
        if revision()!=new:
            raise RuntimeError('未切换到目标版本')
        publish_web(new)
        run('systemctl','restart','tax-api.service')
        phase('验证 API 和 HTTPS 首页')
        health()
    except Exception:
        phase('发布失败，恢复上一版')
        git('switch','--detach',old)
        publish_web(old)
        run('systemctl','restart','tax-api.service')
        health()
        raise
    state=read('release.json',{})
    state.update(current=new,previous=old,published=int(time.time()))
    write('release.json',state)


def release(action):
    old=revision()
    if git('status','--porcelain','--untracked-files=no'):
        phase('服务器有未提交的修改，已保留现场')
        raise RuntimeError('dirty')
    state=read('release.json',{})
    if action=='rollback':
        new=state.get('previous','')
        if not re.fullmatch('[a-f0-9]{40}',new) or not (RELEASES/new/'index.html').is_file():
            phase('没有可回滚版本')
            raise RuntimeError('no snapshot')
        run('systemctl','disable','--now','tax-update.timer')
        activate(new,old,True)
        return '已恢复上一版，自动更新已暂停'
    phase('检查 GitHub main')
    git('fetch','--no-tags','--no-recurse-submodules',ORIGIN,'refs/heads/main')
    new=git('rev-parse','FETCH_HEAD^{commit}')
    git('merge-base','--is-ancestor',old,new)
    git('merge-base','--is-ancestor','main',new)
    state.update(current=old,remote=new,checked=int(time.time()))
    write('release.json',state)
    if new==old:
        return '已是最新版本'
    if action=='check':
        return '可更新至 '+new[:8]
    changed=git('diff','--no-renames','--name-only','-z',old,new).split('\0')
    if any(p.startswith(('deploy/','scripts/','.git','backend/.env','backend/data/app.db','backend/data/policy_watch_state.json'))
           or p.endswith('requirements.txt') for p in changed):
        phase('涉及部署脚本、环境或依赖，请由主机管理员核对后升级')
        raise RuntimeError('manual update')
    if any(row.startswith(('120000','160000')) for row in git('ls-tree','-r',new).splitlines()):
        raise RuntimeError('不允许符号链接或子模块')
    if shutil.disk_usage('/opt').free<2*1024**3:
        phase('可用空间低于 2 GiB，暂停发布')
        raise RuntimeError('space')
    build(new)
    if revision()!=old or git('status','--porcelain','--untracked-files=no'):
        raise RuntimeError('版本已变更')
    activate(new,old)
    return '发布成功 '+new[:8]


def main(action):
    if action in ('check','auto','deploy','rollback'):
        return release(action)
    if action=='backup':
        backup()
    elif action=='restart':
        run('systemctl','restart','tax-api.service')
        health()
    elif action=='reload':
        run('/usr/sbin/nginx','-t')
        run('systemctl','reload','nginx.service')
    elif action=='webrestart':
        run('/usr/sbin/nginx','-t')
        run('systemctl','restart','nginx.service')
        health()
    elif action=='dnsflush':
        run('/usr/bin/resolvectl','flush-caches')
    elif action=='journal':
        run('/usr/bin/journalctl','--rotate')
    elif action in ('timesync','scheduler','syslog'):
        unit={'timesync':'chrony.service','scheduler':'cron.service','syslog':'rsyslog.service'}[action]
        run('systemctl','restart',unit)
        run('systemctl','is-active','--quiet',unit)
    elif action=='policies':
        run('systemctl','start','tax-policy-watch.service',timeout=550)
    elif action in ('enable','pause'):
        run('systemctl','enable' if action=='enable' else 'disable','--now','tax-update.timer')
    return '执行成功'


if __name__=='__main__':
    action=sys.argv[1]
    if action not in ACTIONS:
        raise SystemExit(2)
    RELEASES.mkdir(exist_ok=True,mode=0o700)
    lock=(DATA/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX)
    jobs=read('jobs.json',[])[:29]
    if jobs and jobs[0]['status']=='running':
        jobs[0].update(status='failed',detail='上次操作意外中断，请核查')
    job={'task':action,'time':int(time.time()),'status':'running','detail':'启动中'}
    jobs.insert(0,job)
    write('jobs.json',jobs)
    try:
        result=main(action)
        job.update(status='done',detail=result)
    except Exception:
        job.update(status='failed',detail=PHASE+'，请核查服务日志')
        raise
    finally:
        write('jobs.json',jobs)
