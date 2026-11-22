# 安装与使用

本文档面向第一次使用 AICU-Graph 的用户。

## 1. 环境要求

- macOS、Linux，或 Windows 10 1703 及以上（Windows 的差异与限制见第 9 节）
- Python 3.10 或更高版本
- Node.js 18 或更高版本
- Git
- 至少一个受支持的 AI Coding CLI
- 该 CLI 对应的账号、API Key 或其他认证信息

Qwen Code、Kimi Code 和 Pi 可能要求更高版本的 Node.js，请以对应 CLI 的官方要求为准。

## 2. 获取项目

安装 Git 后，在终端执行：

```bash
git clone https://github.com/heyongjun666/AICU-Graph.git
cd AICU-Graph
```

## 3. 安装依赖

安装 Python 依赖：

```bash
python3 -m pip install -r requirements.txt
```

安装并构建前端：

```bash
cd frontend
npm install
npm run build
cd ..
```

## 4. 安装 AI Coding CLI

AICU 会检测系统 `PATH` 中的 CLI。至少安装一个，并先完成该 CLI 自己的登录或认证。

### Claude Code

```bash
npm install -g @anthropic-ai/claude-code
claude --version
```

### Codex CLI

```bash
npm install -g @openai/codex
codex --version
```

### Qwen Code

```bash
npm install -g @qwen-code/qwen-code
qwen --version
```

### Kimi Code CLI

```bash
npm install -g @moonshot-ai/kimi-code
kimi --version
```

也可以按照 Kimi 官方文档使用安装脚本安装。

### Gemini CLI

```bash
npm install -g @google/gemini-cli
gemini --version
```

### OpenCode

```bash
npm install -g opencode-ai
opencode --version
```

### Pi

```bash
npm install -g @earendil-works/pi-coding-agent
pi --version
```

**需要用 MCP 的话，还得再装一个扩展**：

```bash
pi install npm:pi-mcp-adapter
```

pi 本体不含 MCP，读 `.pi/mcp.json` 的是这个外部扩展 —— 不装它，AICU 下发的 MCP 配置就是个没人读的死文件。所以没装时 AICU 会把 pi 标成「MCP 未接入」，并在角色声明了 `mcp` 时报错（报错里给的就是上面这条命令）。

判断装没装：`pi list` 的输出里能看到 `pi-mcp-adapter` 即可。注意要装**全局**（不加 `-l`）—— AICU 每次运行的 workspace 都是新生成的临时目录，装在那里面下次就没了。

### CodeBuddy Code

```bash
npm install -g @tencent-ai/codebuddy-code
codebuddy --version
```

### Cursor Agent

请按照 Cursor 官方文档安装 CLI。安装完成后确认命令可用：

```bash
agent --version
```

### Antigravity

请按照 Antigravity 官方文档安装 CLI。该适配器使用 `agy` 命令：

```bash
agy --version
```

### Grok CLI

请按照 Grok 官方文档安装 CLI。安装完成后确认命令可用：

```bash
grok --version
```

安装后可以查看 AICU 检测到的 CLI：

```bash
python3 -c "from cli_adapters import detect_installed; print(detect_installed())"
```

## 5. 启动项目

在项目根目录执行：

```bash
python3 main.py
```

然后打开：

```text
http://localhost:8080
```

服务默认只监听本机 `127.0.0.1:8080`，且没有认证。需要让局域网内其它机器访问时才用 `HOST=0.0.0.0 python3 main.py`，并确保网络可信（端口用 `PORT` 修改）。

服务会拒绝带有跨站 `Origin` 的写请求和 WebSocket 连接（防止网页借你本机的服务执行命令）；不带 `Origin` 的 curl / 脚本不受影响。如果前面还有改写 `Host` 的反向代理，用 `AICU_ALLOWED_ORIGINS=https://你的前端地址`（逗号分隔）放行。

## 6. 配置模型和 API Key

在前端工作台的设置页完成以下操作：

1. 选择 CLI；
2. 选择服务商和模型；
3. 填写 API Key 或完成对应认证；
4. 保存配置；
5. 点击连接测试。

API Key 会保存在本机的 `runtime_sessions/api_keys.json`，不要把它提交到 Git 仓库。

也可以在启动前设置服务商环境变量，例如：

```bash
export ANTHROPIC_API_KEY="你的 API Key"
```

不要把真实 API Key 写入源码、README、`.env` 文件或 Git 提交中。

### OpenCode Console

