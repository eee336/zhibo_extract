# zhibo-extract

本项目用于本地自动监测抖音主播开播状态：发现主播开播后进入直播间，周期性采集页面可见信息，直播结束后生成一份 Markdown 总结。

## 重要说明

- 本项目通过你本机的 Playwright 浏览器会话访问抖音网页版，不会要求你把账号、密码或 cookie 写进配置文件。
- 请遵守抖音平台规则和当地法律法规。不要绕过验证码、风控、付费限制或隐私限制。
- 抖音网页版经常改版，直播状态判断采用关键词和直播链接探测的保守策略。遇到页面变化时，通常只需要调整配置或少量关键词逻辑。

## 安装

需要 Python 3.10 或更高版本。macOS 自带的 `/usr/bin/python3` 常见是 3.9，不建议直接使用。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
python -m playwright install chromium
```

## 快速开始

生成配置：

```bash
zhibo-extract init-config
```

编辑 `config.yaml`，把关注主播的主页链接或直播间链接填入 `anchors`。

首次登录：

```bash
zhibo-extract login --config config.yaml
```

在打开的浏览器里完成抖音登录，然后回到终端按回车。登录状态会保存在 `browser.user_data_dir` 指向的本地目录。

开始监控：

```bash
zhibo-extract monitor --config config.yaml
```

数据会输出到 `storage.output_dir`，每场直播一个独立目录，包含：

- `session.json`：本场直播元数据
- `events.jsonl`：采集到的时间戳事件
- `summary.md`：直播结束后的总结
- `screenshots/start.png`：开播进入时的截图，取决于配置

## 自动总结

默认模式是 `auto`：

- 如果设置了 `OPENAI_API_KEY` 且配置了模型，会调用 OpenAI-compatible Chat Completions 接口。
- 如果没有可用的模型或接口调用失败，会自动退回到本地抽取式总结。

示例：

```bash
export OPENAI_API_KEY="sk-..."
export OPENAI_MODEL="gpt-4o-mini"
zhibo-extract monitor --config config.yaml
```

也可以使用兼容 OpenAI 的本地或第三方服务：

```bash
export OPENAI_BASE_URL="http://127.0.0.1:11434/v1"
export OPENAI_API_KEY="local"
export OPENAI_MODEL="your-model"
```

## 常用命令

```bash
# 生成示例配置
zhibo-extract init-config --output config.yaml

# 打开浏览器完成登录
zhibo-extract login --config config.yaml

# 尝试从关注页提取主播链接，页面可能需要你手动滚动
zhibo-extract discover --config config.yaml --output discovered.yaml --seconds 60

# 开始长期监控
zhibo-extract monitor --config config.yaml

# 直接采集一个直播间 URL
zhibo-extract collect --config config.yaml --name 主播名 --url "https://live.douyin.com/ROOM_ID"

# 对已有 session 重新生成总结
zhibo-extract summarize --config config.yaml --session sessions/主播/20260615-132000
```

## 开发验证

```bash
python -m compileall src tests
PYTHONPATH=src python -m unittest discover -s tests -v
zhibo-extract --help
```

## 配置要点

`anchors` 支持两种方式：

```yaml
anchors:
  - name: 主播昵称
    profile_url: "https://www.douyin.com/user/..."
    live_url: ""

  - name: 已知直播间
    profile_url: ""
    live_url: "https://live.douyin.com/..."
```

如果已知直播间地址，优先填 `live_url`，判断会更稳定。只填主页链接时，程序会从主页可见链接中寻找直播入口。

## 输出数据格式

`events.jsonl` 是逐行 JSON，便于后续导入数据库或做二次分析。主要事件类型：

- `live_start`：进入直播间
- `snapshot`：一次页面文本采集
- `live_end`：检测到直播结束或达到最大采集时长
