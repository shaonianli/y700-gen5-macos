# SPDX-License-Identifier: BSD-2-Clause-Patent
"""Tk desktop preflight companion. Python 3.11+, Tk; both offline and USB check."""
from __future__ import annotations
import json, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import threading, queue
from core import CONTRACT, STEPS, Check, inspect, image_check, report

MODES={'install':'首次安装','boot':'启动准备','upgrade':'升级检查'}
class Launcher(ttk.Frame):
    def __init__(self, root):
        super().__init__(root,padding=20); self.pack(fill='both',expand=True)
        self.root=root; root.title('Baldur Launcher · Y700 Gen 5'); root.geometry('980x720'); root.minsize(760,620)
        self.repo=tk.StringVar(value=str(Path(__file__).resolve().parents[2])); self.image=tk.StringVar(); self.digest=tk.StringVar(); self.mode=tk.StringVar(value='install'); self.status=tk.StringVar(value='尚未检查 · 不连接设备，不写入设备'); self.results=[]; self.image_result=None; self.pending=queue.Queue(); self.busy=False
        ttk.Label(self,text='BALDUR / Y700 五代',font=('Helvetica',21,'bold')).pack(anchor='w')
        ttk.Label(self,text='安装 · 启动 · 升级  |  0.1.0 Alpha · 只读安全预检',foreground='#52606d').pack(anchor='w',pady=(4,16))
        frame=ttk.LabelFrame(self,text='上游源码与目标',padding=10);frame.pack(fill='x')
        row=ttk.Frame(frame);row.pack(fill='x');ttk.Entry(row,textvariable=self.repo).pack(side='left',fill='x',expand=True);ttk.Button(row,text='选择仓库',command=self.pick_repo).pack(side='left',padx=(8,0))
        ttk.Label(frame,text=f'TB323FU  /  macOS build {CONTRACT["macos_build"]}  /  维护基线 {CONTRACT["baseline"][:10]}').pack(anchor='w',pady=(8,0))
        nav=ttk.Frame(self);nav.pack(fill='x',pady=12)
        for mode,label in MODES.items(): ttk.Radiobutton(nav,text=label,value=mode,variable=self.mode,command=self.refresh_plan).pack(side='left',padx=(0,20))
        body=ttk.Panedwindow(self,orient='horizontal');body.pack(fill='both',expand=True)
        left=ttk.Frame(body,padding=(0,0,12,0));right=ttk.Frame(body,padding=(12,0,0,0));body.add(left,weight=1);body.add(right,weight=1)
        ttk.Label(left,text='执行前检查',font=('Helvetica',13,'bold')).pack(anchor='w')
        actions=ttk.Frame(left);actions.pack(fill='x',pady=6)
        self.local_btn=ttk.Button(actions,text='检查主机',command=lambda:self.start_check(False));self.local_btn.pack(side='left')
        self.usb_btn=ttk.Button(actions,text='检查 USB 设备',command=lambda:self.start_check(True));self.usb_btn.pack(side='left',padx=8)
        self.list=tk.Listbox(left,activestyle='none',height=10,selectmode='browse');self.list.pack(fill='both',expand=True);self.list.bind('<<ListboxSelect>>',self.show_detail)
        self.detail=ttk.Label(left,text='点击检查项查看原因。',wraplength=340,justify='left');self.detail.pack(anchor='w',pady=8)
        ttk.Label(right,text='工作流预览',font=('Helvetica',13,'bold')).pack(anchor='w')
        self.plan=tk.Text(right,wrap='word',height=12,relief='flat',padx=10,pady=8);self.plan.pack(fill='both',expand=True)
        im=ttk.LabelFrame(self,text='本地镜像摘要（可选）',padding=8);im.pack(fill='x',pady=10)
        r=ttk.Frame(im);r.pack(fill='x');ttk.Entry(r,textvariable=self.image).pack(side='left',fill='x',expand=True);ttk.Button(r,text='选文件',command=self.pick_image).pack(side='left')
        r=ttk.Frame(im);r.pack(fill='x',pady=(6,0));ttk.Label(r,text='预期 SHA-256:').pack(side='left');ttk.Entry(r,textvariable=self.digest).pack(side='left',fill='x',expand=True,padx=6);self.image_btn=ttk.Button(r,text='校验',command=self.start_image);self.image_btn.pack(side='left')
        foot=ttk.Frame(self);foot.pack(fill='x');ttk.Label(foot,textvariable=self.status,wraplength=610).pack(side='left',fill='x',expand=True);ttk.Button(foot,text='导出预检报告',command=self.export).pack(side='right')
        self.repo.trace_add('write',self.invalidate_repo);self.image.trace_add('write',self.invalidate_image);self.digest.trace_add('write',self.invalidate_image);self.refresh_plan();self.root.after(100,self.poll)
    def invalidate_repo(self,*_):
        self.results=[];self.render_checks();self.status.set('源码路径已更改，请重新检查')
    def invalidate_image(self,*_):
        self.image_result=None;self.render_checks()
    def pick_repo(self):
        p=filedialog.askdirectory();
        if p:self.repo.set(p);self.results=[];self.render_checks();self.status.set('仓库已更换，重新检查')
    def pick_image(self):
        p=filedialog.askopenfilename();
        if p:self.image.set(p);self.image_result=None;self.render_checks()
    def refresh_plan(self):
        self.plan.config(state='normal');self.plan.delete('1.0','end')
        for a,b,c in STEPS[self.mode.get()]:self.plan.insert('end',f'{a}  {b}\n    {c}\n\n')
        self.plan.insert('end','执行状态：未开放实际安装、启动或升级（等待真机安全验收）。');self.plan.config(state='disabled')
    def start(self,kind,job):
        if self.busy:return
        self.busy=True;self.snapshot=(self.repo.get(),self.image.get(),self.digest.get());self.status.set('正在检查… 不发送设备写入命令')
        for b in (self.local_btn,self.usb_btn,self.image_btn):b.config(state='disabled')
        def worker():
            try:self.pending.put((kind,job()))
            except Exception:self.pending.put(('error',None))
        threading.Thread(target=worker,daemon=True).start()
    def start_check(self,usb):
        path=Path(self.repo.get()).expanduser();self.start('checks',lambda:inspect(path,usb))
    def start_image(self):
        path=Path(self.image.get()).expanduser();digest=self.digest.get();self.start('image',lambda:image_check(path,digest))
    def poll(self):
        try:kind,value=self.pending.get_nowait()
        except queue.Empty:pass
        else:
            self.busy=False
            for b in (self.local_btn,self.usb_btn,self.image_btn):b.config(state='normal')
            if kind=='checks' and self.repo.get()==self.snapshot[0]:self.results=value
            elif kind=='image' and (self.image.get(),self.digest.get())==self.snapshot[1:]:self.image_result=value
            elif kind!='error':kind='stale'
            self.render_checks();self.status.set('检查失败，请重试' if kind=='error' else ('输入已变化，请重新检查' if kind=='stale' else '检查结束 · 设备写入与启动均未开启'))
        self.root.after(100,self.poll)
    def all_checks(self):return self.results+([self.image_result] if self.image_result else [])
    def render_checks(self):
        self.list.delete(0,'end');self.detail.config(text='点击检查项查看原因。')
        names={'pass':'已通过','blocked':'阻塞','review':'待核实','unknown':'未知'}
        for c in self.all_checks():self.list.insert('end',f'[{names[c.status]}] {c.name}')
    def show_detail(self,_):
        if self.list.curselection():self.detail.config(text=self.all_checks()[self.list.curselection()[0]].detail)
    def export(self):
        if self.busy:messagebox.showinfo('请等待','检查尚未完成');return
        path=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('JSON','*.json')],initialfile='baldur-preflight.json')
        if path:
            try:Path(path).write_text(json.dumps(report(self.mode.get(),self.results,self.image_result),indent=2,ensure_ascii=False)+'\n',encoding='utf-8');self.status.set('已导出本地报告（不含设备序列号、固件文件或密钥）')
            except OSError:messagebox.showerror('保存失败','无法保存报告')

if __name__=='__main__':
    root=tk.Tk();Launcher(root);root.mainloop()
