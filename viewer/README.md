# PathWeaver-Mat 证据链工作台

这是文献 Agent Demo 的本地交互查看器。默认数据来自 `demo/runs/hybrid-mineru-demo` 与 `demo/data/parsed-mineru`，构建时不会访问 Sciverse，也不会读取 `demo/.env`。

## 一键启动

在项目根目录执行：

```powershell
pwsh -File demo/scripts/start_viewer.ps1
```

然后访问终端显示的本地地址，默认是 `http://localhost:3000`。

## 更新数据快照

文献流水线产生新结果后执行：

```powershell
python demo/scripts/build_viewer_data.py
```

生成文件为 `demo/viewer/app/data/evidence-data.json`。快照只包含短证据、定位符、结构化事实、Gap 和哈希，不包含 API Token 或 Sciverse 完整原文片段。

## 验证

```powershell
cd demo/viewer
npm run build
node --test tests/rendered-html.test.mjs
```

当前界面支持文献搜索、来源筛选、PDF/Sciverse/人工证据切换、事实到证据回跳、Gap 支撑证据联动和核验协议展开。

## GitHub Pages

提交包根目录已包含 `.github/workflows/pages.yml`。将 `submission/source_code` 作为仓库根目录推送到 GitHub 后，在仓库 `Settings → Pages → Build and deployment` 中选择 `GitHub Actions`；以后推送 `main` 分支会自动构建并发布静态查看器。

本地验证静态导出：

```powershell
cd demo/viewer
npm run build:pages
```

产物位于 `dist/client`。构建脚本在 GitHub Actions 中会自动识别项目仓库名并配置 Pages 子路径；若仓库名为 `<用户名>.github.io`，则自动使用站点根路径。
