# Baldur Launcher — 0.1.0-alpha

TB323FU 图形化安装、启动、升级工具的**第一阶段：只读预检 + 工作流规划**。不执行实际安装/启动/升级，不写入平板。无真机验证。不是可启动的 installer.img。

## Run

在此仓库根目录使用 Python 3.11+，需包含 Tkinter（Mac 用户可选官方 Python 或相应版本的 python-tk）：

```sh
python3 tools/launcher/app.py
python3 -m unittest discover -s tools/launcher/tests -v
```

完整上游构建仍需要 Apple Silicon Mac、完整 Xcode 和约 100 GB 可用空间。检查 USB 按钮只查询 ADB 设备列表和少量非敏感机型/固件属性；不执行 root、解锁、flash、boot 或 reboot。报告不保存设备序列号、临时目录、固件、密钥、账户或原始 ADB 输出。镜像摘要只能证明文件与可信本地构建记录一致，不能证明适配或可启动。

## Maintenance

- `contract.json` 固定上游 commit、目标机型和重要脚本/配置的哈希。上游同步后必须审查差异、修改契约并重新运行测试；不要绕过哈希校验。
- `core.py` 是独立于 GUI 的领域与安全逻辑；`app.py` 仅负责展示和动作，不直接构造 shell 命令。连接器查询采用固定参数、超时和显式模式。
- 建议 fork 默认分支只同步 upstream；独立分支 `feature/launcher` 开发，先合并源代码、测试及文档，不改板级驱动。后续为新的受审查上游脚本建立适配器，不直接在界面里硬编码设备寄存器/分区。
- 安装、启动、升级分别维护，后续有独立备份、恢复、设备识别、镜像身份和映射校验模块；验证失败必须默认阻塞。跨机型/内存/区域不靠营销名称推断。任何数据写入/重启需要明确确认和真实设备验收。
- 上游只公开部分启动打包脚本，本地固件和存储区段表、系统素材及账户/密钥均由真实设备/用户提供。不要共享或自动生成虚假数据；不要发布包含 Apple 文件、第三方受限部件或设备专属数据的启动镜像。Apple macOS 许可对非 Apple 硬件有限制，须自行评估；源代码许可不等于系统许可。参考仓库 LICENSE/THIRD_PARTY.md。

## Acceptance roadmap

A0 主机和唯一设备预检：拒绝错误型号、授权异常、网络设备、多设备、契约变化、无法验证摘要；本版本只实现这部分。A1 在可恢复的相同型号实验设备复现原项目并确认准确容量、区域、备份恢复。A2 以固定版本的上游脚本构建与校验；不自动创建或写入设备存储映射。A3 精确验证设备专属数据与启动镜像，然后增加独立的用户确认与 RAM 启动动作；真实设备验收后再开放。A4 优先提供可回退的更新策略，确保旧安装及数据仍可用，并验证异常恢复。不提供公共混合内核或固件。

Headless preflight (no device by default):

```sh
python3 tools/launcher/cli.py --mode install
```
