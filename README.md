# PathWeaver-Mat：材料科学文献驱动的科学发现智能体

[简体中文](README.md) | [English](README_EN.md)

PathWeaver-Mat 是一个面向材料科学的文献驱动型智能体 Demo。本仓库提供可复现的确定性文献工作流、PDF 解析适配器、两个材料领域配置、金标准评测框架、自动化测试、证据查看器源码，以及经过脱敏的固定参考运行结果。

## 快速验证

在本目录中打开 Windows PowerShell，依次运行：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_submission.ps1 -Action preflight
powershell -ExecutionPolicy Bypass -File .\scripts\run_submission.ps1 -Action test
powershell -ExecutionPolicy Bypass -File .\scripts\run_submission.ps1 -Action offline
```

使用 `-Action all` 还会运行高熵合金（HEA）领域迁移冒烟测试、金标准标签评测，以及证据查看器的构建与测试。仅当本地不存在 `node_modules` 时，安装查看器依赖才需要网络连接。

基础离线工作流仅依赖 Python 3.10 及以上版本的标准库。完整 PDF 测试需要安装 `requirements-test.txt` 中锁定的依赖。在线 Sciverse 模式为可选功能，需要先将 `.env.example` 复制为本地 `.env` 并完成配置。

## 提交版本说明

- 本提交不包含模型训练阶段、训练代码、模型权重或 NEB/DFT 计算，也未宣称已取得路线 B 的性能结果。
- 固定随机种子及关键运行参数位于 `config/demo.json`，并会记录在新生成的运行清单中。
- `runs/hybrid-mineru-demo` 是经过脱敏、可供检查的固定参考输出；它不代表在缺少相应外部资源时，在线 API 或 PDF 缓存流程仍可直接复现。
- PDF 原文、MinerU 解析缓存、虚拟环境、访问凭据、`node_modules` 和构建产物均被有意排除在仓库之外。
- PathWeaver-Mat 项目代码采用 MIT 许可证发布；许可范围及第三方资源边界见 `LICENSE` 和 `DATA_AND_LICENSES.md`。
- `.github/workflows/pages.yml` 会将证据查看器发布为静态 GitHub Pages 网站。构建流程会自动识别仓库子路径，且不会调用 Sciverse。

完整审计记录见 `REPRODUCIBILITY.md`、`DEPENDENCIES.md` 和 `SOURCE_MANIFEST.csv`。原始的详细 Demo 使用说明保存在 `DEMO_README.md` 中。