设置页的 **OpenCode Console** 是 OpenCode 自家的模型网关（`opencode.ai`），不是 OpenRouter。它提供 OpenAI Chat 兼容端点，所以下拉里能配的是会说 Chat 协议的 CLI：OpenCode、Pi、Qwen Code、Kimi Code、CodeBuddy。

```bash
export OPENCODE_API_KEY="你的 OpenCode API Key"
```

也可以在设置页直接填写 Key。生效端点是 `https://opencode.ai/inference/openai/v1`，模型名用 Console 目录里的原始 ID（如 `deepseek-v4.1-flash-free`、`claude-sonnet-5`、`gpt-5.6-sol`）。常用模型已内置在预置里，新模型也可以手输。

Console 的账户权限是 **按模型** 授权的：免费模型只在 opencode 进程内可用（AICU 拉起的正是 opencode 子进程，所以没问题），而付费模型要求账户确实有该模型权限——否则接口返回 `Model access is disabled`。预置默认选 `deepseek-v4.1-flash-free` 就是为了开箱即用；要用付费模型，先在 Console 确认账户有权限。

如果要走 OpenCode 原生的登录态（`opencode auth login` 写进 `~/.local/share/opencode/auth.json` 的那份凭据），不要选这个预置——改用 **手动配置**，模型填 `opencode/<model-id>`，让 CLI 自己带凭据。

### Google Gemini（免费额度）

设置页的 **Google Gemini（免费额度 · 走 OpenCode）** 直连 Google 的 OpenAI 兼容端点 `https://generativelanguage.googleapis.com/v1beta/openai`，不经过任何聚合网关，也不依赖已经停用的 antigravity / gemini CLI。

```bash
export GEMINI_API_KEY="你的 Google AI Studio API Key"
```

Gemini API 有免费额度层，`gemini-3.8-flash`、`gemini-3.6-flash`、`gemini-3.5-flash` / `flash-lite`、`gemini-2.5-pro` / `flash` 等模型都在免费层内（Gemini 4 Argon 等不免费）。免费层有速率限制，且**免费层的内容可能会被 Google 用于改进其产品**——不要用它处理敏感内容。配额与限流以 Google 官方文档为准。

### OpenRouter

设置页中的 **OpenRouter** 是一个聚合网关，不是模型原厂商。AICU 按 CLI 使用的 wire protocol 选择对应 route：

- OpenAI Chat-compatible：OpenCode、Pi、Qwen Code、Kimi Code、CodeBuddy；
- Anthropic Messages：Claude Code，使用 `https://openrouter.ai/api`；
- OpenAI Responses：Codex CLI，使用 `https://openrouter.ai/api/v1`；
- Cursor 的专用后端、Gemini/Antigravity 的 Google native 协议以及 Grok 当前不在这个普通 OpenRouter 预置中，仍需单独适配或验证。

OpenRouter 使用以下端点和环境变量：

```bash
export OPENROUTER_API_KEY="你的 OpenRouter API Key"
```

也可以直接在设置页输入并保存 Key。模型名使用 OpenRouter 的完整 ID，例如 `openai/gpt-4.1` 或 `anthropic/claude-sonnet-4.5`；选择 OpenRouter 后，既可以从常用模型列表选择，也可以输入其它合法模型 ID。模型权限、计费和可用性由 OpenRouter 账户决定。

## 7. 基本验证

服务启动后，检查 API 是否正常响应：

```bash
curl http://localhost:8080/v1/sessions
curl http://localhost:8080/v1/roles
```

创建并启动一个会话：

```bash
curl -X POST http://localhost:8080/v1/sessions \
  -H "Content-Type: application/json" \
  -d '{"task":"实现一个需要多阶段协作的软件功能","title":"demo"}'
```

将返回结果中的 `<session_id>` 替换为实际 ID：

```bash
curl -X POST http://localhost:8080/v1/sessions/<session_id>/graph/resume
```

## 8. 常见问题

### 找不到 CLI

确认 CLI 已安装，并且命令位于系统 `PATH`。例如：

```bash
which claude
which codex
which qwen
which kimi
which gemini
which opencode
which pi
which codebuddy
which agent
which agy
which grok
```

如果使用 npm 全局安装后仍找不到命令，请重新打开终端，并检查 npm 全局 bin 目录是否在 `PATH` 中。

### 认证失败

确认 CLI 已完成登录，或在 AICU 设置页保存了正确的服务商 API Key。不同 CLI 的认证方式可能不同。

### 前端页面无法访问

在项目根目录重新构建前端，然后重启服务：

```bash
cd frontend
npm install
npm run build
cd ..
python3 main.py
```

