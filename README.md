<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/readme-header-dark.svg?v=bold-2">
    <img src="docs/assets/readme-header-light.svg?v=bold-2" alt="Freehand" width="640">
  </picture>
</p>

<p align="center">
  <b>English</b> · <a href="README.ru.md">Русский</a> · <a href="README.zh-CN.md">简体中文</a> ·
  <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> ·
  <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a>
</p>

# Freehand

**[flitherin/FreeHand](https://github.com/flitherin/FreeHand)** is an independent fork of
[Microsoft FreeHand](https://github.com/microsoft/FreeHand). Run a coding agent in your terminal or browser,
give each project its own instructions, and keep reusable prompts and documents in a local library.

[Install](#install) · [Quick start](#quick-start) · [Custom prompts](#custom-prompts) ·
[Backups](#backups) · [Русское руководство](README.ru.md)

> [!WARNING]
> Freehand runs shell commands with your account's permissions, without a sandbox or approval prompts.
> Use a [container or VM](docs/container.md) for untrusted code. Keep the local web address private.

## What this fork adds

| Feature | Where to start |
| --- | --- |
| System prompts | Type `/prompt` to extend or replace the base instructions for new chats. |
| Project profiles | Save a prompt, model and reasoning effort under **Library → Assistant profiles**. |
| Custom commands | Use `$ARGUMENTS` in a message template and run it with a slash command. |
| Knowledge base | Search local documents and insert the text you choose into a draft. |
| File editor | Expand folders, edit UTF-8 files up to 512 KiB and save with `Ctrl+S` or `⌘S`. |
| Chat organization | Choose **Folder and tags** in the chat menu. Search actions and favorites with `Ctrl+K` or `⌘K`. |
| Model comparison | View two answers, token counts and estimated costs side by side. |
| Usage alerts | Check the context meter and set a per-chat spending alert in **Settings → Usage**. |
| Russian interface | Choose **Settings → Appearance → Language → Русский**. You can also set an accent color. |
| Backups | Save conversations, profiles and selected preferences to a ZIP file with `freehand backup`. |

## Install

Use this checkout for the features above. The `freehand-ai` package on PyPI and Microsoft's release downloads
contain upstream Freehand. The fork requires Git, [uv](https://docs.astral.sh/uv/) and Python 3.10 or newer.

### Linux and macOS

```bash
git clone https://github.com/flitherin/FreeHand.git
cd FreeHand
uv sync --locked
uv run freehand web
```

If a browser does not open, follow the local link printed in the terminal. Press `Ctrl+C` to stop the server.

### Windows with WSL2

The [upstream desktop notes](desktop/README.md#supported-platforms) list native Windows support as “coming soon”.
The launcher in this fork runs the server in Ubuntu on WSL2 and opens your Windows browser.
Install `uv` in Ubuntu. In PowerShell, clone the repo and open Ubuntu in the checkout.

```powershell
git clone https://github.com/flitherin/FreeHand.git
Set-Location .\FreeHand
wsl.exe -d Ubuntu
```

In the **Ubuntu shell**, run `uv sync --locked` once, then `exit` to return to PowerShell.
Double-click [FreeHand.cmd](FreeHand.cmd) in File Explorer or run `.\FreeHand.cmd` from PowerShell.
For another distribution, replace `Debian` in `.\Start-FreeHand.ps1 -Distribution Debian` with its name.

## Quick start

1. Open **Settings → Models** to connect a provider. You can configure prompts before signing in.
2. Choose the project folder you want to work in. The web interface initially opens in the launch directory.
3. Open **Settings → Library → Assistant profiles** to save a profile. **Project default** assigns it to this folder.
4. Start a new chat. Choose **Profile** next to the message box to override the folder default for this chat.

### Custom prompts

Open **Settings → System prompt** or type `/prompt`. Save a template like this one.

```text
{default_prompt}

Explain changes in plain English. List the files you changed and the checks you ran.
```

Use `{default_prompt}` once to keep the built-in instructions. Omit it to replace the base prompt.
Select **Global settings** to use this template if a project profile is active. Start a new conversation after
saving. Existing chats and their branches keep the original instructions.

Profiles support import, export and up to ten earlier versions. See [prompt settings](docs/config.md#system-prompt)
and the [Russian walkthrough](docs/system-prompt.ru.md).

To set the language of the replies, write that instruction in your prompt. The language picker changes the
web and desktop interface. The terminal interface remains in English.

### Library

Open **Settings → Library** to reuse instructions and reference material.

- In **Custom commands**, save a template named `explain` with the text `Explain $ARGUMENTS in two sentences.`
  Type `/explain README.md` in chat to substitute the file name.
- In **Knowledge base**, find a document and choose **Insert in draft**. Review the text before sending it.

To search configured servers and tool descriptions, open **Settings → MCP servers**.

### Terminal

Activate the environment from the checkout. Replace `/path/to/your/project` with the folder you want to work in.

```bash
source .venv/bin/activate
freehand login
cd /path/to/your/project
freehand
```

| Command | Purpose |
| --- | --- |
| `freehand -c` | Continue the last chat in this folder. |
| `freehand -p "Explain how the tests are organized"` | Run a single task and print the final response. |
| `freehand prompt --edit` | Edit the global template in your terminal editor. |
| `freehand --profile "Review"` | Start a chat with a saved profile named `Review`. |
| `freehand --system-prompt-file review.md` | Use a template file for one new session. |
| `freehand web` | Open the browser interface with the same sessions and settings. |

See the [command reference](docs/usage.md), [configuration](docs/config.md) and [editor integration](docs/acp.md).

### Compare models

Open the model picker or press `Ctrl+K` (`⌘K` on macOS) and choose **Compare models**. Check the displayed
connection. The comparison sends two potentially billable requests on the default connection. Each receives only
your question, without tools, chat history or project files. Each answer is limited to 4,096 output tokens or the
configured limit if lower. Comparison costs are shown separately from the chat. Spending alerts never stop a run.

### Backups

Wait for active conversations to finish. Choose an unused archive name and a new directory for recovery.
From the [activated environment](#terminal), run the first command to back up. Use the last two to restore and open it.

```bash
freehand backup ~/freehand.zip
freehand backup ~/freehand.zip --restore ~/freehand-recovery
FREEHAND_HOME="$HOME/freehand-recovery" freehand web
```

**The ZIP is unencrypted.** Messages, chat logs, images, prompts, profiles and library documents can contain private
data. The archive excludes the credential store, project files and workspace snapshots. Restore only trusted backups.
Recovered chats use new working directories. Verify your provider and model before sending a message.

### Desktop app (beta)

The optional Electron app uses the same interface as the browser. To run this fork on macOS or Linux x64,
install **Node 22.12 or later** and run these commands from the checkout after [installation](#install).

```bash
cd desktop
npm ci
npm start
```

[Desktop builds](desktop/README.md) · [Browser controls](docs/web-ui.md) · [Workbench](docs/workbench.md)

<details>
<summary>Watch the original Freehand desktop demo</summary>

![The agent adds a word count function and tests in the desktop app.](docs/assets/desktop-demo.webp)

</details>

## Models and providers

Choose **Settings → Models** or use the [terminal](#terminal). Type `/model` to switch during a chat.

| Provider | Terminal setup |
| --- | --- |
| OpenAI | `freehand login` or `freehand login openai` for an API key |
| Anthropic | `freehand login anthropic` and `freehand --provider anthropic` |
| GitHub Copilot (experimental) | [Set up the optional SDK](docs/copilot.md) and run `freehand login copilot`. |
| Amazon Bedrock | `freehand login bedrock` or `freehand login bedrock-openai` |
| Azure OpenAI and Claude in Microsoft Foundry | `freehand login azure` or `freehand login azure-claude` |
| Google Vertex AI | `freehand login vertex` or `freehand login vertex-claude` |
| Compatible Chat Completions endpoints | `freehand --provider openai-chat --api-base <url> --api-key-env <VAR>` |
| Gateways | [Configure a gateway such as LiteLLM](docs/gateway.md). |

For Vertex AI, run `uv sync --extra vertex` in the checkout and `gcloud auth application-default login` first.

## Results

The [original Freehand study](https://arxiv.org/abs/2612.02442) evaluated Microsoft's implementation.
The chart and table below report those results. This fork has no separate benchmark results.

<details>
<summary>Original benchmark results by model and task</summary>

![Original Freehand benchmark averages for score, cost and time.](docs/assets/readme-header-benchmarks.png)

| Benchmark | Model | Freehand (score · cost per task) | First-party harness (score · cost per task) |
|---|---|---|---|
| Terminal-Bench 4 | GPT-6-astra | **57.1%** · **$3.34** | Codex 54.6% · $6.13 |
| | Claude Opus 5.5 | **61.9%** · **$3.38** | Claude Code 54.9% · $4.91 |
| | Gemini 4 Carbon | **57.1%** · **$8.76** | Gemini CLI 49.5% · $13.72 |
| Terminal-Bench Science | GPT-6-astra | **63.8%** · **$8.54** | Codex 58.1% · $12.99 |
| | Claude Opus 5.5 | **55.2%** · **$8.16** | Claude Code 54.3% · $12.86 |
| Agents' Last Exam | GPT-6-astra | **67.5%** · **$2.06** | Codex 63.6% · $4.64 |
| | Claude Opus 5.5 | **66.5%** · **$1.20** | Claude Code 62.2% · $2.29 |
| OSWorld 2.1 | GPT-6-astra | **76.2%** · **$4.51** | Codex 68.3% · $15.33 |
| | Claude Opus 5.5 | **80.1%** · **$2.09** | Claude Code 74.9% · $4.47 |
| AutomationBench | GPT-6-astra | **49.5%** · **$0.61** | Codex 44.8% · $0.89 |
| | Claude Opus 5.5 | **54.4%** · **$0.19** | Claude Code 47.9% · $0.27 |

The paper also reports lower scores for Freehand than for the corresponding provider tools on Terminal-Bench 4
with GPT-6 Sol, Claude Sonnet 5.5 and DeepSeek V4.1 Flash. See the [benchmark guide](docs/benchmarks.md).

</details>

## The idea

Freehand gives the model a short description of its environment and one `bash` tool. The model chooses its approach,
sets command timeouts and decides which parts of its history to keep. After each turn it sees context use, tokens,
estimated cost and elapsed time. Profiles let you customize the initial instructions for a project.

![How the original Freehand runtime handles commands and context.](docs/assets/harness-overview.png)

Optional [automatic compaction](docs/config.md#optional-context-compaction) is off by default. You can turn it on in
**Settings → Context**. With it off, a fallback summary can still run when the next request would exceed the window.
The compaction implementation is adapted from [pi](https://github.com/badlogic/pi-mono).

## Security

- Commands can access files, network connections, credentials and environment variables available to your account.
- Only trust projects you know. Freehand can load `AGENTS.md` and project skills from trusted folders.
- Prompts and messages go to the selected provider. Leave passwords and API keys out of templates and documents.
- The local browser URL grants access to your session. Avoid sharing it in issues, logs or screenshots.

[Security model](docs/security.md) · [Container setup](docs/container.md) · [Reporting a problem](SECURITY.md)

## Development

From the repository root, install the development tools and run a focused check.

```bash
uv sync --locked --extra dev
uv run --no-sync pyflakes src tests .github/scripts
uv run --no-sync pytest -q tests/test_system_prompt.py tests/test_backup.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md) for the code layout and test commands.

## Citation

The [original project](https://github.com/microsoft/FreeHand) is part of Microsoft Research's
[AgentOpt series](https://microsoft.github.io/SkillOpt/agentopt/). If you use Freehand in research, please cite
its authors.

```bibtex
@article{zeng2026freehand,
  title  = {Freehand: The Bitter Lesson Comes to Agent Harnesses},
  author = {Zeng, Zezi and Zhao, Yuke and Tian, Muzhao and Yang, Yifan and Dai, Qi and Liu, Bei and Qiu, Kai
            and Luo, Zhaoxin and Li, Ji and Fu, Rao and Castro, Carlos and Fu, Shengyu and Zhuang, Bohan
            and Zhu, Jihua and Luo, Chong},
  journal = {arXiv preprint arXiv:2612.02442},
  year   = {2026}
}
```

## Trademarks

This project may contain trademarks or logos for projects, products, or services. Authorized use of Microsoft
trademarks or logos is subject to and must follow
[Microsoft trademark guidelines](https://www.microsoft.com/legal/intellectualproperty/trademarks/usage/general).
Use of Microsoft trademarks or logos in modified versions of this project must not cause confusion or imply Microsoft
sponsorship. Any use of third-party trademarks or logos are subject to those third-party's policies.

Freehand is not affiliated with or endorsed by OpenAI, Anthropic or Google. ChatGPT, Codex, Claude, Claude Code,
Gemini and Gemini CLI are trademarks of their owners and are named here only to describe compatibility.

## License

MIT. See [LICENSE](LICENSE).
