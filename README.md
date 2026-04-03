# BotHunter

BotHunter 是一个面向 Windows 的 Boss 直聘自动化助手项目。

项目目标不是做一个不可控的无人值守机器人，而是做一个可配置、可审计、可逐步自动化的求职操作工具：复用登录态、筛选岗位、发起沟通、生成消息、辅助回复，并逐步演进到受控自动对话。

## 当前状态

当前仓库已经完成第一阶段基础实现，并且已经在本机实际跑通过核心命令：

- Python 3.12 已安装
- 项目虚拟环境 `.venv` 已创建
- 项目依赖已安装
- `init` / `doctor` 已实际执行通过
- `scan` 已能实际抓取和筛选岗位
- 测试当前为 `14 passed`
- 项目结构已按 `runtime / automation` 分层整理

当前已经能复用已登录会话，并进行第一版岗位抓取与基础筛选；但还没有进入真正的沟通投递和消息自动化阶段。

## 文档索引

- [产品需求文档](D:\SoftwareProjects\BotHunter\docs\产品需求文档.md)
- [技术设计文档](D:\SoftwareProjects\BotHunter\docs\技术设计文档.md)
- [开发路线图](D:\SoftwareProjects\BotHunter\docs\开发路线图.md)
- [阶段进展与调试记录](D:\SoftwareProjects\BotHunter\docs\阶段进展与调试记录.md)

## 项目范围

BotHunter 的目标能力包括：

- 在 Windows 10/11 上运行
- 复用 Boss 直聘网页版登录态
- 按规则筛选岗位
- 自动发起沟通或投递
- 基于用户资料生成首条消息
- 读取对话上下文并生成回复建议
- 在受控条件下执行有限自动回复

## 当前代码结构

主要目录如下：

- [src/bothunter](D:\SoftwareProjects\BotHunter\src\bothunter)
- [src/bothunter/runtime](D:\SoftwareProjects\BotHunter\src\bothunter\runtime)
- [src/bothunter/automation](D:\SoftwareProjects\BotHunter\src\bothunter\automation)
- [config](D:\SoftwareProjects\BotHunter\config)
- [docs](D:\SoftwareProjects\BotHunter\docs)
- [tests](D:\SoftwareProjects\BotHunter\tests)

核心文件如下：

- [cli.py](D:\SoftwareProjects\BotHunter\src\bothunter\cli.py)
- [bootstrap.py](D:\SoftwareProjects\BotHunter\src\bothunter\runtime\bootstrap.py)
- [config.py](D:\SoftwareProjects\BotHunter\src\bothunter\config.py)
- [browser.py](D:\SoftwareProjects\BotHunter\src\bothunter\automation\browser.py)
- [collector.py](D:\SoftwareProjects\BotHunter\src\bothunter\automation\collector.py)
- [scanner.py](D:\SoftwareProjects\BotHunter\src\bothunter\automation\scanner.py)
- [storage.py](D:\SoftwareProjects\BotHunter\src\bothunter\runtime\storage.py)

## 配置文件

当前仓库提供了可直接修改的模板配置：

- [app.toml](D:\SoftwareProjects\BotHunter\config\app.toml)
- [filters.toml](D:\SoftwareProjects\BotHunter\config\filters.toml)
- [profile.toml](D:\SoftwareProjects\BotHunter\config\profile.toml)
- [messages.toml](D:\SoftwareProjects\BotHunter\config\messages.toml)

建议把你的真实个人配置写入 `config/*.local.toml` 或后续单独扩展的私有配置文件，不要直接把隐私数据提交到仓库。

## 计划中的命令

当前可用或已预留的命令：

- `bothunter init`
- `bothunter doctor`
- `bothunter login`
- `bothunter scan`
- `bothunter apply`
- `bothunter review`

其中：

- `init` 用于初始化运行目录和 SQLite
- `doctor` 用于检查项目配置和浏览器方案
- `login` 用于建立并保存 Boss 登录态
- `scan` 用于抓取岗位链接、做基础筛选并写入本地数据库
- `scan --current-page` 用于优先复用当前已打开的 Boss 页面
- `apply` 预留给沟通与投递执行
- `review` 预留给人工确认模式

## 本地启动准备

当前仓库已经在本机完成过一次安装。若需要在新环境重新初始化，可以执行：

```powershell
cd D:\SoftwareProjects\BotHunter
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .[dev]
python -m bothunter init
python -m bothunter doctor
python -m bothunter login
python -m bothunter scan --limit 10
```

如果你打算使用 Playwright 自带浏览器而不是本机 Chrome，再额外执行：

```powershell
python -m playwright install chromium
```

如果你更习惯直接脚本入口，安装后也可以使用：

```powershell
bothunter init
bothunter doctor
bothunter login
bothunter scan --limit 10
```

如果需要尽量少跳页，可以优先尝试：

```powershell
.\.venv\Scripts\python.exe -m bothunter scan --limit 10 --current-page
```

## 设计原则

- 优先可控，再追求自动化程度
- 优先可审计，再追求全自动
- 优先稳定迭代，再追求一次性做全
- 将高风险能力拆分为独立阶段交付

## 开发原则

- 第一阶段先做岗位筛选与记录
- 第二阶段再做自动沟通与消息生成
- 第三阶段再做对话建议与有限自动回复
- 不以绕过风控、验证码或平台限制为目标

## 下一步开发

下一阶段直接进入真实功能实现：

- 继续提升职位卡片解析精度
- 在低风险路径上寻找列表页可用的沟通/投递入口
- 建立已处理岗位去重策略
- 为 `apply` 接入真实沟通/投递流程
- 根据 Boss 风控行为调整“少跳页、少刷新”的运行方式

## License

仅供学习、研究和个人效率提升使用。使用者需自行评估平台规则、账号风险及相关责任。