### 找不到 `python` 或 `pip`

macOS 和部分 Linux 发行版只提供 `python3`。使用 `python3` 与 `python3 -m pip`，或先激活虚拟环境：

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 9. Windows 说明

Windows 10 1703 及以上可以运行，但和 macOS / Linux 有几处行为差异。绝大多数差异已经收敛在 `runtime/win_compat.py` 里，用户通常不需要手工干预；了解原因有助于排查。

### 一键启动

依赖装好后，双击仓库根目录的 `start.bat` 即可（会校验虚拟环境与前端产物，然后打开浏览器）。等价于手动执行：

```bat
.venv\Scripts\python.exe main.py
```

### skill 目录用 junction 而非符号链接

AICU 会把这个仓库的 `skills/` 以**链接**方式挂到每个 CLI 自己的项目级目录（如 `.codebuddy/skills/`）。macOS / Linux 用符号链接；Windows 上普通账户没有 `SeCreateSymbolicLinkPrivilege` 权限，`os.symlink` 会直接报：

```
[WinError 1314] 客户端没有所需的特权。
```

此时会自动退化为**目录 junction**（`mklink /J`）——效果等价（同样指向源目录、不复制内容、CLI 读取方式一致），但不需要任何特权。两者都不可用时才会拷贝一份兜底。

如果三条路全部失败（例如目录在 FAT32 或网络盘上，junction 不支持），报错会明确列出可行的处理方式。最常见的原因就是这一条：**请把仓库放在本地 NTFS 分区**。

### 终端面板

Windows 没有 `pty` / `fcntl` / `termios`，终端面板改走 ConPTY（依赖 `pywinpty`，已在 `requirements.txt` 中）启动默认 shell。可用环境变量 `AICU_TERM_SHELL` 指定其它 shell 程序。未安装 `pywinpty` 时终端面板会降级为一条提示，其余功能不受影响。

### 换行与编码

所有由程序生成的文件（交付物、`CLAUDE.md`、索引、角色配置、`SKILL.md`）统一以 **LF + UTF-8** 写入，不随平台变化。这样同一份产物在三个平台上的字节完全一致，内容比对、哈希、按字节计的大小都不会因为平台不同而"看起来不一样"。

### 常见问题

**`WinError 1314 客户端没有所需的特权`**

按上文会自动退化为 junction，正常不会看到。若确实看到了，依次尝试：

1. 开启开发者模式：设置 → 系统 → 开发者选项 → 开发人员模式
2. 以管理员身份运行终端
3. 确认仓库不在 FAT32 磁盘或网络驱动器上

**`WinError 2 系统找不到指定的文件`（启动 CLI 时）**

Windows 的 `CreateProcess` 不认 `PATHEXT`，npm 全局安装的 CLI 实际落地是 `.cmd` 包装脚本。框架已用 `shutil.which` 解析成绝对路径后再启动；若仍报错，先在 cmd 里执行一次 `where codebuddy` 确认命令确实在 `PATH` 中，并重开终端让 `PATH` 生效。

**中文或 emoji 文件名的产出**

Windows 的路径长度上限比 POSIX 更紧。默认 `MAX_PATH` 是 **260 字符**，而 AICU 的工作区层级较深（`sessions/<id>/workspace/nodes/<id>/children/<id>/cc_0/…`），仓库本身只要放得深一点就可能触顶。触顶时的报错很有迷惑性：

```
FileNotFoundError: [Errno 2] No such file or directory: '...\out\.aicu-upload-1234-abcd.part'
```

目录明明存在却报"找不到"，原因是整条路径超长。两种处理方式：

1. **把仓库放在浅目录**（如 `C:\AICU-Graph`）——最简单
2. **开启长路径支持**（Windows 10 1607+，需管理员，改完重启）：

   ```bat
   reg add "HKLM\SYSTEM\CurrentControlSet\Control\FileSystem" /v LongPathsEnabled /t REG_DWORD /d 1 /f
   ```

   开完 Python 会自动走长路径 API，260 的限制就解除了。

跑测试时同理：临时目录默认落在 `%TEMP%` 下，路径很深。建议显式指定一个短的 `--basetemp`，否则会因为超长出现"文件不存在"的假失败：

```bat
python -m pytest --basetemp=C:\ap\b
```

**测试用例出现 skip**

部分用例验证的是 POSIX 语义（文件权限位 `0600`、符号链接、macOS 真机样本、进程计数命令），在 Windows 上会显示 `skipped` 并附带原因。这是预期行为，不代表功能缺失。
