# ETS 试卷答案查看器

> 直接读本机 ETS（讯飞 E 听说）的题库文件，把每套试卷的答案按题型整理成页面或 txt。**纯离线、纯标准库、数据不出本机。**

`Windows / macOS / Linux` · `Python 3.8+` · `零第三方依赖` · `MIT`

![详细模式](screenshot/detail.png)

网页版能听音频、看配图、一键复制/下载；命令行版直接吐 txt。它不登录、不联网、不改任何文件——只是把 `content2.json` 里的题干、答案、要点、译文摊开给你看。

## 特点

- **自动识别数据目录**：Windows `%APPDATA%\ETS`，macOS / Linux `~/ETS`；页面里也能一键更改 / 恢复默认
- **四通道指定目录**：命令行参数 > 环境变量 `ETS_ROOT` > 配置文件 `ets-config.json` > 自动识别（配置失效会自动清掉回退）
- **按内容文件时间倒序**排列全部试卷（不是目录时间），「最新」置顶，重装/解压不会乱序
- **分题型输出**

  | 题型 | 内容 |
  |---|---|
  | 听后选择 | 题干 + 选项（正确项标 ✓）+ 答案字母；每题上方是对应听力音频 |
  | 听后回答 | 简答 + 完整参考句 + 关键词；每题上方是该题对话音频 |
  | 听后转述 | 配图 + 听力音频 + 内容要点（逐条）+ 参考转述范文 |
  | 朗读短文 | 范读音频 + 全文 |
  | 词汇短文 / 背诵短文 / 背诵对话 | 全文 / 对话 + 中英对照（有就给） |

- **音频跟着题目走**：一节里的 6 段对话各带自己的播放条，同一时刻只响一个
- **两种显示模式**
  - **详细**：题干、全部选项、音频、配图、要点、译文一应俱全
  - **简洁**：照着念就能拿满分的版本——选择题留正确项，回答问题直接给完整句（下面小字补简答和关键词），转述给要点 + 参考转述全文，朗读给原文
- 一键「复制答案」「下载 .txt」，也能只复制某一节

![简洁模式](screenshot/brief.png)

## 运行（网页版）

### ① 下载 Release 包（解压即用）

到 [Releases](https://github.com/liushuchang-2012/ets-answer-extractor/releases) 下载 `ets-answer-extractor-1.1.0.zip`（155 KB），解压到任意目录：

- **Windows**：双击 `启动.bat`。浏览器自动打开 <http://127.0.0.1:8890/>；那个黑窗口就是服务本体，关掉即停止。
- **macOS / Linux**：`./start.sh`（首次先 `chmod +x start.sh`）。

包里没带 Python 也没关系：`启动.bat` 找不到 Python 时会问你要不要下载一个便携版放进 `python\`（约 10 MB，不写注册表、不改 PATH）。

### ② 用系统的 Python

```bash
python ets_web.py          # 自动开浏览器
python ets_web.py -n       # 只起服务，不开浏览器
python ets_web.py -p 9000  # 换端口（默认 8890，被占用会自动往后找）
```

页面快捷键：`/` 搜索、`↑↓` 上下换卷、`c` 复制整卷、`r` 刷新、`Esc` 关弹窗。

## 运行（命令行版）

```bash
python ets_answers.py --list           # 列全部试卷（题型与题数）
python ets_answers.py all -o out.txt   # 全部导出
python ets_answers.py                  # 最新一套 → ./ets_answers.txt
python ets_answers.py 660830           # 指定试卷 ID
python ets_answers.py --stdout         # 直接打印到屏幕
python ets_answers.py --with-options   # 选项也打出来
python ets_answers.py "D:\别的ETS目录"  # 指定数据目录
```

## 环境与兼容性

| 项目 | 要求 | 备注 |
|---|---|---|
| Python | **3.8+**（3.10 / 3.12 / 3.13 都验证过） | 只用标准库，不需要 `pip install` |
| 系统 | Windows 10/11、macOS、Linux | 只要有 ETS 的数据目录就能跑 |
| ETS 客户端 | 用过一次、数据已解包即可 | 不需要客户端正在运行，也不需要登录 |
| 权限 | 普通用户 | 只读，不写注册表 |

几种常见环境的处理：

- **没装 Python**：`启动.bat` 会帮你下便携版（embeddable，10 MB）。它没有 pip，但本项目不需要。
- **Python 装在怪位置**（Microsoft Store 版、conda、`py -3` 启动器）：脚本会依次试 `python\` → `where python` → `where python3` → `py -3` → `%LocalAppData%\Programs\Python\*`。
- **Microsoft Store 的 python 别名**：能用，脚本会实际执行一次 `import sys` 验证，不是只看 `where` 有没有输出。
- **路径带中文/空格、盘符不是 C**：都支持；数据目录可以在页面里直接改。
- **换电脑 / 只拿到别人拷来的数据**：把 `ETS` 文件夹整个拷过来，在页面点「更改目录」指过去即可（或 `set ETS_ROOT=D:\ETS`）。
- **macOS / Linux 上没有 Windows 的 `%APPDATA%`**：默认找 `~/ETS`，也可以用 `ETS_ROOT=/path/to/ETS ./start.sh`。

## 数据目录怎么找

```
Windows   %APPDATA%\ETS\<set_id>\content_<real_id>\content2.json   （旧版是 content.json）
macOS     ~/Library/Application Support/ETS/...                    （或把 Windows 的目录拷过来）
Linux     ~/ETS/...
```

页面顶部显示当前目录，点「更改目录」可以上下浏览；`ets-config.json` 记着你的选择，删掉它就回到自动识别。

## 常见问题

**页面空 / 提示找不到目录**
先确认这台机器上跑过 ETS 客户端并下载过作业。没有的话把别人机器上的 `%APPDATA%\ETS` 拷过来，指过去就行。

**试卷列表顺序不对**
排序用的是内容文件的时间，不是文件夹时间，所以重装/解压不会乱。真乱了点「刷新」。

**某套试卷没有音频**
音频是客户端按需下载的，没下过就没有；重新在客户端里点开那套作业即可。

**端口 8890 被占用**
会自动往后找到 8899。想固定：`python ets_web.py -p 9000`。

**能读到答案，但那是别人的账号数据吗**
它只读本机的文件，读到什么取决于你指定的目录。别拿去传播别人的作业内容。

## 目录

```
ets_web.py        网页服务（http.server，零依赖）+ 前端接口
ets_answers.py    命令行导出
ets_core.py       题库解析：content2.json → 结构化试卷
ets_config.py     数据目录解析（四通道优先级）
ets-ui/           前端（原生 JS，无框架）
启动.bat          Windows 启动器（找 Python / 下便携版）
停止.bat          按命令行杀掉服务
start.sh          macOS / Linux 启动器
tools/            便携版 Python 下载器、停止脚本（被 bat 调用）
screenshot/       界面截图
```

## 和作业台的关系

- **本仓库**：只看答案，纯离线，不碰客户端、不需要登录。适合在任意电脑上翻答案、背要点。
- [ets-console（作业台）](https://github.com/liushuchang-2012/ets-console)：借用客户端登录态做作业、录音、打分、提交，只能 Windows。

## 许可

MIT。见 [LICENSE](LICENSE)。
