# SPDX-License-Identifier: BSD-2-Clause-Patent
"""Read-only preflight and release-independent plan for the TB323FU launcher."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from pathlib import Path
import hashlib, json, os, platform, re, shutil, subprocess
from typing import Callable

CONTRACT = json.loads(Path(__file__).with_name('contract.json').read_text(encoding='utf-8'))
HOST_TOOLS = ('git','python3','brew','xcodebuild','xcrun','adb','fastboot','dtc','fdtput','mcopy','cmake','ninja','unifdef','flex','timeout','ipsw','rustup')

@dataclass(frozen=True)
class Check:
    name: str
    status: str  # pass, blocked, review, unknown
    detail: str

@dataclass(frozen=True)
class Result:
    ok: bool
    stdout: str = ''

Runner = Callable[[list[str]], Result]

def run_readonly(args: list[str]) -> Result:
    """Allow only fixed diagnostics. No shell expansion, root, reboot or flash."""
    if not args: return Result(False)
    exe = args[0]
    allowed = (exe == 'adb' and (args[1:] == ['devices','-l'] or
               len(args) == 6 and args[1] == '-s' and args[3:5] == ['shell','getprop'] and
               args[5] in ('ro.product.model','ro.build.display.id','ro.boot.hardware.sku'))) or \
              (exe == 'xcrun' and args[1:] == ['--sdk','iphoneos','--show-sdk-path'])
    if not allowed: raise ValueError('read-only command not allowlisted')
    if not shutil.which(exe): return Result(False)
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=12, check=False)
        return Result(p.returncode == 0, p.stdout.strip())
    except (OSError, subprocess.TimeoutExpired): return Result(False)

def parse_adb_devices(out: str) -> list[tuple[str,str,bool]]:
    rows=[]
    for line in out.splitlines():
        if not line.strip() or line.startswith(('List of devices','*','adb server')): continue
        fields=line.split()
        if len(fields) >= 2: rows.append((fields[0],fields[1],any(x.startswith('usb:') for x in fields[2:])))
    return rows

def model_matches(value: str) -> bool:
    # Require exact token; not a generic 'baldur', marketing name, or substitute board.
    return bool(re.search(r'(?<![A-Za-z0-9])TB323FU(?![A-Za-z0-9])',value,re.I))

def device_checks(run: Runner = run_readonly) -> list[Check]:
    res=run(['adb','devices','-l'])
    if not res.ok: return [Check('ADB 设备','unknown','adb 不可用、超时或查询失败')]
    rows=parse_adb_devices(res.stdout)
    if len(rows) != 1: return [Check('ADB 设备','blocked',f'要求唯一设备；检测到 {len(rows)} 台')]
    serial,state,is_usb=rows[0]
    if state != 'device': return [Check('ADB 设备','blocked',f'设备未就绪（{state}）')]
    if not is_usb or ':' in serial or serial.startswith('emulator-'): return [Check('ADB 设备','blocked','拒绝网络设备和模拟器，请使用实体平板 USB')]
    def prop(name): return run(['adb','-s',serial,'shell','getprop',name])
    model=prop('ro.product.model'); fw=prop('ro.build.display.id')
    if not model.ok or not model_matches(model.stdout):
        return [Check('机型','blocked','无法确认 TB323FU；拒绝为其他机型安排操作')]
    detail='TB323FU（ADB 返回机型，非独立硬件鉴定）'
    known_fw=fw.ok and bool(fw.stdout)
    # Do not export raw model properties, serial, unique identifiers, or arbitrary device output.
    return [Check('机型','pass',detail),Check('固件及区域','review','固件可读取，须与上游支持版本核对' if known_fw else '无法读取固件，需人工确认'),Check('容量/备份/恢复','review','需核实内存与存储版本、至少 55 GiB 可用、备份已验证可恢复；未自动证明'),Check('Root / 解锁','review','仅完成普通 ADB 查询；不自动 root、解锁或重启')]

def file_digest(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def contract_check(root: Path) -> Check:
    bad=[]
    for rel,digest in CONTRACT['files'].items():
        p=root/rel
        try:
            if not p.is_file() or not p.resolve().is_relative_to(root.resolve()) or file_digest(p)!=digest: bad.append(rel)
        except OSError: bad.append(rel)
    return Check('上游接口契约','blocked' if bad else 'pass','需要重新审查：'+', '.join(bad) if bad else '已匹配固定上游脚本及说明；不代表构建已验证')

def host_checks(root: Path, run: Runner=run_readonly) -> list[Check]:
    mac=platform.system()=='Darwin' and platform.machine()=='arm64'
    checks=[Check('构建主机','pass' if mac else 'blocked','Apple Silicon macOS' if mac else '上游完整构建需要 Apple Silicon Mac；当前仅支持预览与测试')]
    try:
        free=shutil.disk_usage(root).free
        checks.append(Check('主机剩余空间','pass' if free>=CONTRACT['host_free_gb']*10**9 else 'blocked',f'{free/10**9:.1f} GB 可用；建议至少 100 GB'))
    except OSError: checks.append(Check('主机剩余空间','unknown','无法取得所选目录空间'))
    missing=[x for x in HOST_TOOLS if not shutil.which(x)]
    checks.append(Check('命令行工具','review' if missing else 'pass','缺少: '+', '.join(missing) if missing else '基础命令存在；不代表版本和 SDK 全部正确'))
    if mac:
        sdk=run(['xcrun','--sdk','iphoneos','--show-sdk-path'])
        checks.append(Check('Xcode / iOS SDK','pass' if sdk.ok and sdk.stdout else 'blocked','SDK 可定位' if sdk.ok and sdk.stdout else '需完整 Xcode 和 iOS SDK'))
    return checks

STEPS={
 'install': [('01','主机环境与上游固定版本检查','只读预检；完整依赖安装需要人工确认'),('02','设备身份与恢复验证','精确确认机型、区域、容量、备份及恢复能力'),('03','按上游获取本机素材','仅用户自己的固件和合法取得的系统素材；不上传、不打包'),('04','构建系统和独立设备映射','涉及专属存储与密钥；v0.1 尚未实现自动安全校验'),('05','构建并校验启动镜像','必须验证与设备配置、存储映射匹配'),('06','首次启动与独立复现','须在真实设备验证；永不将 RAM 启动误标为无风险')],
 'boot': [('01','核实设备与既有安装','校验同一设备、映射、镜像及恢复路径'),('02','核对本地镜像摘要','只检查 SHA-256，不代表镜像可安全启动'),('03','RAM 启动','待实现并通过实机验收；不会发送任何重启或启动命令')],
 'upgrade': [('01','锁定当前版本和设备状态','不从版本标签直接推断兼容'),('02','比对上游契约与变更','重新审查变更，完成回归测试'),('03','备份并核对数据布局','保留密钥和专属映射，需人工验证'),('04','构建候选版本与回退验证','暂无实机测试或自动升级能力')]
}

def image_check(path: Path, expected: str) -> Check:
    if not path.is_file(): return Check('镜像 SHA-256','blocked','请选择本地镜像文件')
    if not re.fullmatch(r'[0-9a-fA-F]{64}',expected.strip()): return Check('镜像 SHA-256','review','需要来自可信本地构建记录的完整预期 SHA-256')
    try: actual=file_digest(path)
    except OSError: return Check('镜像 SHA-256','unknown','无法读取文件')
    return Check('镜像 SHA-256','pass' if actual==expected.strip().lower() else 'blocked','摘要匹配（不验证设备适配）' if actual==expected.strip().lower() else '摘要不一致；拒绝使用')

def inspect(root: Path, with_device: bool = False, run: Runner=run_readonly) -> list[Check]:
    checks=[contract_check(root)]+host_checks(root,run)
    checks += device_checks(run) if with_device else [Check('设备','unknown','未请求连接设备；不执行设备操作')]
    return checks

def report(mode: str, checks: list[Check], image: Check|None=None) -> dict:
    if mode not in STEPS: raise ValueError('unknown workflow')
    return {'schema':1,'launcher_version':'0.1.0-alpha','mode':mode,'upstream_baseline':CONTRACT['baseline'],'target_model':CONTRACT['model'],'macos_build':CONTRACT['macos_build'],'read_only':True,'execution_enabled':False,'checks':[asdict(x) for x in checks+([image] if image else [])],'steps':[{'id':a,'title':b,'note':c} for a,b,c in STEPS[mode]],'limitations':['不执行刷机、解锁、root、重启、启动、下载或写入平板；不修改上游板级代码','公开源码缺少作者的私有启动封装程序和真机专属输入；未验证第二台设备','Apple 软件许可限制和第三方源码限制须遵守；不分发系统/固件/密钥或混合内核']}
